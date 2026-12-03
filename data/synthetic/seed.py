#!/usr/bin/env python3
"""合成种子数据生成器（切片 1 design §3 逐字定义，不得改名/改值/加行）。

每租户一个 SQLite 文件 data/tenants/{tenant_id}.db；幂等（重跑先删旧库文件）；
created_at 固定 "2026-11-14T00:00:00"（禁用 datetime.now，保证确定性）；
全部 synthetic=1；products/orders 按 ID 升序插入。

切片 2 增补：身份库 data/tenants/platform.db（切片 2 design §1/§2 逐字，
不得改名/改值/加行；凭据为合成演示值，生产禁用）。
A M1 增补（specs/a-m1-skeleton design §3 授权，tasks T02）：factory_demo 租户行/
3 用户/tenant_config 行/工厂最小库=sessions+messages 子集——B 侧种子行零改动
（加行不改行），tests/factory/test_factory_rbac.py B 行守护。
A M2 增补（specs/a-m2-knowledge design §6 授权，tasks T08）：factory_demo.db 加
knowledge 系表（base ensure_schema+factory ext 附属表）+最小种子=3 份工艺卡
JSON 直存（draft 待发布；PDF 样本走导入端点演示端到端——design §6 D-B1）。
A M3 增补（specs/a-m3-qa-eval tasks T03 预授权只增不减）：factory_replenish_tickets
表（补录工单，design §3 列集逐字；apps/factory/replenish.py 同 DDL 幂等 ensure）。
A M4-1 增补（specs/a-m4-1-cpq design §2/tasks T01 预授权+D-T01-1 用户亲批
2026-11-20）：factory_demo_2 第二工厂租户全行入库（tenant/tenant_config/2 用户
加行不改行，B 侧行零改动）+CPQ 表族 9 表（design §2 DDL 逐字；apps/factory 自持，
ratecard.py 同 DDL 幂等 ensure）+费率卡种子两行（PRD-A §4.1 参数逐字，
published_at=FIXED_TS 注入钟）。
A M4-2 增补（specs/a-m4-2-ops-team-roi design §2/tasks T03 预授权只增不减）：
factory_workorders 表（设备工单，MW- 前缀；apps/factory/workorder.py WORKORDERS_DDL
同 DDL 幂等 ensure）+15 工单种子（seed 固定=workorder_seed.WORKORDER_SEED 字面
常量，状态分布 4+3+3+5，equipment ⊆ maintenance 包设备 5 台；不入知识 FTS=
评测零干扰 D-T02-1）。
"""
import json
import os
import secrets
import sqlite3
import sys

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if BASE not in sys.path:
    # 支持以脚本方式直跑（subprocess: python data/synthetic/seed.py）时 import base.*：
    # 脚本方式的 sys.path[0] 是脚本目录，不含仓库根，须自举。
    sys.path.insert(0, BASE)

# pbkdf2 哈希算法单一来源：base/tenants/auth.py（种子与认证共用同一实现）
from base.tenants.auth import PBKDF2_ITERATIONS, hash_secret  # noqa: E402,F401

# A M2 T08：knowledge 系表机制复用（base store+factory ext 附属表——apps/factory
# __init__ 为空，不拉 fastapi；判定/场景包零触碰）
from apps.factory.chunking import chunk_process_card  # noqa: E402
from apps.factory.search import (  # noqa: E402
    ensure_factory_schema, set_ext_valid_to)
from base.knowledge.store import create_document, ensure_schema as kb_ensure_schema  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# 测试隔离：TENANT_DB_DIR 指向会话隔离副本，seed 子进程（reset_state）自动落隔离库；
# 生产未设该变量时行为与历史完全一致。test_seed 用 monkeypatch 覆盖本变量仍生效。
from base.tenants.paths import tenants_dir  # noqa: E402

TENANT_DIR = str(tenants_dir())
FIXED_TS = "2026-11-14T00:00:00"

# 数据生成单一来源=scripts/gen_data.py（B-S5 T01：替换切片 1 内联种子逻辑；
# 前 3 商品/订单冻结表随 gen_data 迁移，由 test_gen_data 逐字断言守护）
from scripts.gen_data import build_tenant_data  # noqa: E402

