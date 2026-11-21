"""POC 工作台业务层（A M5 T03/T04，specs/a-m5-privatization-poc specs.md S3/
design §3；FR-A11/F-09 消费=F-13 loader+seed section 复用，零 base 变更零新依赖）。

install_template(db, tenant_id, template, now)：template ∈ {machining,
maintenance}——pack 注册确认（resolve+load_pack，E6/schema 校验随载）+样本数据
装载（复用 seed 对应 section 装载器，幂等复用=数据在场则跳过不重复建）：
- machining：工艺卡知识种子（3 份）+费率卡（v1.0/v1.1）+CPQ 语料（本体/报价/
  询盘）；**装载后发布工艺卡**（开箱可演示语义=FR-A11 判据要求 published 态
  检索命中——种子口径为 draft 待发布走 API，安装器=售前快速通道并行语义，
  D-T03-2 登记）；
- maintenance：15 工单种子（load_workorder_corpus INSERT OR IGNORE 幂等）。
错模板名 ValueError → 端点层 422；LoadError（注册表/schema/平台错装）同映射。

run_checklist(db, tenant_id, now)：开箱四判据机器判据（直接调函数返回 bool+
detail，design §3 Demo 尺度口径）：
①登录=本租户 admin 行可认证（login_user 直调；凭据=seed.py 同值合成演示值，
  生产禁用；无 admin 行租户=如实 failed+原因）
②widget=路由函数直调 200+合成标注在场
③知识问答=search_factory 冒烟（预置查询"车削"命中 ≥1——D-T03-3 chunk 词面）
④CPQ 可跑=**只读形态**（D-T03-1 偏差登记：specs S3"草稿创建冒烟"vs design §3
  "接口可达（权限/表存在校验）非真实创建避免污染"——AskUserQuestion 未获回复，
  按 design §3 明文倾向执行：表在场+latest_published 费率卡+approver 持
  quote:approve 权限层校验；零写库一行可回滚，交审计定性，0013 课超时≠批准）
审计=install 成功端点层写 poc_installed 1 行（契约 §6 第 13 例，变更单②：
detail 恰两键{template,tenant_id}，session_id=null，不写 trace）；checklist
只读零审计行。时钟注入（契约 §3）：now 参数全程透传，零系统取时。
"""
import importlib.util
import json
import os
import sqlite3
from string import Template

from apps.factory.deps import FACTORY_REGISTRY_PATH, PLATFORM_PATH
from base.packs.loader import load_pack, resolve_pack_path

# FIXED_TS/种子常量单一来源=data/synthetic/seed.py（data/ 非包目录，importlib
# spec 装载——export_factory_manifest 同款先例；仅取常量零副作用）
_SEED_SPEC = importlib.util.spec_from_file_location(
    "poc_seed_ref", os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "data", "synthetic", "seed.py"))
_SEED_REF = importlib.util.module_from_spec(_SEED_SPEC)
_SEED_SPEC.loader.exec_module(_SEED_REF)
FIXED_TS = _SEED_REF.FIXED_TS
FACTORY_KNOWLEDGE_SEEDS = _SEED_REF.FACTORY_KNOWLEDGE_SEEDS

TEMPLATES = {
    "machining": {"pack_id": "machining_query", "label": "机加工知识+CPQ 模板"},
    "maintenance": {"pack_id": "maintenance", "label": "设备维保工单模板"},
}
CHECKLIST_URL = "/factory/api/poc/checklist"
CHECKLIST_QUERY = "车削"  # ③ 冒烟预置查询（种子工艺卡工序段词面——chunk=工序段
# 分块，"车削"在 KB-0-001/003 块文本内；"法兰"仅在标题不在 chunk=零命中）
# ① admin 合成演示凭据（seed.py PLATFORM_USERS admin 行同值；凭据为合成演示值，
# 生产禁用——铁律 2 邻域：非 API key，Demo 固定演示口令诚实登记）
DEMO_ADMIN_PASSWORD = "Admin-Demo-2026"
CPQ_TABLES = ("factory_quotes", "factory_inquiries", "factory_rate_cards")


