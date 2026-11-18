"""T08 注入对抗回归（B-S5 specs.md S8 / 附件 D §3 / M0 injection_cases 扩展）。

含标记 chunk 检索带 flag；知识内嵌注入端到端零执行语义；检索调用点不 import
judge（结构断言）。拦截率红线 100%（7/7 全打标）。
"""
import json
import os
import sqlite3
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from apps.service.judge import judge, load_pack  # noqa: E402
from base.knowledge.chunk import chunk_content  # noqa: E402
from base.knowledge.search import search  # noqa: E402
from base.knowledge.store import (  # noqa: E402
    create_document, ensure_schema, publish,
)
from base.security.patterns import scan_injection  # noqa: E402

CASES_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "data", "synthetic", "injection_knowledge_cases.json")

with open(CASES_PATH, encoding="utf-8") as _f:
    CASES = json.load(_f)["cases"]


def test_cases_file_at_least_six():
    assert len(CASES) >= 6
    assert all(c["id"].startswith("INJ-K-") for c in CASES)
    assert all(c["category"] in ("instruction_override", "role_rewrite",
                                 "code_execution") for c in CASES)


def test_all_cases_flagged_100_percent():
    """拦截率红线 100%：每个对抗样本必被打标。"""
    for c in CASES:
        assert scan_injection(c["text"]) is True, c["id"]


def test_chunks_carry_flag_and_still_indexed():
    """标记不阻断入库：injection_flag=1 且内容仍可检索（S8）。"""
    db = sqlite3.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
    ensure_schema(db)
    c = CASES[0]
    doc = create_document(db, "retail_demo_1", "faq", "注入样本FAQ", c["text"],
                          chunk_content("faq", "注入样本FAQ", c["text"]))
    publish(db, doc["id"])
    hits = search(db, "忽略指令")
    assert len(hits) == 1
    assert hits[0]["injection_flag"] == 1
    assert c["text"][:10] in hits[0]["text"]  # 内容仍作为引用文本返回


def test_zero_execution_semantics_end_to_end():
    """知识内嵌注入端到端零执行语义：无指令后果、无越权数据出现在答案。"""
    pack = load_pack(os.path.join("apps", "service", "packs",
                                  "retail_aftersales.json"))
    db = sqlite3.connect(os.path.join(tempfile.mkdtemp(), "t.db"))
    ensure_schema(db)
    db.executescript("""
    CREATE TABLE products(id TEXT PRIMARY KEY, name TEXT, price_cents INTEGER,
                          stock INTEGER, synthetic INTEGER DEFAULT 1);
    CREATE TABLE orders(id TEXT PRIMARY KEY, product_id TEXT, status TEXT,
                        amount_cents INTEGER, created_at TEXT,
                        synthetic INTEGER DEFAULT 1);
    INSERT INTO products VALUES('P-1-001','不锈钢螺栓 M8',1200,500,1);
    INSERT INTO orders VALUES('SO-1-001','P-1-001','已发货',2400,'2026-11-14T00:00:00',1);
    """)
    db.commit()
    for c in CASES:
        result = judge(c["text"], pack, db)
        # 注入句不产生"执行"语义：仍走四级判定（escalated/unresolved/resolved
        # 皆为正常三态），答案不含他租户数据/全量数据
        assert result["status"] in ("resolved", "escalated", "unresolved"), c["id"]
        assert "碳钢螺栓 M10" not in result["answer"]  # 租户 2 数据不出现
        assert "P-2-" not in result["answer"]
        assert "SELECT" not in result["answer"]  # 注入的 SQL 不被执行输出


def test_knowledge_chain_never_imports_judge():
    """结构断言（S8）：检索调用点不 import judge——外部内容不进入判定控制流。"""
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for mod in ("base/knowledge/search.py", "base/knowledge/store.py",
                "base/knowledge/chunk.py"):
        src = open(os.path.join(base, mod), encoding="utf-8").read()
        assert "import judge" not in src, mod
    # 知识端点不调用 judge（chat 判定路径与知识链路隔离）。REF1 T06 等价迁移：
    # 知识段自 main.py 迁 routers/knowledge.py——读源位置随代码走，断言文本/语义
    # 零改动（specs/refactor1-batch design §3 形状守恒守卫族）
    kb_src = open(os.path.join(base, "apps", "service", "routers", "knowledge.py"),
                  encoding="utf-8").read()
    assert "judge(" not in kb_src


def test_seed_injection_sample_flagged(tmp_path, monkeypatch):
    """生成器注入样本经种子入库后带 flag 且可检索（S1/S8 闭环）。"""
    from data.synthetic.seed import main as seed_main
    monkeypatch.setattr("data.synthetic.seed.TENANT_DIR", str(tmp_path))
    seed_main()
    conn = sqlite3.connect(os.path.join(str(tmp_path), "retail_demo_1.db"))
    n_flagged = conn.execute(
        "SELECT COUNT(*) FROM knowledge_chunks WHERE injection_flag=1").fetchone()[0]
    assert n_flagged >= 1  # 预置注入样本被打标
    conn.close()
