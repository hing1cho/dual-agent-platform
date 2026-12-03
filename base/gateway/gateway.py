"""统一模型网关（F-02，B-S4）：唯一入口；apps 层不直接 import LiteLLM。

- mode=rule_stand_in：完全委托 stub.py（零行为差异，specs.md S1 回归保护）。
- mode=model：仅 resolved 意图答案经 LiteLLM 调用租户配置端点生成；判定仍由
  规则 judge 承担（判定逻辑零改动，非 resolved 不调模型）。
- 降级链 fast → quality → rule_stand_in（design §5 纯函数 decide_chain），
  degraded=true + 原因码留痕，不静默（契约 §2）。
- key 只从 api_key_ref 指向的环境变量读值（契约 §5；不落库/文件/日志）。
- LiteLLM 懒加载（函数体内 import；stand_in 模式零加载，对齐 stub.py 先例）。
- 限流：每租户滑动窗口内存计数，计数在判定之前；触发即抛 RateLimitError。
"""
import contextvars
import datetime
import os
import sqlite3
import time
from collections import deque

# LiteLLM 调用显式短超时（design §5；降级链总时长有界）
MODEL_TIMEOUT_SECONDS = 5
# cost map 走本地备份（断网可用；不改变 litellm 行为语义）
_LITELLM_ENV = {"LITELLM_LOCAL_MODEL_COST_MAP": "True"}

MOCK_URL = "http://127.0.0.1:8001/v1"  # mock 端点（design §1 种子默认）

CALLS_PATH = os.path.join("logs", "calls.jsonl")  # 成本归因调用日志（specs.md S7）

# 真模型名透传：FE1-OPT T08 签名铁律要求 _model_call 形参逐字钉死为
# [..., function, messages]（tests/test_multiturn_wiring.py::test_judge_route_safety_signatures_unchanged）。
# 用 ContextVar 传递租户配置的 fast_model/quality_model，签名零改动、默认 None=
# 既有 openai/{tier} 语义；仅在 model_generate/reply 调 _model_call 前按 tier 设置。
_MODEL_NAME = contextvars.ContextVar("gateway_model_name", default=None)


def decide_chain(config: dict, key_available: bool):
    """降级链决策纯函数（TDD 口径，design §5）。

    返回 (tiers, reason)：tiers ∈ ["fast","quality","rule_stand_in"] 子序列；
    reason 非 None 时即降级原因码（当前仅 key_ref_unset）。
    - model 模式 + key 可用 → [fast, quality, rule_stand_in]
    - model 模式 + key 未设 → [rule_stand_in]，reason=key_ref_unset（不崩溃，S5）
    - stand_in 模式 → []（不走链，直接替身）
    """
    if config.get("gateway_mode") != "model":
        return [], None
    if not key_available:
        return ["rule_stand_in"], "key_ref_unset"
    return ["fast", "quality", "rule_stand_in"], None


def load_tenant_config(conn, tenant_id: str) -> dict:
    """读 tenant_config 行（platform.db）；无行=代码默认（契约 §5 最低层）。

    可选列 fast_model / quality_model（真模型名，如 deepseek-flash）：老库无此列
    时优雅降级为 None，_model_call 回退到原 openai/{tier}，零行为变化。
    """
    cols = ("gateway_mode", "fast_base_url", "quality_base_url",
            "api_key_ref", "rate_limit_rps")
    extra = {}
    try:
        row = conn.execute(
            "SELECT gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
            " rate_limit_rps, fast_model, quality_model"
            " FROM tenant_config WHERE tenant_id=?", (tenant_id,)).fetchone()
        if row is not None:
            extra = {"fast_model": row[5], "quality_model": row[6]}
    except Exception:  # 老 schema 无 fast_model/quality_model 列
        row = conn.execute(
            "SELECT gateway_mode, fast_base_url, quality_base_url, api_key_ref,"
            " rate_limit_rps FROM tenant_config WHERE tenant_id=?", (tenant_id,)).fetchone()
    if row is None:
        return {"gateway_mode": "rule_stand_in", "fast_base_url": MOCK_URL,
                "quality_base_url": MOCK_URL, "api_key_ref": None, "rate_limit_rps": 5,
                "fast_model": None, "quality_model": None}
    out = {cols[i]: row[i] for i in range(len(cols))}
    out.update(extra)
    out.setdefault("fast_model", None)
    out.setdefault("quality_model", None)
    return out


def _key_value(api_key_ref):
    """key 值只从环境变量读；ref 为空或环境变量未设 → None（=key 不可用）。"""
    if not api_key_ref:
        return None
    return os.environ.get(api_key_ref) or None


class RateLimitError(Exception):
    """租户级限流触发（main.py 转 429 E_RATE_LIMIT 包络，契约 §2）。"""

    def __init__(self, tenant_id: str):
        super().__init__("E_RATE_LIMIT")
        self.tenant_id = tenant_id