SCHEMA = """
CREATE TABLE products(
  id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER, stock INTEGER,
  synthetic INTEGER DEFAULT 1);
CREATE TABLE orders(
  id TEXT PRIMARY KEY, product_id TEXT, status TEXT, amount_cents INTEGER,
  created_at TEXT, synthetic INTEGER DEFAULT 1);
CREATE TABLE sessions(
  id TEXT PRIMARY KEY, tenant_id TEXT, principal_id TEXT, created_at TEXT);
CREATE TABLE messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, text TEXT,
  request_id TEXT, created_at TEXT);
CREATE TABLE billable_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, session_id TEXT,
  event_type TEXT, created_at TEXT);
"""


def _remove_stale_db(path: str) -> None:
    """幂等删除旧库文件：缺文件=已达成删除语义（与 conftest 隔离层并发清理
    竞态时，宿主 safe-delete 包装层会对已消失目标抛 -43 形态 OSError，
    复核缺失即放行；文件仍在的真实失败照常上抛）。"""
    if not os.path.exists(path):
        return
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
    except OSError:
        if os.path.exists(path):
            raise


def _tmp_db_path(db_path: str) -> str:
    """本轮建库临时路径（带 pid 隔离并发；2026-12-03 伪影根治批）。"""
    return f"{db_path}.{os.getpid()}.seedtmp"


def _clear_tmp_sidecars(tmp_path: str) -> None:
    """清理临时库可能残留的 sidecar（journal/wal/shm）——仅在异常残留时发生。"""
    for suffix in ("-journal", "-wal", "-shm"):
        _remove_stale_db(tmp_path + suffix)


def _publish_db(tmp_path: str, db_path: str) -> None:
    """原子替换：rename 语义不经过宿主 shim 拦截的 unlink API，
    且消除「exists→remove」竞态窗口（2026-12-03 伪影根治批）。"""
    conn_close_sidecars(tmp_path)
    os.replace(tmp_path, db_path)


def conn_close_sidecars(tmp_path: str) -> None:
    """close 后清理 tmp 库可能残留的 sidecar（正常 close 无残留，防御性）。"""
    _clear_tmp_sidecars(tmp_path)


def seed_tenant(tenant_id: str, data: dict) -> str:
    """重建单个租户库（原子替换：临时库写完 os.replace 覆盖）。返回库文件路径。"""
    db_path = os.path.join(TENANT_DIR, f"{tenant_id}.db")
    tmp_path = _tmp_db_path(db_path)
    _remove_stale_db(tmp_path)
    _clear_tmp_sidecars(tmp_path)
    conn = sqlite3.connect(tmp_path)
    try:
        conn.executescript(SCHEMA)
        from base.knowledge.store import ensure_schema
        ensure_schema(conn)
        conn.executemany(
            "INSERT INTO products(id, name, price_cents, stock, synthetic)"
            " VALUES(?,?,?,?,?)",
            [(p["id"], p["name"], p["price_cents"], p["stock"], p["synthetic"])
             for p in data["products"]],
        )
        conn.executemany(
            "INSERT INTO orders(id, product_id, status, amount_cents, created_at, synthetic)"
            " VALUES(?,?,?,?,?,?)",
            [(o["id"], o["product_id"], o["status"], o["amount_cents"],
              o["created_at"], o["synthetic"]) for o in data["orders"]],
        )
        conn.commit()
        _seed_knowledge(conn, tenant_id, data)
        conn.commit()
    finally:
        conn.close()
    _publish_db(tmp_path, db_path)
    return db_path


def _seed_knowledge(conn, tenant_id: str, data: dict) -> None:
    """知识种子（design §2）：30 FAQ+5 政策 published、额外 1 FAQ=draft、1 政策=deprecated。

    入库即分块打标（base/knowledge/chunk.py）；FTS 仅含当前 published 版本（store 挂点）。
    """
    from base.knowledge.chunk import chunk_content
    from base.knowledge.store import create_document, deprecate, publish

    for faq in data["faqs"]:
        doc = create_document(conn, tenant_id, "faq", faq["title"], faq["content"],
                              chunk_content("faq", faq["title"], faq["content"]),
                              now=FIXED_TS)  # SEC1 T09/S10：确定性（探针⑫）
        if faq["status"] == "published":
            publish(conn, doc["id"], now=FIXED_TS)
        # draft 保持 draft
    for policy in data["policies"]:
        doc = create_document(conn, tenant_id, "policy", policy["title"],
                              policy["content"],
                              chunk_content("policy", policy["title"], policy["content"]),
                              now=FIXED_TS)
        if policy["status"] in ("published", "deprecated"):
            publish(conn, doc["id"], now=FIXED_TS)
        if policy["status"] == "deprecated":
            deprecate(conn, doc["id"], now=FIXED_TS)


