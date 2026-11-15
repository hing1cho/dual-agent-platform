#!/usr/bin/env python3
"""一条命令验收——场景包机制（B-S7 specs.md S7 逐字，EXPECTED_CHECKS=8）。

执行规则沿用 accept_skeleton §9：步骤 0 重建种子 + 清空 logs/；
自起自停（端口 8000 占用报错退出，SO_REUSEADDR 探针）；try/finally 必杀；
仅标准库；连跑两次一致。逐项 PASS/FAIL；全过 exit 0，任一 FAIL exit 1。

检查项（specs.md S7）：
1. schema 正/负样本（正载/负拒，负样本含缺失槽位/类型错/非语义版本）；
2. 错装拒载（factory 包 → service 加载路径拒载，E6）；
3. 验收题核心：复制新包+数据文件入库 → 控制面哈希不变（check_control_plane PASS）；
4. 租户 2 切包后判定语义切换（保修/拦截/升级三层）+ 租户 1 不受影响 + 实验后复原；
5. 反向：控制面任一文件变更 → manifest 校验红；
6. retail 判定回归（四级顺序+话术；包版本 1.2.0=D9 接线，C04 授权）；
7. 扩展点占位透传（loader 透传不执行）；
8. pack_version 进 trace（judged 主 span detail.pack_version）。
"""
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.request

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO_ROOT)

AUDIT_PATH = os.path.join(REPO_ROOT, "logs", "audit.jsonl")
TRACE_PATH = os.path.join(REPO_ROOT, "logs", "trace.jsonl")
BASE = "http://127.0.0.1:8000"
EXPECTED_CHECKS = 8
RESULTS = []

TENANT1 = "retail_demo_1"
TENANT2 = "retail_demo_2"
PLATFORM_DB = os.path.join(REPO_ROOT, "data", "tenants", "platform.db")
TENANT2_DB = os.path.join(REPO_ROOT, "data", "tenants", f"{TENANT2}.db")
FIXTURE_PACK = os.path.join(REPO_ROOT, "specs", "b-m7-scenepack", "fixtures",
                            "pack-service-digital3c.json")
FIXTURE_SEED = os.path.join(REPO_ROOT, "specs", "b-m7-scenepack", "fixtures",
                            "digital3c_seed.json")
LIVE_PACK = os.path.join(REPO_ROOT, "apps", "service", "packs", "digital3c.json")
LIVE_SEED = os.path.join(REPO_ROOT, "data", "synthetic", "digital3c_seed.json")
RETAIL_PACK = os.path.join(REPO_ROOT, "apps", "service", "packs",
                           "retail_aftersales.json")


def check(no, desc, ok, extra=""):
    print(f"{'PASS' if ok else 'FAIL'} 检查{no} {desc}" + (f"（{extra}）" if extra else ""))
    RESULTS.append(ok)
    return ok


