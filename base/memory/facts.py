"""跨会话长期记忆（facts）：确定性抽取 + 用户级隔离存取 + 生成段注入。

不做的事（纪律）：
- 不进判定层（judge 护栏 3 只看当前 text，记忆不得改变分类）；
- 不抽金额（F-05 红线：金额永不经过模型/记忆）；
- 不引入新依赖（纯 sqlite3 + re，白名单内）；
- 默认不启用（chat 侧 opt-in），既有测试零影响。

事实种类（init v1，规则可枚举）：
- order_id：订单号 SO-… / SO-…-…（客服侧订单查询高频）
- product_id：商品号 P-…（商品核验高频）
- part_no：零件号 TK-nnnn-nnnn（工厂侧询盘高频）
- preference：显式偏好句（"我要/偏好/习惯/一直用 …"）——只收短句，不收数字
"""
import json
import re
import sqlite3

FACTS_DDL = """
CREATE TABLE IF NOT EXISTS user_facts(
  tenant_id TEXT, principal_id TEXT, fact_key TEXT, fact_value TEXT,
  source_session TEXT, created_at TEXT, updated_at TEXT, synthetic INTEGER,
  PRIMARY KEY(tenant_id, principal_id, fact_key, fact_value));
"""

_ORDER_RE = re.compile(r"\bSO-[A-Za-z0-9-]{2,}\b")
_PRODUCT_RE = re.compile(r"\bP-[A-Za-z0-9-]{2,}\b")
_PART_RE = re.compile(r"\bTK-\d{4}-\d{4}\b")
# 偏好触发词只收「稳定倾向」语义；"我要/我希望"是一次性诉求（退款/查单），
# 不是长期偏好——刻意排除，避免把意图动词写进记忆污染后续生成。
_PREF_RE = re.compile(r"(?:偏好|习惯|一直用|常用)\s*([^\s，。！？]{1,16})")
_INTENT_VERBS = ("退款", "退货", "查询", "查", "下单", "购买", "投诉", "转人工")
_AMOUNT_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:元|块|RMB|CNY|¥)")

MAX_FACTS_PER_TURN = 6
MAX_INJECT = 8


def ensure_facts_schema(db) -> None:
    """幂等建表/迁移：旧租户级表重建为用户级主键（调用方负责提交）。

    旧行 principal_id=NULL 保留但不注入任何用户窗口——不可证明归属的记忆
    不参与生成，避免把历史租户级数据泄漏给同租户任一用户。
    """
    cols = {row[1] for row in db.execute("PRAGMA table_info(user_facts)")}
    if not cols:
        db.execute(FACTS_DDL)
        return
    if "principal_id" in cols:
        return
    try:
        db.execute("ALTER TABLE user_facts RENAME TO user_facts_legacy")
        db.execute(FACTS_DDL)
        db.execute(
            "INSERT INTO user_facts"
            "(tenant_id, principal_id, fact_key, fact_value, source_session,"
            " created_at, updated_at, synthetic)"
            " SELECT tenant_id, NULL, fact_key, fact_value, source_session,"
            " created_at, updated_at, synthetic FROM user_facts_legacy")
        db.execute("DROP TABLE user_facts_legacy")
    except sqlite3.OperationalError:
        # 并发首请求竞态：另一请求已重建为用户级表则视为成功，否则真失败上抛
        cols = {row[1] for row in db.execute("PRAGMA table_info(user_facts)")}
        if "principal_id" not in cols:
            raise


def extract_facts(text: str) -> list:
    """从单轮用户输入抽取事实（规则、零模型、零金额）。
    返回 [(fact_key, fact_value), ...]，同轮去重保序。"""
    if not isinstance(text, str) or not text.strip():
        return []
    found = []
    for key, rx in (("order_id", _ORDER_RE), ("product_id", _PRODUCT_RE),
                    ("part_no", _PART_RE)):
        for m in rx.finditer(text):
            v = m.group(0)
            if not _AMOUNT_RE.search(v):
                found.append((key, v))
    for m in _PREF_RE.finditer(text):
        v = m.group(1)
        if (len(v) >= 2 and not _AMOUNT_RE.search(v)
                and not any(c.isdigit() for c in v)
                and not any(v.startswith(iv) for iv in _INTENT_VERBS)):
            found.append(("preference", v))
    seen, out = set(), []
    for item in found:
        if item not in seen:
            seen.add(item)
            out.append(item)
    return out[:MAX_FACTS_PER_TURN]


def upsert_facts(db, tenant_id: str, principal_id: str, session_id: str,
                 facts: list, now) -> int:
    """写入/幂等更新事实（用户级隔离）；返回实际写入条数。

    无 principal_id 一律不写——不可证明归属的记忆宁可丢弃，也不落成
    "谁都能读到"的租户级事实。
    """
    if not facts or not principal_id:
        return 0
    ts = now.isoformat(timespec="seconds") if hasattr(now, "isoformat") else str(now)
    n = 0
    for key, value in facts:
        cur = db.execute(
            "SELECT 1 FROM user_facts"
            " WHERE tenant_id=? AND principal_id=? AND fact_key=? AND fact_value=?",
            (tenant_id, principal_id, key, value)).fetchone()
        if cur:
            db.execute(
                "UPDATE user_facts SET updated_at=?, source_session=?, synthetic=1"
                " WHERE tenant_id=? AND principal_id=? AND fact_key=? AND fact_value=?",
                (ts, session_id, tenant_id, principal_id, key, value))
        else:
            db.execute(
                "INSERT INTO user_facts"
                "(tenant_id, principal_id, fact_key, fact_value, source_session,"
                " created_at, updated_at, synthetic)"
                " VALUES(?,?,?,?,?,?,?,1)",
                (tenant_id, principal_id, key, value, session_id, ts, ts))
            n += 1
    db.commit()
    return n


def load_facts(db, tenant_id: str, principal_id: str,
               limit: int = MAX_INJECT) -> list:
    """读取该用户最近事实（隔离键=tenant_id+principal_id）。"""
    if not principal_id:
        return []
    rows = db.execute(
        "SELECT fact_key, fact_value FROM user_facts"
        " WHERE tenant_id=? AND principal_id=?"
        " ORDER BY updated_at DESC, fact_key LIMIT ?",
        (tenant_id, principal_id, limit)).fetchall()
    return [(r[0], r[1]) for r in rows]


def format_facts_for_window(facts: list) -> list:
    """把长期事实伪装成 history 轮（合成演示数据标注）——只供生成段拼 prompt，
    不写入 messages 表、不进入判定 text。返回 assemble_window 兼容的 dict 列表。"""
    if not facts:
        return []
    text = "长期记忆（合成演示数据，仅作生成参考）：" + "; ".join(
        f"{k}={v}" for k, v in facts)
    return [{"id": -1, "session_id": "__memory__", "role": "system",
             "text": text, "created_at": "", "turn_seq": 0}]