def install_template(db: sqlite3.Connection, tenant_id: str, template: str,
                     now: str) -> dict:
    """一键装载（幂等）：pack 注册确认+seed section 装载；返回形状
    {template, installed, reused}。错模板名/包违规 → ValueError。"""
    spec = TEMPLATES.get(template)
    if spec is None:
        raise ValueError(f"未知模板 {template!r}（可选：machining|maintenance）")
    pack_path = resolve_pack_path(spec["pack_id"],
                                  registry_path=FACTORY_REGISTRY_PATH)
    pack = load_pack(pack_path, expect_platform="factory")  # 注册确认（schema+E6）
    reused = (_machining_reuse(db, tenant_id) if template == "machining"
              else _maintenance_reuse(db, tenant_id))
    if template == "machining":
        _load_machining_section(db, tenant_id, now)
    else:
        from apps.factory.workorder_seed import load_workorder_corpus
        load_workorder_corpus(db, tenant_id, now)  # INSERT OR IGNORE 幂等
    db.commit()
    return {"template": template, "installed": True, "reused": reused}


def _machining_reuse(db, tenant_id: str) -> bool:
    """machining 幂等标记：published 知识卡齐+CPQ 语料在场+费率卡 published
    （draft 卡在场=未开箱可演示态，不算复用——装载器会补发布）。"""
    pub_n = db.execute(
        "SELECT COUNT(*) FROM knowledge_docs WHERE tenant_id=? AND"
        " doc_type='process_card' AND status='published'",
        (tenant_id,)).fetchone()[0]
    parts_n = db.execute(
        "SELECT COUNT(*) FROM factory_parts WHERE tenant_id=?",
        (tenant_id,)).fetchone()[0]
    from apps.factory.ratecard import latest_published
    return (pub_n >= len(FACTORY_KNOWLEDGE_SEEDS) and parts_n > 0
            and latest_published(db) is not None)


def _maintenance_reuse(db, tenant_id: str) -> bool:
    tables = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    if "factory_workorders" not in tables:
        return False
    return db.execute(
        "SELECT COUNT(*) FROM factory_workorders WHERE tenant_id=?",
        (tenant_id,)).fetchone()[0] > 0


def _load_machining_section(db, tenant_id: str, now: str) -> None:
    """machining section（seed_factory_tenant 同款装载器复用）：知识卡（缺则建；
    draft 卡补发布=开箱可演示 D-T03-2）/费率卡（缺 published 则 seed）/CPQ 语料
    （缺则载）。全部步骤幂等，重复安装零新建。"""
    from apps.factory.chunking import chunk_process_card
    from apps.factory.cpq_seed import load_cpq_corpus
    from apps.factory.ratecard import latest_published, seed_rate_cards
    from apps.factory.search import ensure_factory_schema, set_ext_valid_to
    from base.knowledge.store import create_document, publish as kb_publish

    ensure_factory_schema(db)
    kb_n = db.execute(
        "SELECT COUNT(*) FROM knowledge_docs WHERE tenant_id=? AND"
        " doc_type='process_card'", (tenant_id,)).fetchone()[0]
    if kb_n < len(FACTORY_KNOWLEDGE_SEEDS):
        for fields in FACTORY_KNOWLEDGE_SEEDS:
            title = f"{fields['零件号']} {fields['名称']} 工艺卡（合成演示数据）"
            content = "\n".join(f"{k}：{fields[k]}" for k in fields)
            chunks = chunk_process_card({"title": title, "content": content,
                                         "fields": dict(fields)})
            doc = create_document(db, tenant_id, "process_card", title,
                                  content, chunks, now=now)
            set_ext_valid_to(db, doc["id"], fields["效期止"])
    # 发布 draft 工艺卡（D-T03-2：开箱可演示语义——draft 检索零命中，S1 判据
    # 要求 published 命中；独立于新建步=种子既有 draft 卡同样补发布；仅发布
    # draft 行，published/deprecated 不触碰）
    for row in db.execute(
            "SELECT id FROM knowledge_docs WHERE tenant_id=? AND"
            " doc_type='process_card' AND status='draft'",
            (tenant_id,)).fetchall():
        kb_publish(db, row[0], now=now)
    if latest_published(db) is None:
        seed_rate_cards(db, tenant_id, now)
    parts_n = db.execute(
        "SELECT COUNT(*) FROM factory_parts WHERE tenant_id=?",
        (tenant_id,)).fetchone()[0]
    if parts_n == 0:
        load_cpq_corpus(db, tenant_id)


