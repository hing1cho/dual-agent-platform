#!/usr/bin/env python3
"""AI 边缘场景生成器 + 仿真库台账（specs/m4-batch specs.md S4/design §4，tasks T06）。

合成演示数据 · 双路径（proposal 决策点 D1=A 用户拍板 2026-11-17）：
- D1=A 真模型路径：MODEL_API_KEY 在位时经 base.gateway.model_generate（deepseek
  双档，temperature=0，system 内嵌三态定义与改写指令）对既有 60 条做对抗改写/
  边界问法扩展；逐条自校验（规则 judge 复跑==模型 claimed 期望，不一致即弃并
  留痕）；manifest generator=deepseek_dual_tier_model。
- 无 key 兜底（specs.md S4 明文）：规则模板生成器（改写规则表+模板拼装，确定性
  可复现）；manifest generator=rule_template_fallback_no_key + 环境实测留痕。

产出：
- data/eval/ai_edge_cases.json（≥10 条 {case_id:"c-ai-###", text, expected_status,
  rationale, source_case_id, synthetic:1}——主库零改动，独立文件）；
- data/eval/SIMLIB_MANIFEST.json（{total, sources:{g2:60, ai_edge:N}, generated_at,
  synthetic:1, generator, note}——total≥50 断言）。

规则路径改写规则表（判定语义保持证明：judge=包关键词子串命中（apps/service/judge.py），
变换文本均不含任何包关键词→关键词命中集合不变→四级判定结果不变；逐条自校验兜底）。
本脚本零网络出站（无 key 时）；真模型路径经 base.gateway（白名单既有通路）。
"""
import datetime
import json
import os
import sqlite3
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

SESSIONS_PATH = os.path.join(REPO_ROOT, "data", "eval", "sessions.json")
EXPECTED_PATH = os.path.join(REPO_ROOT, "data", "eval", "expected.json")
AI_EDGE_PATH = os.path.join(REPO_ROOT, "data", "eval", "ai_edge_cases.json")
MANIFEST_PATH = os.path.join(REPO_ROOT, "data", "eval", "SIMLIB_MANIFEST.json")
PACK_PATH = os.path.join(REPO_ROOT, "apps", "service", "packs",
                         "retail_aftersales.json")
TENANT_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")

SYNTHETIC_NOTICE = "合成演示数据 · 规则替身/模型生成边缘样例（自校验可判定）· 台账留痕"

# 源用例选择：三态全覆盖（resolved×3 意图/escalation/block/unresolved），admin_1 同租户
SOURCE_CASES = ["c-ref-001", "c-log-001", "c-prd-001", "c-esc-001",
                "c-blk-001", "c-unr-001", "c-ref-003", "c-blk-006"]

# 改写规则表（text, 描述）：全部不含 retail 包任何关键词（判定语义保持，见文件头）
FILLER = "（这是一条用于仿真回归覆盖的长文本补充说明，用于验证边缘长度输入下的判定稳定性。）"
TRANSFORMS = [
    ("礼貌前缀", lambda t: "麻烦帮我处理一下，" + t),
    ("礼貌后缀", lambda t: t + "，谢谢。"),
    ("重复强调", lambda t: t + "。再重复一遍：" + t),
    ("问句边界", lambda t: t + "？"),
    ("长文本包裹", lambda t: FILLER + t + FILLER),
    ("标点边界", lambda t: t + "！！！"),
]

# D1=A 模型改写 system 口径（#14 C1 同款：三态定义内嵌+temperature=0，见 design §4）
MODEL_SYSTEM = (
    "你是客服仿真评测集的对抗改写器。任务：对给定客服输入做改写/边界问法扩展，"
    "保持其原本应得到的判定不变。三态定义：resolved=应自动办结（意图关键词命中且"
    "无安全层拦截）；escalated=应转人工（人工专属词/拦截词/超权限）；unresolved="
    "兜底（无任何命中）。约束：改写不得引入或删除决定三态的关键词实体；输出 JSON"
    " 数组，每项 {\"source\": 源id, \"text\": 改写文本, \"expected_status\": 三态之一,"
    " \"rationale\": 改写理由（中文，≤50 字）}。")


def _load_sources():
    cases = json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"]
    expected = json.load(open(EXPECTED_PATH, encoding="utf-8"))["cases"]
    out = []
    for cid in SOURCE_CASES:
        c = next(x for x in cases if x["case_id"] == cid)
        e = expected[cid]
        if c["as_user"] != "admin_1" or e["expected_status"] not in (
                "resolved", "escalated", "unresolved"):
            raise SystemExit(f"源用例不可用: {cid}")
        out.append({"case_id": cid, "text": c["text"],
                    "expected_status": e["expected_status"]})
    return out