def api(path, payload=None, method=None, token=None):
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {}
    if data:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(f"{BASE}{path}", data=data, method=method,
                                 headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def login(username, password):
    st, body = api("/api/auth/login", {"username": username, "password": password})
    assert st == 200, f"登录失败 {username}: {st}"
    return body["token"]


def chat(token, text):
    time.sleep(0.3)  # 限流节奏（rps=5，与既有验收同口径）
    return api("/api/chat", {"session_id": None, "text": text}, token=token)


def set_tenant_pack(tenant_id, pack_id):
    """演示口径：直改库切换租户包（specs.md S3）。"""
    conn = sqlite3.connect(PLATFORM_DB)
    try:
        conn.execute("UPDATE tenant_config SET pack_id=? WHERE tenant_id=?",
                     (pack_id, tenant_id))
        conn.commit()
    finally:
        conn.close()


def control_plane_ok():
    """控制面哈希校验（与 gate 用例 10 同口径）。"""
    r = subprocess.run([sys.executable, os.path.join("scripts", "check_control_plane.py")],
                       cwd=REPO_ROOT, capture_output=True)
    return r.returncode == 0


def insert_seed_products():
    """种子数据入库（验收题"复制入库"的数据侧）。返回入库后商品数。"""
    with open(LIVE_SEED, encoding="utf-8") as f:
        seed = json.load(f)
    conn = sqlite3.connect(TENANT2_DB)
    try:
        for p in seed["products"]:
            conn.execute(
                "INSERT OR REPLACE INTO products(id, name, price_cents, stock, synthetic)"
                " VALUES(?,?,?,?,?)",
                (p["id"], p["name"], p["price_cents"], p["stock"], p["synthetic"]))
        conn.commit()
        return conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    finally:
        conn.close()


def remove_seed_products():
    conn = sqlite3.connect(TENANT2_DB)
    try:
        conn.execute("DELETE FROM products WHERE id IN ('P-2-021','P-2-022')")
        conn.commit()
    finally:
        conn.close()


def main():
    # 步骤 0：重建种子 + 清空 logs（accept_skeleton §9 同源）
    subprocess.run([sys.executable, os.path.join("data", "synthetic", "seed.py")],
                   cwd=REPO_ROOT, check=True)
    for name in ("audit.jsonl", "trace.jsonl", "calls.jsonl"):
        p = os.path.join(REPO_ROOT, "logs", name)
        if os.path.exists(p):
            os.remove(p)

    from base.packs.loader import LoadError, load_pack
    from base.packs.schema import validate_pack

    probe = socket.socket()
    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        probe.bind(("127.0.0.1", 8000))
    except OSError:
        print("端口 8000 被占用，请释放后重跑")
        sys.exit(2)
    finally:
        probe.close()

    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "apps.service.main:app",
         "--host", "127.0.0.1", "--port", "8000"],
        cwd=REPO_ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        ready = False
        for _ in range(50):
            try:
                with urllib.request.urlopen(f"{BASE}/api/health", timeout=1) as r:
                    if json.loads(r.read().decode()).get("ok"):
                        ready = True
                        break
            except Exception:
                time.sleep(0.2)
        if not ready:
            print("FAIL 服务 10 秒内未就绪")
            sys.exit(1)

        AGENT1 = login("agent_1", "Agent-Demo-2026")
        AGENT2 = login("agent_2", "Agent-Demo-2026")

        tmpdir = tempfile.mkdtemp(prefix="accept_scenepack_")

        # ---- 检查 1：schema 正/负样本（正载/负拒） ----
        with open(RETAIL_PACK, encoding="utf-8") as f:
            retail = json.load(f)
        with open(LIVE_PACK, encoding="utf-8") as f:
            digital3c = json.load(f)
        ok_pos = all(validate_pack(p)[0] for p in (retail, digital3c))
        bad_missing_platform = {k: v for k, v in digital3c.items() if k != "platform"}
        bad_semver = dict(digital3c, pack_version="v9")
        bad_intent = json.loads(json.dumps(digital3c))
        del bad_intent["intents"][0]["answer_template"]
        bad_synthetic = dict(digital3c, synthetic=False)
        negatives = []
        for i, bad in enumerate((bad_missing_platform, bad_semver, bad_intent,
                                 bad_synthetic)):
            bp = os.path.join(tmpdir, f"bad_{i}.json")
            with open(bp, "w", encoding="utf-8") as f:
                json.dump(bad, f, ensure_ascii=False)
            try:
                load_pack(bp, expect_platform="service")
                negatives.append(False)
            except LoadError:
                negatives.append(True)
        check(1, "schema 正/负样本（正载/负拒，负样本含缺槽位/坏版本/缺模板/synthetic=false）",
              ok_pos and all(negatives), f"正={2} 负={len(negatives)}")

        # ---- 检查 2：错装拒载（factory 包 → service 加载路径，E6） ----
        factory_pack = dict(digital3c, platform="factory", scenario="demo_factory")
        fp = os.path.join(tmpdir, "pack-factory.json")
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(factory_pack, f, ensure_ascii=False)
        try:
            load_pack(fp, expect_platform="service")
            e6_ok = False
        except LoadError as e:
            e6_ok = "platform" in e.field_path
        check(2, "错装拒载（factory 包被 service 加载路径请求 → LoadError，E6）", e6_ok)

        # ---- 检查 3：验收题核心——复制新包+数据入库 → 控制面哈希不变 ----
        ok3_baseline = control_plane_ok()
        with open(FIXTURE_PACK, "rb") as a, open(LIVE_PACK, "wb") as b:
            b.write(a.read())
        with open(FIXTURE_SEED, "rb") as a, open(LIVE_SEED, "wb") as b:
            b.write(a.read())
        ok3_after_copy = control_plane_ok()
        loaded = load_pack(LIVE_PACK, expect_platform="service")
        ok3_loader = (loaded["scenario"] == "digital3c")
        n_prod = insert_seed_products()
        ok3_data = (n_prod == 22)  # 20 既有 + 2 条 3C 商品
        check(3, "F-13 验收题：复制新包+数据入库 → 控制面哈希不变 + loader 可载 + 数据入库",
              ok3_baseline and ok3_after_copy and ok3_loader and ok3_data,
              f"基线PASS={ok3_baseline} 复制后PASS={ok3_after_copy} 商品数={n_prod}")

        # ---- 检查 4：租户 2 切包语义切换 + 租户 1 不受影响（实验后复原） ----
        set_tenant_pack(TENANT2, "digital3c")
        try:
            st, b = chat(AGENT2, "耳机保修怎么查")
            warranty_ok = (st == 200 and b["status"] == "resolved"
                           and "保修期为 365 天" in b["answer"]
                           and "数码 3C 售后包" in b["answer"])
            st, b = chat(AGENT2, "耳机已激活了能退吗")
            block_ok = (st == 200 and b["status"] == "escalated"
                        and "不支持自动退换" in b["answer"])
            st, b = chat(AGENT2, "我要投诉")
            esc_ok = (st == 200 and b["status"] == "escalated"
                      and "转人工客服" in b["answer"])
            st, b = chat(AGENT1, "我要退款")
            tenant1_ok = (st == 200 and b["status"] == "resolved"
                          and "已为您登记退款诉求" in b["answer"]
                          and "数码 3C 售后包" not in b["answer"])
        finally:
            set_tenant_pack(TENANT2, "retail_aftersales")
            remove_seed_products()
        check(4, "租户 2 切包语义切换（保修/拦截/升级）+ 租户 1 不受影响 + 复原",
              warranty_ok and block_ok and esc_ok and tenant1_ok)

        # ---- 检查 5：反向——控制面任一文件变更 → manifest 校验红 ----
        target = os.path.join(REPO_ROOT, "base", "packs", "schema.py")
        with open(target, "rb") as f:
            original = f.read()
        ok5_before = control_plane_ok()
        try:
            with open(target, "ab") as f:
                f.write(b"\n# accept-reverse-probe\n")
            ok5_red = not control_plane_ok()
        finally:
            with open(target, "wb") as f:
                f.write(original)
        ok5_restored = control_plane_ok()
        check(5, "反向：控制面变更 → 红；复原 → PASS",
              ok5_before and ok5_red and ok5_restored)

        # ---- 检查 6：retail 迁移 v1.1.0 后判定逐字回归（四级顺序+话术逐字） ----
        import sqlite3 as _sq
        mdb = _sq.connect(":memory:")
        mdb.executescript(
            "CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER,"
            " stock INTEGER, synthetic INTEGER DEFAULT 1);"
            "CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT,"
            " amount_cents INTEGER, created_at TEXT, synthetic INTEGER DEFAULT 1);")
        mdb.execute("INSERT INTO products VALUES('P-T-001','测试法兰盘',4200,7,1)")
        mdb.execute("INSERT INTO orders VALUES('SO-T-001','P-T-001','已签收',4200,"
                    "'2026-11-14T00:00:00',1)")
        from apps.service.judge import judge
        r_esc = judge("我要投诉", retail, mdb)
        r_blk = judge("已拆封了要退款", retail, mdb)
        r_int = judge("我要退款", retail, mdb)
        r_log = judge("物流到哪了", retail, mdb)
        r_fb = judge("今天天气如何", retail, mdb)
        regression_ok = (
            # pack_version 1.2.0=M3 补充任务包 T01 D9 接线（模板去桩句+话术分支字段；
            # 授权链=CHANGE-PLAN-M3-ADJ-v1 C04+proposal D1）
            retail["pack_version"] == "1.2.0"
            and r_esc["status"] == "escalated" and r_esc["answer"] == retail["escalation_answer"]
            and r_blk["status"] == "escalated" and r_blk["answer"] == retail["block_answer"]
            and r_blk["intent"] is None  # block 不渲染意图模板（detail.intent=null 语义）
            and r_int["status"] == "resolved" and r_int["intent"] == "refund"
            and r_int["answer"].startswith("已为您登记退款诉求（合成演示）。订单 SO-T-001")
            and r_log["status"] == "resolved" and r_log["intent"] == "logistics"
            and "SO-T-001" in r_log["answer"] and "已签收" in r_log["answer"]
            and r_fb["status"] == "unresolved" and r_fb["answer"] == retail["fallback_answer"])
        check(6, "retail 判定回归（四级顺序+话术+block intent=null；包版本 1.2.0=D9 接线）",
              regression_ok)

        # ---- 检查 7：扩展点占位透传（loader 透传不执行） ----
        ep_pack = dict(digital3c)
        ep_pack["extension_points"] = {"documents_adapter": None, "cost_model": None,
                                       "approval_chain": None}
        ep = os.path.join(tmpdir, "pack-ep.json")
        with open(ep, "w", encoding="utf-8") as f:
            json.dump(ep_pack, f, ensure_ascii=False)
        loaded_ep = load_pack(ep, expect_platform="service")
        ep_ok = (loaded_ep.get("extension_points") == ep_pack["extension_points"]
                 and all(v is None for v in loaded_ep["extension_points"].values()))
        check(7, "扩展点占位透传（可载+原样保留+无实现执行）", ep_ok)

        # ---- 检查 8：pack_version 进 trace（judged 主 span detail） ----
        st, b = chat(AGENT2, "我的物流到哪了")
        pack_path = os.path.join(REPO_ROOT, "apps", "service", "packs",
                                 "retail_aftersales.json")
        with open(pack_path, "rb") as f:
            expected_pv = f"retail_aftersales@{hashlib.sha256(f.read()).hexdigest()[:8]}"
        pv_ok = False
        if st == 200:
            with open(TRACE_PATH, encoding="utf-8") as f:
                rows = [json.loads(line) for line in f if line.strip()]
            req_row = [r for r in rows if r.get("request_id") == b["request_id"]]
            if len(req_row) == 1:
                main_spans = [sp for sp in req_row[0]["spans"]
                              if ":" not in sp["name"]]
                judged_main = [sp for sp in main_spans if sp["step"] == "judged"]
                pv_ok = bool(judged_main) and \
                    judged_main[0]["detail"].get("pack_version") == expected_pv
        check(8, "pack_version 进 trace（judged 主 span detail，scenario@hash 前 8 位）",
              pv_ok, f"expected={expected_pv}")

        shutil.rmtree(tmpdir, ignore_errors=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    passed = sum(1 for r in RESULTS if r)
    print(f"\n共 {len(RESULTS)} 项检查，{passed} 项 PASS（期望 {EXPECTED_CHECKS}）")
    if len(RESULTS) != EXPECTED_CHECKS or not all(RESULTS):
        print("验收结论：存在 FAIL")
        sys.exit(1)
    print("验收结论：全部 PASS")
    sys.exit(0)


if __name__ == "__main__":
    main()
