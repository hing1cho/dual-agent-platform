"""费率卡对象（A M4-1 T01，specs/a-m4-1-cpq specs.md S1/design §2；FR-A05+PRD-A §4.1）。

参数逐字引自 PRD-A §4.1（不本地改值）：管理 0.12/利润 0.25/税 0.13/良率 0.98/
毛坯损耗 0.05/余量 3mm/外协管理 0.08/季节上浮 0.15/学习曲线 0.05/快估系数 2.5；
费率卡 v1.0 published+v1.1 draft（利润 0.26 其余同 v1.0，QuoteFlow 口径先例）。
**引擎零硬编码费率**（design §3）：公式系数全部来自本对象 params——参数改值=
费率卡对象操作（版本链追加），非代码变更。

版本链追加不改写（S1）：publish 只作用于 draft 行→published（published_at=注入
now）；published 行 immutable（重复 publish=RateCardAlreadyPublished，端点映射
422 E_VALIDATION）；不存在版本=KeyError（端点映射 404 存在性不泄漏）；
latest_published=已发布行中版本号最大者（Demo 版本号 v1.x 同形，字典序=数值序）。
发布后不自动改任何既有报价行——旧报价签名有效性由验签时的版本比较承载（S7）。

时钟注入（契约 §3）：published_at=注入 now；本模块零系统取时调用
（tests/factory grep 判据承载）。DDL=apps/factory 自持（design §2 逐字），
seed.py 与端点共用 ensure 幂等建表（replenish.py 先例）。
"""
import json

# design §2 DDL 逐字（factory_demo.db FACTORY_SCHEMA 同款入列，T01 预授权）
RATE_CARD_DDL = """
CREATE TABLE IF NOT EXISTS factory_rate_cards(
  version TEXT PRIMARY KEY, tenant_id TEXT, status TEXT, params TEXT,
  published_at TEXT, synthetic INTEGER);
"""

STATUS_DRAFT = "draft"
STATUS_PUBLISHED = "published"

# PRD-A §4.1 逐字 10 参数（JSON 字面量；引擎 Decimal(str(v)) 精确转换，design §3）
RATE_CARD_V10_PARAMS = {
    "overhead_rate": 0.12,            # 管理
    "profit_rate": 0.25,              # 利润
    "tax_rate": 0.13,                 # 税
    "yield_rate": 0.98,               # 良率
    "blank_loss_rate": 0.05,          # 毛坯损耗
    "margin_mm": 3,                   # 余量 3mm
    "outsource_overhead_rate": 0.08,  # 外协管理
    "season_uplift_rate": 0.15,       # 季节上浮
    "learning_curve_rate": 0.05,      # 学习曲线
    "quick_estimate_factor": 2.5,     # 快估系数
}
# v1.1 草稿：利润 0.26，其余参数与 v1.0 相同（S1 逐字）
RATE_CARD_V11_PARAMS = {**RATE_CARD_V10_PARAMS, "profit_rate": 0.26}

_COLUMNS = ("version", "tenant_id", "status", "params", "published_at",
            "synthetic")


class RateCardAlreadyPublished(ValueError):
    """费率卡重复发布（published 行 immutable）：端点映射 422 E_VALIDATION。"""


def ensure_ratecard_schema(db) -> None:
    """幂等建表（apps/factory 自持；seed/端点/生成器共用）。"""
    db.executescript(RATE_CARD_DDL)


def _to_row(row) -> dict:
    return {"version": row[0], "tenant_id": row[1], "status": row[2],
            "params": json.loads(row[3]), "published_at": row[4],
            "synthetic": row[5]}


def seed_rate_cards(db, tenant_id: str, published_at) -> None:
    """种子装载（S1）：恰两行——v1.0 published（published_at=注入钟）+v1.1 draft。

    幂等（INSERT OR IGNORE：重跑不触碰既有行——版本链追加不改写同源语义）；
    params 以 JSON 文本存储（尺寸/费率字面量透传，契约 §4 整数分纪律延伸）。
    """
    ensure_ratecard_schema(db)
    db.executemany(
        "INSERT OR IGNORE INTO factory_rate_cards(version, tenant_id, status,"
        " params, published_at, synthetic) VALUES(?,?,?,?,?,1)",
        [("v1.0", tenant_id, STATUS_PUBLISHED,
          json.dumps(RATE_CARD_V10_PARAMS), published_at),
         ("v1.1", tenant_id, STATUS_DRAFT,
          json.dumps(RATE_CARD_V11_PARAMS), None)])
    db.commit()


def get_rate_card(db, version: str):
    """取单行（dict 或 None）；不存在返回 None（调用方决定 404 存在性不泄漏）。"""
    row = db.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM factory_rate_cards WHERE version=?",
        (version,)).fetchone()
    return _to_row(row) if row else None


def list_rate_cards(db) -> list:
    """本租户全部版本行（version 升序确定性，S1 GET 语义的模块层）。"""
    rows = db.execute(
        f"SELECT {', '.join(_COLUMNS)} FROM factory_rate_cards"
        " ORDER BY version").fetchall()
    return [_to_row(r) for r in rows]


def publish_rate_card(db, version: str, now) -> dict:
    """发布（S1）：draft→published（published_at=注入 now isoformat 秒精度）。

    已 published→RateCardAlreadyPublished（422）；不存在→KeyError（404）；
    只改本行 status/published_at 两列（版本链追加不改写——params/其余行零触碰，
    发布后不自动改任何既有报价行，S7 验签版本比较承载失效语义）。
    """
    row = get_rate_card(db, version)
    if row is None:
        raise KeyError(f"费率卡版本不存在: {version!r}")
    if row["status"] == STATUS_PUBLISHED:
        raise RateCardAlreadyPublished(
            f"费率卡 {version!r} 已发布（版本链追加不改写）")
    published_at = (now.isoformat(timespec="seconds")
                    if hasattr(now, "isoformat") else str(now))
    db.execute(
        "UPDATE factory_rate_cards SET status=?, published_at=? WHERE version=?",
        (STATUS_PUBLISHED, published_at, version))
    db.commit()
    return {"version": version, "status": STATUS_PUBLISHED,
            "published_at": published_at}


def _version_key(version: str):
    """自然排序键（SEC1 T09/S10）：版本内数字段元组（v1.10=(1,10)>v1.9=(1,9)——
    字典序缺陷修复[审计小项]；非数字段兜底 0）。"""
    import re as _re
    nums = _re.findall(r"\d+", str(version))
    return tuple(int(x) for x in nums) if nums else (0,)


def latest_published(db):
    """已发布行中版本号最大者（S1；SEC1 自然排序）；无已发布行=None（不猜）。"""
    rows = db.execute(
        "SELECT version FROM factory_rate_cards WHERE status=?",
        (STATUS_PUBLISHED,)).fetchall()
    if not rows:
        return None
    return max((r[0] for r in rows), key=_version_key)