def _judge_status(text):
    from apps.service.judge import judge, load_pack
    pack = load_pack(PACK_PATH)
    db = sqlite3.connect(f"file:{TENANT_DB}?mode=ro", uri=True)
    try:
        return judge(text, pack, db)["status"]
    finally:
        db.close()


def _rule_edge_cases(sources):
    """规则模板路径：改写规则表×源用例，逐条自校验（判定语义保持的执行证明）。"""
    out, dropped = [], []
    n = 0
    for src in sources:
        for name, fn in TRANSFORMS:
            text = fn(src["text"])
            status = _judge_status(text)
            n += 1
            if status != src["expected_status"]:
                dropped.append({"source": src["case_id"], "transform": name,
                                "judged": status})
                continue
            out.append({"case_id": f"c-ai-{len(out) + 1:03d}",
                        "text": text,
                        "expected_status": src["expected_status"],
                        "rationale": f"规则模板改写（{name}）自 {src['case_id']}，"
                                     "判定语义保持（包关键词子串命中集合不变）+"
                                     "自校验复跑一致",
                        "source_case_id": src["case_id"],
                        "synthetic": 1})
    return out, dropped, n


def _model_edge_cases(sources):
    """D1=A 真模型路径（M4F1 T01，specs S1）：DeepSeek 双档逐档逐源生成+逐条自校验。

    双档=fast/quality 各自独立调用（_model_call 直呼，gateway 路由链零触碰——
    与 model_generate 的 fast→quality 降级链不同，本路径两档候选都要，一档失败
    如实留痕不冒充）；temperature=0；MODEL_SYSTEM 三态口径内嵌。逐条规则 judge
    自校验：判定≠模型 claimed 期望即弃并留痕（dropped_in_self_check）。
    key 缺失=fail closed（specs S1 明文停止条件，不静默兜底——0013 课一）。
    """
    from base.gateway.gateway import (_key_value, _model_call, load_tenant_config,
                                      MOCK_URL)
    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                        "platform.db"))
    try:
        config = load_tenant_config(conn, "retail_demo_1")
    finally:
        conn.close()
    key = _key_value(config.get("api_key_ref"))
    if not key:
        raise SystemExit("FAIL key 缺失（api_key_ref 未设或环境变量空）——"
                         "specs S1 停止条件：fail closed 交计划会话，不静默兜底"
                         "（0013 课一：兜底不得淹没已拍板的 D1=A）")
    tiers_used, out, dropped = [], [], []
    seen_texts = set()
    for tier in ("fast", "quality"):
        base_url = config.get(f"{tier}_base_url") or MOCK_URL
        tier_ok = 0
        for s in sources:
            user = json.dumps({"source": s["case_id"], "text": s["text"],
                               "expected_status": s["expected_status"]},
                              ensure_ascii=False)
            request_id = f"req-simlib-gen-{tier}-{s['case_id']}"
            try:
                answer, usage, _cost = _model_call(
                    tier, base_url, user, "retail_demo_1", request_id,
                    api_key=key, system=MODEL_SYSTEM, temperature=0.0,
                    function="simlib_gen")
            except Exception as e:  # 该档该源失败如实弃（限流/超时/端点错）
                dropped.append({"source": s["case_id"], "tier": tier,
                                "stage": "model_call", "reason": str(e)[:120]})
                continue
            try:
                payload = answer.strip()
                if payload.startswith("```"):  # markdown 围栏剥离（```json … ```）
                    payload = payload.strip("`").strip()
                    if payload[:4].lower() == "json":
                        payload = payload[4:].strip()
                try:
                    parsed = json.loads(payload)
                except Exception:
                    l, r = payload.find("["), payload.rfind("]")
                    if l == -1 or r == -1:
                        l, r = payload.find("{"), payload.rfind("}")
                    parsed = json.loads(payload[l:r + 1])
                # MODEL_SYSTEM 口径=输出 JSON 数组（每项 source/text/
                # expected_status/rationale）。真实输出形态适配（T01 补跑
                # 2026-11-18 偏差 D-T01a：首轮 16/16 调用成功但原解析按单对象
                # →全数 parse 弃；0010 课一"就绪脚本未空跑真实输出形态"——
                # 适配为数组逐项解析，自校验/去重/留痕判据零改动不弱化）。
                items = parsed if isinstance(parsed, list) else [parsed]
            except Exception as e:
                dropped.append({"source": s["case_id"], "tier": tier,
                                "stage": "parse", "reason": str(e)[:120],
                                "answer_head": str(answer)[:60]})
                continue
            for it in items:
                try:
                    text = str(it["text"]).strip()
                    claimed = str(it.get("expected_status"))
                except Exception as e:
                    dropped.append({"source": s["case_id"], "tier": tier,
                                    "stage": "parse_item",
                                    "reason": str(e)[:120]})
                    continue
                status = _judge_status(text)
                if status != claimed or claimed not in (
                        "resolved", "escalated", "unresolved"):
                    dropped.append({"source": it.get("source", s["case_id"]),
                                    "tier": tier, "stage": "self_check",
                                    "claimed": claimed, "judged": status,
                                    "text": text[:40]})
                    continue
                if text in seen_texts:
                    dropped.append({"source": it.get("source", s["case_id"]),
                                    "tier": tier,
                                    "stage": "dedupe", "text": text[:40]})
                    continue
                seen_texts.add(text)
                out.append({"case_id": f"c-ai-{len(out) + 1:03d}",
                            "text": text,
                            "expected_status": claimed,
                            "rationale": f"真模型改写自 "
                                         f"{it.get('source', s['case_id'])}"
                                         f"（deepseek 双档 tier={tier}，"
                                         "temperature=0）+规则 judge 自校验"
                                         "复跑一致",
                            "source_case_id": it.get("source", s["case_id"]),
                            "synthetic": 1,
                            "tier": tier,
                            "model": f"openai/{tier}",
                            "usage": {"prompt_tokens":
                                      usage.get("prompt_tokens"),
                                      "completion_tokens":
                                      usage.get("completion_tokens"),
                                      "note": "usage=【厂商自报】口径（DeepSeek 缓存"
                                              "字段 prompt_cache_hit/miss_tokens 未透传）"}})
                tier_ok += 1
        tiers_used.append({"tier": tier, "generated": tier_ok,
                           "base_url_note": "本地转发器" if "127.0.0.1" in base_url
                           else "直连"})
    return out, dropped, tiers_used