# ============ 切片 2：身份库 platform.db（design §1 DDL 逐字 / §2 种子逐字） ============

PLATFORM_DDL = """
CREATE TABLE tenants(
  id TEXT PRIMARY KEY, name TEXT, seat_limit INTEGER, created_at TEXT);
CREATE TABLE users(
  id TEXT PRIMARY KEY, username TEXT UNIQUE, password_hash TEXT, password_salt TEXT,
  display_name TEXT, tenant_id TEXT, role TEXT, active INTEGER, created_at TEXT);
CREATE TABLE service_accounts(
  id TEXT PRIMARY KEY, name TEXT UNIQUE, tenant_id TEXT,
  client_secret_hash TEXT, client_secret_salt TEXT, actions TEXT,
  active INTEGER, created_at TEXT);
CREATE TABLE auth_tokens(
  token TEXT PRIMARY KEY, principal_type TEXT, principal_id TEXT, tenant_id TEXT,
  role TEXT, actions TEXT, created_at TEXT);
CREATE TABLE tenant_config(
  tenant_id TEXT PRIMARY KEY, gateway_mode TEXT,
  fast_base_url TEXT, quality_base_url TEXT,
  api_key_ref TEXT,
  rate_limit_rps INTEGER,
  pack_id TEXT,  -- B-S7 S3：租户场景包选择（默认 retail_aftersales）
  updated_at TEXT);
"""

# B-S4 网关租户配置默认（specs/b-m4-gateway design §1 种子默认逐字）：
# 两租户均 rule_stand_in / fast=quality=mock 端点 / MODEL_API_KEY（环境变量名引用，非值）/ rps=5
TENANT_CONFIG_DEFAULTS = [
    ("retail_demo_1", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, "retail_aftersales", FIXED_TS),
    ("retail_demo_2", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, "retail_aftersales", FIXED_TS),
    # A M1 T02 加行（specs/a-m1-skeleton design §3 授权，B 两行零改动）：
    # factory_demo 场景包=machining_query（工厂注册表，apps/factory/packs/registry.json）
    ("factory_demo", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, "machining_query", FIXED_TS),
    # A M4-1 T01 加行（D-T01-1 用户亲批 2026-11-20，factory_demo 行零改动）
    ("factory_demo_2", "rule_stand_in", "http://127.0.0.1:8001/v1",
     "http://127.0.0.1:8001/v1", "MODEL_API_KEY", 5, "machining_query", FIXED_TS),
]

PLATFORM_TENANTS = [
    ("retail_demo_1", "零售演示租户 1", 5, FIXED_TS),
    ("retail_demo_2", "零售演示租户 2", 2, FIXED_TS),
    ("factory_demo", "机加工演示租户（合成演示数据）", 5, FIXED_TS),  # A M1 T02 加行
    ("factory_demo_2", "机加工演示租户 2（合成演示数据）", 5, FIXED_TS),  # A M4-1 T01 加行（D-T01-1 用户亲批）
]