# 每租户滑动窗口（内存字典）：仅用于注入 now 的测试路径（契约 §3 时钟纪律）。
# 生产多 worker 走跨进程 SQLite 计数，避免每进程各自计数导致限流被放大 worker 倍。
_RATE_WINDOWS = {}
RATE_DB_PATH = os.path.join("logs", "rate_limit.db")


def _rate_db() -> sqlite3.Connection:
    """跨 worker 共享的限流库（运行时数据，落在 logs/ 非源库）。"""
    os.makedirs(os.path.dirname(RATE_DB_PATH), exist_ok=True)
    conn = sqlite3.connect(RATE_DB_PATH, timeout=5.0)
    try:
        conn.execute(
            "CREATE TABLE IF NOT EXISTS rate_window("
            " tenant_id TEXT NOT NULL, ts REAL NOT NULL)")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_rate_window ON rate_window(tenant_id, ts)")
        conn.commit()
    except sqlite3.OperationalError:
        # 多 worker 首次建表竞态：表/索引已被另一进程创建即放行
        pass
    return conn


def _check_rate_limit_shared(tenant_id: str, rate_limit_rps: int) -> None:
    """跨进程滑动窗口：BEGIN IMMEDIATE 串行化 read-modify-write，1 秒窗。"""
    conn = _rate_db()
    try:
        now = time.monotonic()
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("DELETE FROM rate_window WHERE ts <= ?", (now - 1.0,))
        n = conn.execute(
            "SELECT COUNT(*) FROM rate_window WHERE tenant_id=?",
            (tenant_id,)).fetchone()[0]
        if n >= rate_limit_rps:
            conn.execute("ROLLBACK")
            raise RateLimitError(tenant_id)
        conn.execute("INSERT INTO rate_window(tenant_id, ts) VALUES(?,?)",
                     (tenant_id, now))
        conn.commit()
    finally:
        conn.close()


def check_rate_limit(tenant_id: str, rate_limit_rps: int, now=None) -> None:
    """滑动窗口计数（1 秒窗）；超限抛 RateLimitError。

    now 注入时走进程内路径（测试确定性、零副作用）；生产（now=None）走
    SQLite 跨进程共享计数——多 worker 下窗口全局唯一，不再按进程放大。
    """
    if now is not None:
        window = _RATE_WINDOWS.setdefault(tenant_id, deque())
        while window and window[0] <= now - 1.0:
            window.popleft()
        if len(window) >= rate_limit_rps:
            raise RateLimitError(tenant_id)
        window.append(now)
        return
    _check_rate_limit_shared(tenant_id, rate_limit_rps)