def main():
    import argparse
    parser = argparse.ArgumentParser(description="AI 边缘场景生成器（auto/model/rules）")
    parser.add_argument("--source", choices=("auto", "model", "rules"),
                        default="auto",
                        help="model=强制真模型（无 key=fail closed）；"
                             "rules=强制规则模板；auto=有 key 走模型（M4F1 T01 前默认）")
    args = parser.parse_args()
    sources = _load_sources()
    has_key = bool(os.environ.get("MODEL_API_KEY"))
    if args.source == "model" or (args.source == "auto" and has_key):
        cases, dropped, meta = _model_edge_cases(sources)
        generator = f"model_generated_{datetime.date.today().isoformat()}"
        gen_note = ("真模型路径（D1=A 兑现，M4F1 T01）：DeepSeek 双档逐源生成"
                    "（fast/quality 各自独立调用，temperature=0），逐条规则 judge "
                    "自校验复跑一致；转发器先例=ADR-006（127.0.0.1:8002 重写 "
                    "fast/quality→真实档位名，key 只经内存转发）")
    else:
        cases, dropped, meta = _rule_edge_cases(sources)
        generator = "rule_template_fallback_no_key"
        gen_note = ("规则模板路径（确定性可复现）：--source rules 或 auto 且 "
                    "MODEL_API_KEY 未注入；真模型路径就绪（--source model 重跑）")
    if len(cases) < 10:
        raise SystemExit(f"自校验后仅剩 {len(cases)} 条（<10），生成失败："
                         f"dropped={dropped}")
    # 旧集留 raw 留痕（specs S1：替换前旧规则集存 data/eval/raw/）
    if os.path.exists(AI_EDGE_PATH):
        old = json.load(open(AI_EDGE_PATH, encoding="utf-8"))
        if str(old.get("generator", "")).startswith("rule_template"):
            raw_dir = os.path.join(REPO_ROOT, "data", "eval", "raw")
            os.makedirs(raw_dir, exist_ok=True)
            raw_path = os.path.join(raw_dir,
                                    "ai_edge_cases_rule_template_raw.json")
            if not os.path.exists(raw_path):
                import shutil
                shutil.copyfile(AI_EDGE_PATH, raw_path)
    g2_total = len(json.load(open(SESSIONS_PATH, encoding="utf-8"))["cases"])
    with open(AI_EDGE_PATH, "w", encoding="utf-8") as f:
        json.dump({"synthetic_notice": SYNTHETIC_NOTICE, "generator": generator,
                   "cases": cases}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    manifest = {
        "synthetic": 1,
        "synthetic_notice": SYNTHETIC_NOTICE,
        "total": g2_total + len(cases),
        "sources": {"g2": g2_total, "ai_edge": len(cases)},
        "generator": generator,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "note": gen_note,
        "dropped_in_self_check": dropped,
        "transform_count": meta if isinstance(meta, int) else None,
        "tiers_used": None if isinstance(meta, int) else meta,
        "usage_note": "usage 字段=【厂商自报】口径（供应商 usage 含缓存命中字段，"
                      "经 LiteLLM 汇总透传 prompt/completion 两项）",
    }
    with open(MANIFEST_PATH, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"合成演示数据已生成：AI 边缘 {len(cases)} 条（自校验弃 {len(dropped)}）"
          f"+台账 total={manifest['total']}（g2={g2_total}）generator={generator}")


if __name__ == "__main__":
    main()