# (id, username, password, tenant_id, role)；display_name=username（design §2 未给显示名，取最小合成值）
PLATFORM_USERS = [
    ("U-1-001", "admin_1", "Admin-Demo-2026", "retail_demo_1", "admin"),
    ("U-1-002", "agent_1", "Agent-Demo-2026", "retail_demo_1", "agent"),
    ("U-1-003", "viewer_1", "Viewer-Demo-2026", "retail_demo_1", "viewer"),
    ("U-2-001", "admin_2", "Admin-Demo-2026", "retail_demo_2", "admin"),
    ("U-2-002", "agent_2", "Agent-Demo-2026", "retail_demo_2", "agent"),
    ("U-2-003", "viewer_2", "Viewer-Demo-2026", "retail_demo_2", "viewer"),
    # A M1 T02 加行（specs/a-m1-skeleton design §3：知识工程师/审批人/域 admin；凭据合成演示值，
    # 与 tests/factory 夹具逐字一致）
    ("U-F-001", "admin_f1", "Admin-Demo-2026", "factory_demo", "admin"),
    ("U-F-002", "knowledge_engineer_1", "KE-Demo-2026", "factory_demo", "knowledge_engineer"),
    ("U-F-003", "approver_1", "AP-Demo-2026", "factory_demo", "approver"),
    # A M4-1 T01 加行（D-T01-1 用户亲批 2026-11-20，factory_demo 三行零改动）
    ("U-F-004", "knowledge_engineer_2", "KE2-Demo-2026", "factory_demo_2", "knowledge_engineer"),
    ("U-F-005", "approver_2", "AP2-Demo-2026", "factory_demo_2", "approver"),
]

# (id, name, client_secret, tenant_id, actions)
PLATFORM_SERVICE_ACCOUNTS = [
    ("SA-1-001", "svc_after_sales_1", "Svc-Demo-2026", "retail_demo_1", ["chat:send"]),
    ("SA-2-001", "svc_after_sales_2", "Svc-Demo-2026", "retail_demo_2", ["chat:send"]),
]

# ============ A M1：工厂租户最小库（specs/a-m1-skeleton design §3） ============
# 骨架期只用 sessions/messages（复用 B schema 子集），不建 orders/products/knowledge
# 表——机加工零件/工序 config 数据随包 data 槽（apps/factory/packs/machining_query.json）。

FACTORY_SCHEMA = """
CREATE TABLE sessions(
  id TEXT PRIMARY KEY, tenant_id TEXT, principal_id TEXT, created_at TEXT);
CREATE TABLE messages(
  id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT, role TEXT, text TEXT,
  request_id TEXT, created_at TEXT);
CREATE TABLE billable_events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, request_id TEXT, session_id TEXT,
  event_type TEXT, created_at TEXT);
CREATE TABLE factory_replenish_tickets(
  id TEXT PRIMARY KEY, tenant_id TEXT, query_text TEXT, status TEXT,
  created_request_id TEXT, created_at TEXT, resolution TEXT,
  resolved_doc_id TEXT, resolved_at TEXT);
-- A M4-1 T01（specs/a-m4-1-cpq design §2 DDL 逐字；apps/factory 自持，
-- ratecard.py RATE_CARD_DDL/quotes.py 同 DDL 幂等 ensure——replenish 先例）
CREATE TABLE IF NOT EXISTS factory_rate_cards(
  version TEXT PRIMARY KEY, tenant_id TEXT, status TEXT, params TEXT,
  published_at TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_inquiries(
  id TEXT PRIMARY KEY, tenant_id TEXT, part_no TEXT, qty INTEGER,
  requirements TEXT, status TEXT, created_by TEXT, created_at TEXT,
  synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quotes(
  id TEXT PRIMARY KEY, tenant_id TEXT, inquiry_id TEXT, part_no TEXT,
  qty INTEGER, status TEXT, rate_card_version TEXT, total_cents INTEGER,
  created_by TEXT, created_at TEXT, issued_by TEXT, issued_at TEXT,
  signature TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_quote_layers(
  quote_id TEXT, tenant_id TEXT, layer TEXT, name TEXT,
  amount_cents INTEGER, inputs TEXT, refs TEXT, synthetic INTEGER,
  PRIMARY KEY(quote_id, layer));
CREATE TABLE IF NOT EXISTS factory_quote_outcomes(
  quote_id TEXT PRIMARY KEY, tenant_id TEXT, won INTEGER, reason TEXT,
  actual_minutes INTEGER, actual_yield TEXT, recorded_by TEXT,
  recorded_at TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_workorders(
  id TEXT PRIMARY KEY, tenant_id TEXT, equipment_id TEXT, fault_desc TEXT,
  status TEXT, fix_plan TEXT, fix_citations TEXT, fix_summary TEXT,
  replenish_ticket_id TEXT, created_request_id TEXT, created_at TEXT,
  fix_confirmed_at TEXT, closed_at TEXT, synthetic INTEGER);
CREATE TABLE IF NOT EXISTS factory_parts(
  tenant_id TEXT, part_no TEXT, name TEXT, blank_l_mm TEXT, blank_w_mm TEXT,
  blank_h_mm TEXT, material_grade TEXT, drawing_no TEXT, synthetic INTEGER,
  PRIMARY KEY(tenant_id, part_no));
CREATE TABLE IF NOT EXISTS factory_processes(
  tenant_id TEXT, part_no TEXT, seq INTEGER, name TEXT, equipment_id TEXT,
  minutes_per_piece TEXT, outsourced INTEGER, synthetic INTEGER,
  PRIMARY KEY(tenant_id, part_no, seq));
CREATE TABLE IF NOT EXISTS factory_equipment(
  tenant_id TEXT, equipment_id TEXT, name TEXT, rate_cents_per_hour INTEGER,
  synthetic INTEGER, PRIMARY KEY(tenant_id, equipment_id));
CREATE TABLE IF NOT EXISTS factory_materials(
  tenant_id TEXT, grade TEXT, unit_price_cents_per_kg INTEGER,
  density_g_cm3 TEXT, synthetic INTEGER, PRIMARY KEY(tenant_id, grade));
"""
# billable_events 空表入子集（D-T05-2）：specs S2 授予 dashboard:view→B 看板（控制面
# 行业无关）对租户库查 billable_events 计数，缺表=500。A M4-1 T08 起计量接线
# （D-A2 解除=方案 B：chat resolved→metered(resolution)+签发→metered(quote_issued)，
# CHANGE-PLAN-A4-CPQ-v1 ②）——本表不再恒空（tests/factory 断言承载）。