def _append_call_log(row: dict) -> None:
    """成功 model 调用恰 1 行 calls.jsonl（append-only；logs/ 已 gitignore）。"""
    import json
    parent = os.path.dirname(CALLS_PATH)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(CALLS_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _model_call(tier: str, base_url: str, prompt: str, tenant_id: str, request_id: str,
                api_key: str, system: str = None, temperature: float = None,
                function: str = "chat", messages: list = None):
    """经 LiteLLM 调用租户配置端点；返回 (answer, usage, model_name)。

    失败抛异常（由降级链捕获留痕）。model 名=openai/<tier>（OpenAI 兼容端点）。
    cost_cents 按本仓单价表计算（mock_model_server.PRICE_TABLE，合成演示值），
    不用 litellm 模型价格表（真端点单价属 B-S6/待 key 范围）。
    B-S6 加参数（只增不减）：system/temperature=0（#14 C1 judge 口径，路由分类用）、
    function（成本归因功能维度：chat | router_classify | router_rag）。
    B-S14 T03 加参数 messages（只增不减，缺省 None=既有 prompt→messages 构造
    逐字零改动）：非 None 时直接用作请求 messages（多轮装配由调用方完成）。
    """
    for k, v in _LITELLM_ENV.items():  # 先设 env 再 import（cost map 走本地备份，断网可用）
        os.environ.setdefault(k, v)
    import litellm  # 懒加载（design §2）
    from scripts.mock_model_server import cost_cents
    if messages is None:
        messages = [{"role": "user", "content": prompt}]
        if system:
            messages = [{"role": "system", "content": system}] + messages
    # 真模型名来自 ContextVar（调用方按 tier 设置）；缺省保持 openai/{tier} 原语义。
    model_id = _MODEL_NAME.get() or f"openai/{tier}"
    kwargs = dict(
        model=model_id,
        messages=messages,
        api_base=base_url,
        api_key=api_key,  # 值来自 api_key_ref 环境变量（调用方已判可用；不落任何文件）
        timeout=MODEL_TIMEOUT_SECONDS,
        metadata={"tenant_id": tenant_id, "function": function, "request_id": request_id},
    )
    if temperature is not None:
        kwargs["temperature"] = temperature
    # 部署沙箱出站经代理且缺本地 CA 时，证书链校验会失败（E_UPSTREAM_MODEL）。
    # 仅在显式设置 DEMO_MODEL_INSECURE_SSL=1 时跳过校验；本地/生产默认严格校验。
    # 这是 demo 沙箱权宜之计，生产应安装正确 CA 而非关闭验证。
    if os.environ.get("DEMO_MODEL_INSECURE_SSL") == "1":
        kwargs["ssl_verify"] = False
    resp = litellm.completion(**kwargs)
    answer = resp["choices"][0]["message"]["content"]
    usage = resp.get("usage") or {}
    prompt_tokens = usage.get("prompt_tokens") or 0
    completion_tokens = usage.get("completion_tokens") or 0
    cost = cost_cents(tier, prompt_tokens, completion_tokens)
    _append_call_log({
        "ts": datetime.datetime.now().astimezone().isoformat(timespec="milliseconds"),
        "request_id": request_id, "tenant_id": tenant_id, "function": function,
        "tier": tier, "model": model_id,
        "prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens,
        "cost_cents": cost,
    })
    return answer, {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens}, cost


def model_generate(request_id: str, tenant_id: str, config: dict, system: str,
                   user_prompt: str, function: str = "chat", validator=None,
                   judge_fn=None, history=None) -> dict:
    """模型生成统一入口（B-S6 design §1：路由分类与 RAG 回答共用；fast→quality 链）。

    validator：可选 (answer)->parsed 回调；抛异常=该档输出不可用 → 视同调用失败
    走下一档（mock 回复非 JSON 的分类场景）。返回：
    {ok, answer, parsed, tier, model, degraded, degrade_reason, usage, cost_cents}。
    ok=False：key_ref_unset（零调用）或 E_UPSTREAM_MODEL（两档全败/全不可解析）。
    成功调用逐行落 calls.jsonl（function 归因，F-02）；失败调用不落（不计量）。
    REF1 T04（specs/refactor1-batch specs.md S4 逐字）：judge_fn 形参统一注入口径
    ——本链路当前不消费 judge（判定由 reply 层承担，行为零改动），形参保留=
    消环后 base/gateway 全入口签名一致；不触发 fail-closed 路径（无 judge 消费点）。
    B-S14 T03（specs/b-s14-multiturn design §3/tasks T03）：history 可选加参
    （只增不减，缺省 None=既有单条 user 行为逐字）——非 None 时 messages=
    [...窗口轮, 当前 user]（role 交替；窗口轮形状=window.assemble_window 输出
    [{turn_seq, role, text}]）。判定链路零消费本形参（护栏 3：判定只看当前 text）。
    """
    fail = {"ok": False, "answer": None, "parsed": None, "tier": None, "model": None,
            "degraded": True, "degrade_reason": None,
            "usage": {"prompt_tokens": None, "completion_tokens": None},
            "cost_cents": None}
    key = _key_value(config.get("api_key_ref"))
    if key is None:
        fail["degrade_reason"] = "key_ref_unset"
        return fail
    degraded = False
    # B-S14 T03：history 非 None 时装配多轮 messages（[system?]+窗口轮+当前 user）；
    # None=既有单条 user 行为逐字（_model_call 内部构造，零改动）
    api_messages = None
    if history:
        api_messages = [{"role": h["role"], "content": h["text"]} for h in history]
        api_messages.append({"role": "user", "content": user_prompt})
        if system:
            api_messages = [{"role": "system", "content": system}] + api_messages
    for tier in ("fast", "quality"):
        base_url = config.get(f"{tier}_base_url") or MOCK_URL
        _tok = _MODEL_NAME.set(config.get(f"{tier}_model"))
        try:
            answer, usage, cost = _model_call(
                tier, base_url, user_prompt, tenant_id, request_id, api_key=key,
                system=system, temperature=0.0, function=function,
                messages=api_messages)
            parsed = validator(answer) if validator is not None else None
        except Exception:
            degraded = True
            continue
        finally:
            _MODEL_NAME.reset(_tok)
        return {"ok": True, "answer": answer, "parsed": parsed, "tier": tier,
                "model": tier, "degraded": degraded,
                "degrade_reason": "E_UPSTREAM_MODEL" if degraded else None,
                "usage": usage, "cost_cents": cost}
    fail["degrade_reason"] = "E_UPSTREAM_MODEL"
    return fail


def reply(request_id: str, tenant_id: str, config: dict, text: str, pack: dict, db,
          trace=None, judge_fn=None, history=None) -> dict:
    """网关统一入口（design §2 签名）。

    判定先由规则 judge 完成（零改动）；仅 resolved 且 mode=model 时经模型生成答案。
    返回 {status, answer, intent, hits, mode, degraded, model, degrade_reason,
          usage, cost_cents, answer_source}。
    trace：B-S3 Trace 对象（可 None）；gateway 子 span 由 main.py 写，此处不写
    （保持 spans 顺序与宿主语义零改动，design §4）。
    REF1 T04（specs/refactor1-batch specs.md S4，tasks T04）：judge 由调用方注入
    （judge_fn 形参，缺省 None=首次判定调用即 TypeError fail closed）——消
    base→apps 环（base/ 全目录零 apps.service import 判据）；判定语义
    零改动（judge 本体 apps/service/judge.py 零 diff，装配层传 judge）。
    B-S14 T03（specs/b-s14-multiturn design §3/tasks T03+D-T03-1）：history 可选
    加参（只增不减，缺省 None=既有行为逐字）——task/兜底段 resolved-model 分支
    传入窗口轮（messages=[...窗口轮, 当前 prompt]）；判定只看当前 text（护栏 3），
    history 仅参与已 resolved 后的答复生成。
    """
    from base.gateway.stub import stand_in_reply

    if judge_fn is None:
        raise TypeError("reply() 缺 judge_fn（judge 由调用方注入，fail closed）")
    result = judge_fn(text, pack, db)
    mode = config.get("gateway_mode") or "rule_stand_in"
    gw = {"mode": mode, "model": None, "degraded": False, "degrade_reason": None,
          "usage": {"prompt_tokens": None, "completion_tokens": None},
          "cost_cents": None, "answer_source": "rule_stand_in"}

    if mode != "model" or result["status"] != "resolved":
        # stand_in 委托；model 模式下的非 resolved：不调模型、status/answer 与
        # stand_in 逐字一致，span 如实记 mode="model"（model:null、degraded:false，S4）
        if mode == "model":
            result["mode"] = "model"
            result["answer_source"] = "rule_stand_in"  # answer_source 描述答案来源
        else:
            result["mode"] = "rule_stand_in"
            result["answer_source"] = "rule_stand_in"
        result["model"] = None
        result["degraded"] = False
        result["degrade_reason"] = None
        result["usage"] = gw["usage"]
        result["cost_cents"] = None
        return result

    key = _key_value(config.get("api_key_ref"))
    chain, chain_reason = decide_chain(config, key_available=key is not None)
    degraded = False
    degrade_reason = chain_reason
    model_name = None
    usage = {"prompt_tokens": None, "completion_tokens": None}
    cost = None
    answer = None
    prompt = result["answer"]  # prompt=意图 answer_template 渲染原文（design §2）
    # B-S14 T03：history 非 None 时多轮 messages=[...窗口轮, 当前 prompt]（无 system，
    # 与既有 reply 通路一致）；None=既有单条 user 逐字（D-T03-1 task 段注入面）
    call_messages = None
    if history:
        call_messages = [{"role": h["role"], "content": h["text"]} for h in history]
        call_messages.append({"role": "user", "content": prompt})
    # 真实效果修复：润色位此前无 system，模型把规则答案模板当"待分析文本"，
    # 自由发挥成"合成演示理解摘要/信息摘要"，答非所问。加职责边界：只许把
    # 既有规则答案改写成自然口吻，禁止新增事实/数字，禁止复述或分析模板。
    polish_system = (
        "你是客服话术润色器。用户会给你一句已经确定的客服答复。\n"
        "只做一件事：把它改写成自然、礼貌的口吻后输出。\n"
        "严禁新增任何事实、数字、订单状态、商品信息或承诺；严禁把它当作待分析的\n"
        "文本去写摘要、复述、解释或推理；直接输出改写后的答复本身，不要任何前缀。"
    )

    for tier in chain:
        if tier == "rule_stand_in":
            result = stand_in_reply(text, pack, db, judge_fn=judge_fn)
            answer = result["answer"]
            break
        base_url = config.get(f"{tier}_base_url") or MOCK_URL
        _tok = _MODEL_NAME.set(config.get(f"{tier}_model"))
        try:
            answer, usage, cost = _model_call(tier, base_url, prompt,
                                              tenant_id, request_id, api_key=key,
                                              system=polish_system,
                                              messages=(None if call_messages is None
                                                        else [{"role": "system", "content": polish_system}]
                                                        + call_messages))
            model_name = tier
            break
        except Exception:
            degraded = True
            degrade_reason = "E_UPSTREAM_MODEL"
            continue
        finally:
            _MODEL_NAME.reset(_tok)

    result["answer"] = answer
    result["mode"] = "model" if model_name else "rule_stand_in"
    result["answer_source"] = result["mode"]
    result["degraded"] = degraded or model_name is None and degrade_reason is not None
    result["degrade_reason"] = degrade_reason
    result["model"] = model_name
    result["usage"] = usage
    result["cost_cents"] = cost
    return result
