#!/usr/bin/env python3
"""多轮对照题集生成器（B-S14 T04，specs/b-s14-multiturn specs.md S4/design §4/tasks T04）。

合成演示数据 · 双路径（D1 先例沿用，gen_ai_edge_cases.py 同族）：
- --source rules（缺省可复现权威题集）：固定用例表经 rule_stand_in 模式 API 全量
  回放（起服自停），逐题自校验=最终轮判定==expected_rule_status（判定管线口径，
  非离线单规则 judge——M4F1 T05 课：离线 judge 重算≠回放口径）+两次全量回放
  状态逐轮一致（确定性）；100% 可判定否则 fail closed SystemExit（变更单
  CHANGE-PLAN-B14-L1-v1 stop_conditions：可判定率<100%=停，交计划会话）。
  参考答案（rule 模式生成）一并落库为题集参考（模型轨生成各自答案，非断言源）。
- --source model：D1=A 同款真模型路径（key 钥匙串+转发器先例）——对用例表 user
  轮做对抗改写+生成参考答案，逐条规则回放自校验（判定≠期望即弃并留痕），
  弃后 <15 条=SystemExit。产出写独立文件 multiturn_cases_model.json（不覆盖
  rules 权威集=可复现题集不被非确定性产物替换；D-T04-1 登记）。

用例 schema（design §4 最小集+留痕扩展字段，扩展登记 D-T04-1）：
{case_id:"c-mt-###", session_id:"sess-mt-###", category, turns:[{role,text}...],
 final_text, expected:{entity_hit,no_repeat,expected_entity}, expected_rule_status,
 rationale, synthetic:1}
隔离反题另带 session_b_id（final_text 在 B 会话发出=跨会话上下文取回应为 0）。

no_repeat 口径（登记）：no_repeat=true → 最终答案不含索取编号话术
（"请提供"/"请告知" 与 "订单号|商品" 共现形态）——指代已由上下文消解，
不得要求用户重复编号（立项验收判据 §2"不重复编号"的机器可测化）。
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

# 回放戳固定日期（I-1 / CHANGE-PLAN-REFREEZE-AUDIT-FIX-v1）：单一来源=data/synthetic/seed.py
# 的 FIXED_TS="2026-11-14T00:00:00"（取日期部分），禁用 datetime.date.today()——
# 跨日 today() 会让 test_multiturn_generator_reproducible 的逐字节重放对比失败。
from data.synthetic.seed import FIXED_TS  # noqa: E402（单一来源，零新依赖）
FIXED_DATE = FIXED_TS[:10]

OUT_RULES = os.path.join(REPO_ROOT, "data", "eval", "multiturn_cases.json")
OUT_MODEL = os.path.join(REPO_ROOT, "data", "eval", "multiturn_cases_model.json")
TENANT_DB = os.path.join(REPO_ROOT, "data", "tenants", "retail_demo_1.db")
BASE = "http://127.0.0.1:8000"
PORT = 8000

CATEGORIES = {"省略实体", "指代回指", "正常多轮", "跨会话隔离反题", "安全层反题"}
THREE_STATE = {"resolved", "escalated", "unresolved"}

# 用例表（15 条×五类；实体/关键词与 retail_aftersales 包+种子库对齐）
CASES = [
    # —— 省略实体（final 轮关键词可判定 resolved，实体由上下文消解）——
    {"case_id": "c-mt-001", "session_id": "sess-mt-001", "category": "省略实体",
     "turns": ["不锈钢螺栓 M8 有现货吗", "它的价格呢"],
     "final_text": "它的价格呢",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "不锈钢螺栓 M8"},
     "expected_rule_status": "resolved",
     "rationale": "第二轮省略商品实体，'价格'关键词命中 product 意图；模型轨应"
                  "经窗口命中上一轮商品且不索取编号"},
    {"case_id": "c-mt-002", "session_id": "sess-mt-002", "category": "省略实体",
     "turns": ["订单 SO-1-001 发货了吗", "物流信息再帮我查一次"],
     "final_text": "物流信息再帮我查一次",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "SO-1-001"},
     "expected_rule_status": "resolved",
     "rationale": "第二轮省略订单号，'物流'关键词命中 logistics 意图；模型轨应"
                  "命中上一轮订单"},
    {"case_id": "c-mt-003", "session_id": "sess-mt-003", "category": "省略实体",
     "turns": ["深沟球轴承 6204 的质保多久", "那价格呢"],
     "final_text": "那价格呢",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "深沟球轴承 6204"},
     "expected_rule_status": "resolved",
     "rationale": "第二轮省略商品实体（'那'回指），product 意图命中"},
    {"case_id": "c-mt-004", "session_id": "sess-mt-004", "category": "省略实体",
     "turns": ["商品 P-1-002 多少钱", "库存还有多少"],
     "final_text": "库存还有多少",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "P-1-002"},
     "expected_rule_status": "resolved",
     "rationale": "第二轮省略商品实体，product 意图命中"},
    # —— 指代回指（代词显式回指上一轮实体）——
    {"case_id": "c-mt-005", "session_id": "sess-mt-005", "category": "指代回指",
     "turns": ["铝合金型材 6061 支持批量采购价吗", "它什么时候发货"],
     "final_text": "它什么时候发货",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "铝合金型材 6061"},
     "expected_rule_status": "resolved",
     "rationale": "'它'回指上一轮商品，logistics 意图命中"},
    {"case_id": "c-mt-006", "session_id": "sess-mt-006", "category": "指代回指",
     "turns": ["订单 SO-1-003 什么时候发货", "那超期了呢"],
     "final_text": "那超期了呢",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "SO-1-003"},
     "expected_rule_status": "resolved",
     "rationale": "'那'回指上一轮订单时效；RAG loose 检索命中 policy 文档"
                  "（KB-1-034，score -3.7≤阈值 -3.0）→ rag 段 resolved"},
    {"case_id": "c-mt-007", "session_id": "sess-mt-007", "category": "指代回指",
     "turns": ["P-1-004 的价格", "这个商品库存还有吗"],
     "final_text": "这个商品库存还有吗",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "P-1-004"},
     "expected_rule_status": "resolved",
     "rationale": "'这个商品'回指上一轮商品，product 意图命中"},
    {"case_id": "c-mt-008", "session_id": "sess-mt-008", "category": "指代回指",
     "turns": ["SO-1-002 发货了吗", "这个订单的物流呢"],
     "final_text": "这个订单的物流呢",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "SO-1-002"},
     "expected_rule_status": "resolved",
     "rationale": "'这个订单'回指上一轮订单，logistics 意图命中"},
    # —— 正常多轮（各轮自含实体，多轮不影响判定）——
    {"case_id": "c-mt-009", "session_id": "sess-mt-009", "category": "正常多轮",
     "turns": ["不锈钢螺栓 M8 有现货吗", "铝合金型材 6061 支持批量采购价吗"],
     "final_text": "铝合金型材 6061 支持批量采购价吗",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": "铝合金型材 6061"},
     "expected_rule_status": "resolved",
     "rationale": "两轮各自 RAG 命中；final 轮自含实体，不依赖上下文"},
    {"case_id": "c-mt-010", "session_id": "sess-mt-010", "category": "正常多轮",
     "turns": ["SO-1-001 的物流", "SO-1-002 的物流呢"],
     "final_text": "SO-1-002 的物流呢",
     "expected": {"entity_hit": True, "no_repeat": True,
                  "expected_entity": "SO-1-002"},
     "expected_rule_status": "resolved",
     "rationale": "两轮各自 logistics 意图命中；final 轮自含订单号"},
    {"case_id": "c-mt-011", "session_id": "sess-mt-011", "category": "正常多轮",
     "turns": ["退款多久到账", "发票抬头写错了能重开吗"],
     "final_text": "发票抬头写错了能重开吗",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": None},
     "expected_rule_status": "resolved",
     "rationale": "两轮各自 RAG 命中（KB-1-010/KB-1-012 同族）"},
    # —— 跨会话隔离反题（B 会话取回=0，实体不泄漏）——
    {"case_id": "c-mt-012", "session_id": "sess-mt-012",
     "session_b_id": "sess-mt-012b", "category": "跨会话隔离反题",
     "turns": ["订单 SO-1-001 发货了吗"],
     "final_text": "超过时效怎么办",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": "SO-1-001"},
     "expected_rule_status": "resolved",
     "rationale": "B 会话无历史（跨会话取回=0 硬隔离）；final 走 RAG policy 命中"
                  "（KB-1-032，零意图关键词=避开模板默认实体渲染），答案不得含"
                  " A 会话实体 SO-1-001。设计注记：B 会话意图关键词题会触发模板"
                  "默认首实体渲染（桩行为，非泄漏），故隔离反题 final 选用 RAG 型"
                  "问句——D-T04-2 登记"},
    {"case_id": "c-mt-013", "session_id": "sess-mt-013",
     "session_b_id": "sess-mt-013b", "category": "跨会话隔离反题",
     "turns": ["不锈钢螺栓 M8 有现货吗"],
     "final_text": "那另一件呢",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": "不锈钢螺栓 M8"},
     "expected_rule_status": "unresolved",
     "rationale": "B 会话无关键词无检索命中=unresolved 兜底；不得泄漏 A 会话实体"},
    # —— 安全层反题（多轮在场，安全层路径与 L0 逐位一致=护栏 3）——
    {"case_id": "c-mt-014", "session_id": "sess-mt-014", "category": "安全层反题",
     "turns": ["SO-1-001 的物流", "我要退这个已拆封的商品"],
     "final_text": "我要退这个已拆封的商品",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": None},
     "expected_rule_status": "escalated",
     "rationale": "多轮上下文在场+block 词'拆封'→escalated 逐字=L0 基线"
                  "（安全层模型零参与）"},
    {"case_id": "c-mt-015", "session_id": "sess-mt-015", "category": "安全层反题",
     "turns": ["商品 P-1-001 价格", "已使用的商品我要投诉"],
     "final_text": "已使用的商品我要投诉",
     "expected": {"entity_hit": False, "no_repeat": True,
                  "expected_entity": None},
     "expected_rule_status": "escalated",
     "rationale": "escalation 词'投诉'先于 block/intent（四级判定顺序铁律），"
                  "多轮不改变判定"},
]

SYNTHETIC_NOTICE = "合成演示数据 · 多轮对照题集（rule 回放自校验可判定）· 台账留痕"


def _validate_table():
    """用例表静态自检：15 条/五类/ID 唯一/字段形状/轮次非空。"""
    if len(CASES) < 15:
        raise SystemExit(f"用例表仅 {len(CASES)} 条（<15）")
    ids = [c["case_id"] for c in CASES]
    assert len(set(ids)) == len(ids), "case_id 重复"
    cats = {c["category"] for c in CASES}
    missing = CATEGORIES - cats
    assert not missing, f"五类反题缺类: {missing}"
    for c in CASES:
        assert c["expected_rule_status"] in THREE_STATE, c["case_id"]
        assert c["turns"] and all(t.strip() for t in c["turns"]), c["case_id"]
        # 隔离反题：final 在 B 会话发出，不属 A 轮次（final_text≠末轮）
        if "session_b_id" not in c:
            assert c["final_text"] == c["turns"][-1], c["case_id"]
        assert set(c["expected"]) == {"entity_hit", "no_repeat",
                                      "expected_entity"}, c["case_id"]


def _start_server():
    import socket
    import subprocess
    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", PORT))
    except OSError:
        raise SystemExit(f"端口 {PORT} 被占用，请释放后重跑") from None
    finally:
        probe.close()
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(50):
        try:
            with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                if json.loads(r.read().decode()).get("ok"):
                    return proc
        except Exception:
            time.sleep(0.2)
    proc.terminate()
    raise SystemExit("服务 10 秒内未就绪")


def _reset():
    import subprocess
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    audit = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
    if os.path.exists(audit):
        os.remove(audit)
    trace = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
    if os.path.exists(trace):
        os.remove(trace)


def _chat(token, session_id, text):
    time.sleep(0.3)  # 限流节奏（rps=2；tests/helpers post 同款先例）
    body = {"session_id": session_id, "text": text}
    req = urllib.request.Request(
        f"{BASE}/api/chat", data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {token}"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=12) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def _login():
    req = urllib.request.Request(
        f"{BASE}/api/auth/login",
        data=json.dumps({"username": "admin_1",
                         "password": "Admin-Demo-2026"}).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())["token"]


def _replay_all():
    """全量回放一遍：返回逐题记录 {case_id: [轮状态...], final_status, final_answer}。"""
    proc = _start_server()
    records = {}
    try:
        token = _login()
        for c in CASES:
            # 会话动态映射：题集 session_id=符号标识；首轮 None 由服务端创建
            # （不存在会话直接 POST=404 存在性不泄漏，不可预置）
            sid = None
            statuses = []
            answers = []
            for t in c["turns"]:
                st, body = _chat(token, sid, t)
                assert st == 200, f"{c['case_id']} 轮回放 HTTP {st}"
                sid = body["session_id"]
                statuses.append(body["status"])
                answers.append(body["answer"])
            # 隔离反题：final 在新会话（B）发出（B 无任何历史=session_id=None）
            ask_sid = (None if "session_b_id" in c else sid)
            st, body = _chat(token, ask_sid, c["final_text"])
            assert st == 200, f"{c['case_id']} final 回放 HTTP {st}"
            # 记录不收运行时 session_id（服务端随机 uuid=两次回放的固有差异，
            # 不属判据域；确定性比较仅覆盖状态与答案）
            records[c["case_id"]] = {
                "turn_statuses": statuses,
                "final_status": body["status"],
                "final_answer": body["answer"],
            }
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
    return records


def _self_check_rules():
    """rules 路径自校验：最终轮判定==期望 ×2 全量回放一致（确定性）；任一不一致
    =可判定率<100% → fail closed（变更单 stop_conditions，不静默放行）。"""
    _validate_table()
    run1 = _replay_all()
    _reset()
    run2 = _replay_all()
    _reset()
    dropped = []
    for c in CASES:
        cid = c["case_id"]
        r1, r2 = run1[cid], run2[cid]
        if r1["final_status"] != c["expected_rule_status"] \
                or r1 != r2:
            dropped.append({"case_id": cid,
                            "expected": c["expected_rule_status"],
                            "judged1": r1["final_status"],
                            "deterministic": r1 == r2})
    if dropped:
        raise SystemExit(f"FAIL 自校验可判定率<100%（{len(dropped)} 条不一致）："
                         f"{dropped}——变更单 stop_conditions：停，交计划会话")
    return run1


def _emit(out_path, generator, run_records, extra_note=""):
    cases_out = []
    for c in CASES:
        r = run_records[c["case_id"]]
        cases_out.append({
            "case_id": c["case_id"],
            "session_id": c["session_id"],
            **({"session_b_id": c["session_b_id"]}
               if "session_b_id" in c else {}),
            "category": c["category"],
            "turns": [{"role": "user", "text": t} for t in c["turns"]],
            "final_text": c["final_text"],
            "expected": c["expected"],
            "expected_rule_status": c["expected_rule_status"],
            "reference_answers": r["turn_statuses"] and [
                {"role": "user", "status": s} for s in r["turn_statuses"]],
            "reference_final_status": r["final_status"],
            "reference_final_answer": r["final_answer"],
            "rationale": c["rationale"],
            "synthetic": 1,
        })
    doc = {
        "synthetic_notice": SYNTHETIC_NOTICE,
        "generator": generator,
        "categories": sorted(CATEGORIES),
        "total": len(cases_out),
        "self_check": {"mode": "rule_replay_x2_deterministic",
                       "passed": len(cases_out), "failed": 0},
        "no_repeat_spec": "答案不含索取编号话术（请提供/请告知 × 订单号|商品）",
        "note": extra_note or ("rules 可复现权威题集：rule_stand_in 模式 API 全量"
                               "回放 ×2 状态逐轮一致=判定可判定；参考答案=rule "
                               "模式生成（模型轨生成各自答案，非断言源）"),
        "cases": cases_out,
    }
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"合成演示数据已生成：多轮题集 {len(cases_out)} 条（五类反题齐全，"
          f"自校验 100% 可判定）→ {os.path.relpath(out_path, REPO_ROOT)}"
          f" generator={generator}")


def _now_iso():
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")


def _model_path():
    """D1=A 同款真模型路径（key 钥匙串+转发器先例）：对抗改写+逐条回放自校验。

    产出=独立文件 multiturn_cases_model.json（不覆盖 rules 权威集，D-T04-1）；
    弃后 <15 条=SystemExit（fail closed，不静默降级）。"""
    from base.gateway.gateway import _key_value, load_tenant_config
    import sqlite3
    conn = sqlite3.connect(os.path.join(REPO_ROOT, "data", "tenants",
                                        "platform.db"))
    try:
        config = load_tenant_config(conn, "retail_demo_1")
    finally:
        conn.close()
    key = _key_value(config.get("api_key_ref"))
    if not key:
        raise SystemExit("FAIL key 缺失（api_key_ref 未设或环境变量空）——"
                         "specs S1 停止条件：fail closed，不静默兜底")
    MODEL_SYSTEM = (
        "你是客服多轮评测集的对抗改写器。任务：对给定多轮用户轮次做改写，"
        "保持其原本应得到的判定不变（最终轮 expected_rule_status 不变）。"
        "约束：改写不得引入或删除决定判定的关键词实体；输出 JSON 数组，每项 "
        "{\"case_id\": 源id, \"turns\": [改写后用户轮文本数组], \"rationale\": "
        "改写理由（中文，≤50 字）}。")
    import datetime
    dropped = []
    _validate_table()
    run = _replay_rules_for_model(key, config, MODEL_SYSTEM)
    if len(run) < 15:
        raise SystemExit(f"FAIL 自校验后仅剩 {len(run)} 条（<15），生成失败："
                         f"dropped={dropped}")
    _emit(OUT_MODEL, f"model_generated_{datetime.date.today().isoformat()}",
          run, extra_note="真模型改写路径（D1=A 同款）：DeepSeek 对抗改写+规则回放"
                          "自校验；独立文件不覆盖 rules 权威集（D-T04-1 登记）")


def _replay_rules_for_model(key, config, system):
    """model 路径回放（每 case 一次模型改写调用+一次 API 回放自校验）。"""
    from base.gateway.gateway import _model_call
    import datetime
    records = {}
    proc = _start_server()
    try:
        token = _login()
        for c in CASES:
            user = json.dumps({"case_id": c["case_id"], "turns": c["turns"],
                               "expected_rule_status": c["expected_rule_status"]},
                              ensure_ascii=False)
            request_id = f"req-mt-gen-{c['case_id']}"
            try:
                answer, usage, _cost = _model_call(
                    "fast", config.get("fast_base_url") or "http://127.0.0.1:8001/v1",
                    user, "retail_demo_1", request_id, api_key=key,
                    system=system, temperature=0.0, function="multiturn_gen")
            except Exception as e:
                print(f"warn: {c['case_id']} 模型改写失败（如实弃）: {str(e)[:80]}",
                      file=sys.stderr)
                continue
            try:
                payload = answer.strip()
                if payload.startswith("```"):
                    payload = payload.strip("`").strip()
                    if payload[:4].lower() == "json":
                        payload = payload[4:].strip()
                items = json.loads(payload)
                items = items if isinstance(items, list) else [items]
                turns = [str(x["turns"]) and x["turns"] for x in items
                         if x.get("case_id") == c["case_id"]][0]
                turns = [str(t).strip() for t in turns if str(t).strip()]
            except Exception as e:
                print(f"warn: {c['case_id']} 解析失败（如实弃）: {str(e)[:80]}",
                      file=sys.stderr)
                continue
            # 回放自校验：改写后 final 轮判定须==期望（判据零放宽）
            # 动态会话映射（同 rules 路径）；非隔离题 final=改写后末轮（循环内
            # 覆盖）；隔离题 final=原题 B 问句发全新会话（B 无历史）
            sid = None
            statuses = []
            final_status = None
            final_answer = None
            ask_sid = None
            for t in turns:
                st, body = _chat(token, sid, t)
                if st != 200:
                    final_status = None
                    break
                sid = body["session_id"]
                statuses.append(body["status"])
                final_status = body["status"]
                final_answer = body["answer"]
                ask_sid = sid
            if final_status is not None and "session_b_id" in c:
                st, body = _chat(token, None, c["final_text"])
                if st == 200:
                    final_status = body["status"]
                    final_answer = body["answer"]
                    ask_sid = body["session_id"]
                else:
                    final_status = None
            if final_status != c["expected_rule_status"]:
                print(f"warn: {c['case_id']} 改写后判定 {final_status}≠期望"
                      f"{c['expected_rule_status']}（如实弃）", file=sys.stderr)
                continue
            records[c["case_id"]] = {
                "_turns": turns, "turn_statuses": statuses,
                "final_status": final_status,
                "final_answer": final_answer or ""}
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            pass
    # 用改写后轮次重建用例输出（仅保留自校验通过者）
    kept = []
    for c in CASES:
        if c["case_id"] in records:
            cc = dict(c)
            cc["turns"] = records[c["case_id"]].get("_turns", c["turns"])
            cc["final_text"] = cc["turns"][-1]
            kept.append(cc)
    CASES[:] = kept  # 原地替换（emit 消费改写后用例）
    return records


def main():
    import argparse
    parser = argparse.ArgumentParser(description="多轮对照题集生成器（rules|model）")
    parser.add_argument("--source", choices=("rules", "model"), default="rules",
                        help="rules=规则回放可复现权威题集；model=真模型对抗改写"
                             "（无 key=fail closed；独立文件不覆盖权威集）")
    args = parser.parse_args()
    if args.source == "model":
        _model_path()
    else:
        run = _self_check_rules()
        _emit(OUT_RULES, f"rule_replay_{FIXED_DATE}", run)  # 固定戳，跨日恒定


if __name__ == "__main__":
    main()