# A M2 T08：最小工艺卡种子（3 份 JSON 直存，draft 待发布；合成演示数据）
FACTORY_KNOWLEDGE_SEEDS = [
    {"零件号": "TK-2026-0001", "名称": "演示法兰", "版本": "A",
     "工序路线": "下料→车削→检验", "材料": "45钢", "数量": "50件",
     "效期止": "2027-06-30"},
    {"零件号": "TK-2026-0002", "名称": "演示轴套", "版本": "B",
     "工序路线": "下料→铣削→钻孔→检验", "材料": "40Cr", "数量": "80件",
     "效期止": "2027-03-15"},
    {"零件号": "TK-2026-0003", "名称": "演示齿轮坯", "版本": "A1",
     "工序路线": "锻造→正火→车削→磨削→检验", "材料": "20钢", "数量": "30件",
     "效期止": "2027-12-31"},
]


# A M4-1 T01（D-T01-1 用户亲批 2026-11-20）：工厂租户全集=双租户（D-T01-1 全行
# 入库；本体/报价/询盘按租户分库装载随 T04 CPQ 生成器接线）
FACTORY_TENANTS = ("factory_demo", "factory_demo_2")

def seed_factory_tenant() -> list:
    """重建工厂租户库（幂等：先删旧文件）。A M4-1 T01 起=双租户循环。

    A M2 T08：knowledge 系表（base ensure_schema+factory ext）+3 份工艺卡种子
    （draft 态待发布，发布走 API/accept_factory 端到端演示路径）。
    A M4-1 T01：CPQ 表族（design §2）+费率卡种子两行（PRD-A §4.1 参数逐字，
    published_at=FIXED_TS 注入钟——apps.factory.ratecard.seed_rate_cards）。
    CPQ 语料装载=apps.factory.cpq_seed.load_cpq_corpus（T11 自纠拆分独立模块）。
    返回=factory_demo 库路径（既有 5 处调用面【gen_factory_qa_eval/
    gen_factory_public_eval/test_factory_rag/replenish/public_eval】形状兼容；
    factory_demo_2 库为同批重建的姊妹库，调用方零改动）。"""
    from apps.factory.cpq_seed import load_cpq_corpus
    from apps.factory.ratecard import seed_rate_cards
    from apps.factory.workorder_seed import load_workorder_corpus
    paths = []
    for tenant_id in FACTORY_TENANTS:
        db_path = os.path.join(TENANT_DIR, f"{tenant_id}.db")
        tmp_path = _tmp_db_path(db_path)
        _remove_stale_db(tmp_path)
        _clear_tmp_sidecars(tmp_path)
        conn = sqlite3.connect(tmp_path)
        try:
            conn.executescript(FACTORY_SCHEMA)
            kb_ensure_schema(conn)          # knowledge 系表（v1.1 含 metadata 槽位）
            ensure_factory_schema(conn)     # factory_knowledge_ext（A 自持附属表）
            for fields in FACTORY_KNOWLEDGE_SEEDS:
                title = f"{fields['零件号']} {fields['名称']} 工艺卡（合成演示数据）"
                content = "\n".join(f"{k}：{fields[k]}" for k in fields)
                chunks = chunk_process_card({"title": title, "content": content,
                                             "fields": dict(fields)})
                doc = create_document(conn, tenant_id, "process_card", title,
                                      content, chunks, now=FIXED_TS)
                set_ext_valid_to(conn, doc["id"], fields["效期止"])
            seed_rate_cards(conn, tenant_id, FIXED_TS)  # 费率卡两行（S1）
            load_cpq_corpus(conn, tenant_id)  # CPQ 语料（T04：本体+报价+询盘）
            load_workorder_corpus(conn, tenant_id, FIXED_TS)  # 15 工单种子（A M4-2 T03）
            conn.commit()
        finally:
            conn.close()
        _publish_db(tmp_path, db_path)
        paths.append(db_path)
    return paths[0]  # factory_demo 路径（调用面形状兼容，A M1–M3 先例）


