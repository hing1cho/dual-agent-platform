"""FastAPI 装配层：无业务逻辑，控制流为确定性代码（design §6）。

每次成功完成判定的 /api/chat 请求恰好写 3 行审计：
received → judged →（resolved: metered；escalated/unresolved: responded）。
错误路径（404/422）不写审计（specs.md S5 / design §9）。
"""
import datetime
import os
import sqlite3
import uuid

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse

from apps.service.judge import load_pack
from base.audit.log import log_step
from base.billing.meter import record_event
from base.gateway.stub import stand_in_reply

app = FastAPI(title="ServiceAgent 行走骨架（合成演示数据）")

REPO_ROOT = os.getcwd()  # 服务/脚本/测试必须从仓库根启动（design §1）
PACK_PATH = os.path.join("apps", "service", "packs", "retail_aftersales.json")
AUDIT_PATH = os.path.join("logs", "audit.jsonl")
TENANT_DIR = os.path.join("data", "tenants")
PACK = load_pack(PACK_PATH)

SEED_TENANTS = ("retail_demo_1", "retail_demo_2")


def _db_path(tenant_id: str) -> str:
    return os.path.join(TENANT_DIR, f"{tenant_id}.db")


def _connect(tenant_id: str) -> sqlite3.Connection:
    return sqlite3.connect(_db_path(tenant_id))


@app.get("/api/health")
def health():
    return {"ok": True}


@app.post("/api/chat")
async def chat(req: Request):
    body = await req.json()
    tenant_id = body.get("tenant_id")
    text = body.get("text")
    session_id = body.get("session_id")

    # 错误路径：不写审计（design §9）
    if tenant_id not in SEED_TENANTS or not os.path.exists(_db_path(tenant_id)):
        return JSONResponse(status_code=404, content={"error": "unknown_tenant"})
    if not isinstance(text, str) or not text.strip():
        return JSONResponse(status_code=422, content={"error": "empty_text"})

    request_id = f"req-{uuid.uuid4().hex[:12]}"

    db = _connect(tenant_id)
    try:
        if session_id is None:
            session_id = f"sess-{uuid.uuid4().hex[:12]}"
            db.execute("INSERT INTO sessions(id, tenant_id, created_at) VALUES(?,?,?)",
                       (session_id, tenant_id,
                        datetime.datetime.now().isoformat(timespec="seconds")))
            db.commit()
        else:
            owned = db.execute("SELECT 1 FROM sessions WHERE id=? AND tenant_id=?",
                               (session_id, tenant_id)).fetchone()
            if not owned:
                return JSONResponse(status_code=404, content={"error": "unknown_session"})

        # 1) received
        log_step(request_id, tenant_id, session_id, "received", {"text_len": len(text)},
                 path=AUDIT_PATH)

        # 2) judge（经网关替身转发）
        result = stand_in_reply(text, PACK, db)
        status, answer, intent = result["status"], result["answer"], result["intent"]
        log_step(request_id, tenant_id, session_id, "judged",
                 {"status": status, "intent": intent}, path=AUDIT_PATH)

        # 3) metered（仅 resolved）/ responded（escalated/unresolved，不计量）
        if status == "resolved":
            record_event(db, request_id, session_id, "resolution")
            log_step(request_id, tenant_id, session_id, "metered",
                     {"event_type": "resolution"}, path=AUDIT_PATH)
            billable = True
        else:
            log_step(request_id, tenant_id, session_id, "responded",
                     {"status": status}, path=AUDIT_PATH)
            billable = False

        db.execute("INSERT INTO messages(session_id, role, text, request_id, created_at) "
                   "VALUES(?,?,?,?,?)",
                   (session_id, "user", text, request_id,
                    datetime.datetime.now().isoformat(timespec="seconds")))
        db.commit()
    finally:
        db.close()

    return {
        "request_id": request_id,
        "session_id": session_id,
        "status": status,
        "answer": answer,
        "mode": "rule_stand_in",
        "billable": billable,
        "synthetic": True,
    }


@app.get("/widget")
def widget():
    return FileResponse(os.path.join("apps", "service", "static", "widget.html"),
                        media_type="text/html")


@app.get("/static/widget.js")
def widget_js():
    return FileResponse(os.path.join("apps", "service", "static", "widget.js"),
                        media_type="application/javascript")


@app.get("/dashboard")
def dashboard():
    return HTMLResponse(render_dashboard())


def render_dashboard() -> str:
    """服务端渲染看板（string.Template，不引模板引擎）。

    计数来源：sessions/messages/billable_events 查业务库；三态计数查审计日志
    judged 行（与重算同源，保证"看板数=日志重算数"，specs.md S8/检查 5）。
    """
    import json
    from string import Template

    status_counts = {t: {"resolved": 0, "escalated": 0, "unresolved": 0} for t in SEED_TENANTS}
    if os.path.exists(AUDIT_PATH):
        with open(AUDIT_PATH, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                row = json.loads(line)
                if row.get("step") == "judged" and row.get("tenant_id") in status_counts:
                    st = row.get("detail", {}).get("status")
                    if st in status_counts[row["tenant_id"]]:
                        status_counts[row["tenant_id"]][st] += 1

    rows = []
    for tenant_id in SEED_TENANTS:
        db = _connect(tenant_id)
        try:
            n_sessions = db.execute("SELECT COUNT(*) FROM sessions").fetchone()[0]
            n_messages = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            n_events = db.execute("SELECT COUNT(*) FROM billable_events").fetchone()[0]
        finally:
            db.close()
        sc = status_counts[tenant_id]
        rows.append(
            f"<tr><td>{tenant_id}</td><td>{n_sessions}</td><td>{n_messages}</td>"
            f"<td>{sc['resolved']}</td><td>{sc['escalated']}</td><td>{sc['unresolved']}</td>"
            f"<td>{n_events}</td></tr>")

    tpl_path = os.path.join("apps", "service", "templates", "dashboard.html")
    with open(tpl_path, encoding="utf-8") as f:
        return Template(f.read()).safe_substitute(table_rows="\n    ".join(rows))