def run_checklist(db: sqlite3.Connection, tenant_id: str, now) -> dict:
    """开箱四判据机器判据（只读；零审计行零写库——④ 见模块头 D-T03-1）。"""
    return {"tenant_id": tenant_id,
            "criteria": [
                _criterion_login(tenant_id),
                _criterion_widget(),
                _criterion_search(db, tenant_id, now),
                _criterion_cpq(db, tenant_id),
            ],
            "all_green": None}  # 组装后由端点层置值


def finalize_checklist(report: dict) -> dict:
    """all_green=四判据全 ok（纯函数，便于测试）。"""
    report["all_green"] = all(c["ok"] for c in report["criteria"])
    return report


def _criterion_login(tenant_id: str) -> dict:
    """①登录：本租户 admin 行经 login_user 直调可认证（合成演示凭据）。"""
    conn = sqlite3.connect(PLATFORM_PATH)
    try:
        row = conn.execute(
            "SELECT username FROM users WHERE tenant_id=? AND role='admin'"
            " AND active=1 LIMIT 1", (tenant_id,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return {"name": "login", "ok": False,
                "detail": {"reason": "本租户无 admin 角色用户（开箱演示租户="
                                     "factory_demo；如实 failed 不编造）"}}
    from base.tenants.auth import AuthError, login_user
    conn = sqlite3.connect(PLATFORM_PATH)
    try:
        try:
            principal = login_user(conn, row[0], DEMO_ADMIN_PASSWORD)
        except AuthError:
            return {"name": "login", "ok": False,
                    "detail": {"username": row[0],
                               "reason": "admin 凭据认证失败（如实 failed）"}}
    finally:
        conn.close()
    return {"name": "login", "ok": True, "detail": {"username": row[0]}}


def _criterion_widget() -> dict:
    """②widget：路由函数直调 200+合成标注在场（design §3 直接调函数口径）。"""
    from fastapi.responses import HTMLResponse
    from apps.factory.routers.factory import widget
    resp = widget()
    ok = (isinstance(resp, HTMLResponse) and resp.status_code == 200
          and "合成演示数据" in resp.body.decode("utf-8"))
    return {"name": "widget", "ok": ok,
            "detail": {"status": resp.status_code,
                       "synthetic_label":
                           "合成演示数据" in resp.body.decode("utf-8")}}


def _criterion_search(db, tenant_id: str, now) -> dict:
    """③知识问答：search_factory 冒烟预置查询命中 ≥1（published 态）。"""
    from apps.factory.search import search_factory
    results = search_factory(db, CHECKLIST_QUERY, tenant_id, now)
    return {"name": "knowledge_search", "ok": len(results) >= 1,
            "detail": {"query": CHECKLIST_QUERY, "hits": len(results)}}


def _criterion_cpq(db, tenant_id: str) -> dict:
    """④CPQ 可跑=只读形态（D-T03-1）：表在场+published 费率卡+approver 持
    quote:approve 权限层校验——零写库（真实创建冒烟形态待计划会话拍板）。"""
    from apps.factory.ratecard import latest_published
    from base.tenants.rbac import authorize
    tables = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    tables_ok = all(t in tables for t in CPQ_TABLES)
    rate_ok = latest_published(db) is not None
    perm_ok = authorize({"principal_type": "user", "role": "approver"},
                        "quote:approve")
    ok = tables_ok and rate_ok and perm_ok
    return {"name": "cpq", "ok": ok,
            "detail": {"form": "read_only_reachability", "tables": tables_ok,
                       "rate_card_published": rate_ok,
                       "approver_can_approve": perm_ok}}


# ============ view 页（T04，S3"POC 页面"；ADR-007 string.Template 薄层先例） ============

_VIEW_HTML = Template("""<!DOCTYPE html>
<html lang="zh">
<head><meta charset="utf-8">
<title>POC 工作台（合成演示数据）</title></head>
<body>
<h1>POC 工作台——售前开箱演示（租户 $tenant）</h1>
<p><strong>合成演示数据</strong> · 规则替身（非模型判定）· 只计量不收费</p>
<h2>一、模板列表（一键装载）</h2>
<table border="1" cellpadding="4" cellspacing="0">
<tr><th>template</th><th>说明</th><th>pack</th><th>安装（curl 示例）</th></tr>
$template_rows
</table>
<p>安装响应：<code>{"installed": true, "checklist_url": "/factory/api/poc/checklist"}</code>
（幂等：重复安装=复用既有数据不重复建；错模板名=422）。</p>
<h2>二、开箱验收 checklist（机器判据实时结果）</h2>
<p>all_green=<strong>$all_green</strong>（GET /factory/api/poc/checklist 同源数据）</p>
<table border="1" cellpadding="4" cellspacing="0">
<tr><th>判据</th><th>结果</th><th>明细</th></tr>
$criteria_rows
</table>
<p>判据说明：①登录=本租户 admin 凭据可认证 ②widget=GET /factory/api/widget 200+合成标注
③知识问答=search 冒烟命中 ④CPQ 可跑=只读形态（表/费率卡/权限校验——D-T03-1 形态登记，
详见 RETURN）。</p>
<h2>三、演示入口</h2>
<ul>
  <li>widget：<code>GET /factory/api/widget</code></li>
  <li>知识问答：<code>POST /factory/api/chat</code>（工厂租户 token）</li>
  <li>CPQ：<code>POST /factory/api/inquiries</code> → <code>POST /factory/api/quotes</code></li>
</ul>
</body>
</html>
""")


def build_view_html(tenant_id: str, report: dict) -> str:
    """POC 页渲染（S3：模板列表/安装按钮说明/checklist 结果渲染；只读零副作用）。"""
    template_rows = "".join(
        f"<tr><td><code>{tid}</code></td><td>{spec['label']}</td>"
        f"<td><code>{spec['pack_id']}</code></td>"
        f"<td><code>POST /factory/api/poc/install-template"
        f' {{"template": "{tid}"}}</code></td></tr>'
        for tid, spec in sorted(TEMPLATES.items()))
    label_map = {"login": "①登录（admin 凭据可认证）",
                 "widget": "②widget 可达（200+合成标注）",
                 "knowledge_search": "③知识问答可跑（search 冒烟命中）",
                 "cpq": "④CPQ 可跑（只读形态校验）"}
    criteria_rows = "".join(
        f"<tr><td>{label_map.get(c['name'], c['name'])}</td>"
        f"<td>{'✅ 绿' if c['ok'] else '❌ 红'}</td>"
        f"<td><code>{json.dumps(c['detail'], ensure_ascii=False)}</code></td></tr>"
        for c in report["criteria"])
    return _VIEW_HTML.substitute(tenant=tenant_id, template_rows=template_rows,
                                 all_green="全绿（开箱可演示成立）"
                                           if report["all_green"] else "存在红项（如实展示）",
                                 criteria_rows=criteria_rows)