def seed_platform() -> str:
    """重建身份库 platform.db（幂等：先删旧文件）。返回库文件路径。"""
    platform_path = os.path.join(TENANT_DIR, "platform.db")
    tmp_path = _tmp_db_path(platform_path)
    _remove_stale_db(tmp_path)
    _clear_tmp_sidecars(tmp_path)
    conn = sqlite3.connect(tmp_path)
    try:
        conn.executescript(PLATFORM_DDL)
        conn.executemany(
            "INSERT INTO tenants(id, name, seat_limit, created_at) VALUES(?,?,?,?)",
            PLATFORM_TENANTS,
        )
        user_rows = []
        for uid, username, password, tenant_id, role in PLATFORM_USERS:
            salt = secrets.token_hex(8)
            user_rows.append(
                (uid, username, hash_secret(password, salt), salt, username,
                 tenant_id, role, 1, FIXED_TS)
            )
        conn.executemany(
            "INSERT INTO users(id, username, password_hash, password_salt, display_name,"
            " tenant_id, role, active, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
            user_rows,
        )
        sa_rows = []
        for sa_id, name, client_secret, tenant_id, actions in PLATFORM_SERVICE_ACCOUNTS:
            salt = secrets.token_hex(8)
            sa_rows.append(
                (sa_id, name, hash_secret(client_secret, salt), salt,
                 json.dumps(actions), tenant_id, 1, FIXED_TS)
            )
        conn.executemany(
            "INSERT INTO service_accounts(id, name, client_secret_hash, client_secret_salt,"
            " actions, tenant_id, active, created_at) VALUES(?,?,?,?,?,?,?,?)",
            sa_rows,
        )
        conn.executemany(
            "INSERT INTO tenant_config(tenant_id, gateway_mode, fast_base_url,"
            " quality_base_url, api_key_ref, rate_limit_rps, pack_id, updated_at)"
            " VALUES(?,?,?,?,?,?,?,?)",
            TENANT_CONFIG_DEFAULTS,
        )
        conn.commit()
    finally:
        conn.close()
    _publish_db(tmp_path, platform_path)
    return platform_path


def main() -> None:
    os.makedirs(TENANT_DIR, exist_ok=True)
    from scripts.gen_data import write_manifest
    write_manifest()
    for tenant_id in ("retail_demo_1", "retail_demo_2"):
        seed_tenant(tenant_id, build_tenant_data(tenant_id))
    seed_factory_tenant()  # A M1 T02 最小库；A M4-1 T01 起双工厂租户（D-T01-1）
    seed_platform()
    print("合成演示数据已生成：2 租户 × 20 商品 × 50 订单（合成演示数据）")
    print("合成演示账号已生成：11 用户 + 2 服务账号（凭据为合成演示值，生产禁用；"
          "A M4-1 起 factory_demo/factory_demo_2 双工厂租户：3+2 用户+CPQ 表族"
          "+费率卡种子）")


if __name__ == "__main__":
    main()
