#!/usr/bin/env python3
"""CWRU 公开集派生评测生成器（specs/a-m3-qa-eval S8/design §5；决策点 1 零网络转录形态）。

合成 QA · 官方公开参数表转录 · seed=20261119 两次运行 diff=0 · demo 运行零出站。

诚实形态（铁律 1/铁律 8）：
- 语料=data/factory/external/cwru_spec.json（人工转录官方公开参数表：Bearing
  Information/Fault Specifications/Apparatus 三官方页，2026-11-20 可达核验转录；
  来源 URL+官方页标题+转录日期+「公开数据集派生，合成 QA」标注随件头；缺数字留空
  不猜——逐工况 hp/RPM 映射在数据文件名内非公开表页，不转录仅登记区间）；
- sha256(转录件) 固定本脚本常量 CWRU_SPEC_SHA256（防转录漂移静默改评测）；
  runner --external 校验失败=挂起不判；
- 语料入库=base 通用 JSON 直存链路（create_document doc_type=policy + chunk_content
  分块【metadata 不带工序语义，design §5】→ publish）；标题含「CWRU 公开数据集参数
  （公开数据集派生，合成 QA）」；KB-ID=种子导入序确定性（3 张演示卡→KB-0-004）；
- 派生 20 题=官方字段全枚举（频率系数 8+尺寸 10+型号 2），答案=转录件字段原文；
  0010 课自检：scratch 库逐题 AND 命中全属 CWRU 文档，失效不落盘；
- C-MAPSS=范围外登记（S8 第 4 条兜底，原因入 manifest）。

输出：--out 目录（默认 data/factory/external/）下 cwru_eval.json/manifest.json/
kb_map.json。原始信号数据文件不入库（.gitignore raw/，本脚本零网络调用）。
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from base.knowledge.chunk import chunk_content  # noqa: E402
from base.knowledge.store import create_document, publish  # noqa: E402

SPEC_PATH = os.path.join(REPO_ROOT, "data", "factory", "external", "cwru_spec.json")
SEED = 20261119
FIXED_TS = "2026-11-14T00:00:00"
TENANT = "factory_demo"
DOC_TITLE = "CWRU 公开数据集参数（公开数据集派生，合成 QA）"

_FREQ_LABELS = {"BPFI": "内圈", "BPFO": "外圈", "FTF": "保持架", "BSF": "滚动体"}
_DIM_LABELS = {"inner_diameter": "内径", "outer_diameter": "外径",
               "thickness": "厚度", "ball_diameter": "钢球直径",
               "pitch_diameter": "节圆直径"}
_END_LABELS = {"drive_end": "驱动端", "fan_end": "风扇端"}


# sha256(转录件) 冻结字面量（S8：防转录漂移静默改评测——**不得改为运行时现算**，
# 现算=同文件自比恒真=篡改探测穿透，2026-11-20 反向红亲测抓到假绿后冻结修复）。
# 转录件变更=口径变更走变更单+重派生+重冻结。main() 自守卫：现算值!=本常量即拒跑。
CWRU_SPEC_SHA256 = "22b76fedec757ae08eb883e9ec0112c09a1e1da8033963df6b3b1a6e8b4b3716"


def _spec_selfguard() -> None:
    digest = hashlib.sha256(open(SPEC_PATH, "rb").read()).hexdigest()
    if digest != CWRU_SPEC_SHA256:
        raise RuntimeError(
            f"转录件漂移：sha256 {digest} != 冻结常量 {CWRU_SPEC_SHA256}"
            f"（变更走变更单+重派生+重冻结，不静默派生）")


def load_spec() -> dict:
    _spec_selfguard()
    return json.loads(open(SPEC_PATH, encoding="utf-8").read())


def build_corpus_content(spec: dict) -> str:
    """转录件 → 语料正文：段落分块（policy 空行切分，冻结行为），每段=可 AND 命中
    的字段组；全部值=spec 字段原文，零编造。"""
    paras = [
        "来源 URL：" + spec["source_url"],
        "官方页标题：" + spec["official_title"],
        "转录日期：" + spec["transcribed_at"],
        "数据标注：公开数据集派生，合成 QA",
    ]
    ap = spec["apparatus"]
    paras.append(
        f"实验装置：{ap['motor_hp']} hp {ap['motor_brand']} 电机\n"
        f"故障制作方法：{ap['fault_method']}\n"
        f"故障直径范围：{ap['fault_diameter_range_inch'][0]} 英寸至"
        f" {ap['fault_diameter_range_inch'][1]} 英寸\n"
        f"故障尺寸列表：{' '.join(str(x) + ' mils' for x in ap['fault_sizes_mils'])}\n"
        f"故障部位：内圈 滚动体 外圈\n"
        f"负载范围：{ap['load_range_hp'][0]} 至 {ap['load_range_hp'][1]} hp\n"
        f"转速范围：{ap['speed_range_rpm'][1]} 至 {ap['speed_range_rpm'][0]} RPM\n"
        f"轴承品牌：SKF（7 14 21 mils） NTN（28 40 mils）"
    )
    for end_key, end_label in _END_LABELS.items():
        b = spec[end_key]
        dims = b["dimensions_inch"]
        paras.append(
            f"{end_label}轴承型号：{b['model']}\n"
            f"轴承类型：{b['bearing_type']}\n" +
            "\n".join(f"{_DIM_LABELS[k]}：{v} 英寸" for k, v in dims.items())
        )
        fc = b["frequency_coefficients"]
        paras.append(
            "\n".join(f"{end_label} {_FREQ_LABELS[k]} {k} 故障频率系数：{v}"
                      f"（{b['frequency_note']}）" for k, v in fc.items())
        )
    return "\n\n".join(paras)


def import_cwru_corpus(conn, tenant_id: str) -> str:
    """转录件经 base 通用 JSON 直存链路入库（draft→publish 可检索）→ doc_id。"""
    spec = load_spec()
    content = build_corpus_content(spec)
    chunks = chunk_content("policy", DOC_TITLE, content)
    doc = create_document(conn, tenant_id, "policy", DOC_TITLE, content,
                          chunks, now=FIXED_TS)
    publish(conn, doc["id"], now=FIXED_TS)
    return doc["id"]


def build_cases(spec: dict, cwru_doc_id: str) -> list:
    """官方字段全枚举 → 20 题（频率系数 8+尺寸 10+型号 2；答案=字段原文零编造）；
    问句零 pack 关键词（轴承/内圈/外圈/频率/系数/直径等均非 intent/escalation 词）。"""
    cases = []
    n = 0
    for end_key, end_label in _END_LABELS.items():
        b = spec[end_key]
        for code, part in _FREQ_LABELS.items():
            n += 1
            value = b["frequency_coefficients"][code]
            cases.append({
                "id": f"CWRU-EV-{n:02d}",
                "query_text": f"{end_label} {part} {code} 故障频率系数",
                "expected_status": "resolved", "expected_refused": False,
                "expected_citations": [cwru_doc_id], "question_type": "qa",
                "answer": f"{value}（{b['frequency_note']}）",
                "source_field": f"{end_key}.frequency_coefficients.{code}",
                "fabricated_tokens": []})
        for key, label in _DIM_LABELS.items():
            n += 1
            value = b["dimensions_inch"][key]
            cases.append({
                "id": f"CWRU-EV-{n:02d}",
                "query_text": f"{end_label}轴承 {label}",
                "expected_status": "resolved", "expected_refused": False,
                "expected_citations": [cwru_doc_id], "question_type": "qa",
                "answer": f"{value} 英寸",
                "source_field": f"{end_key}.dimensions_inch.{key}",
                "fabricated_tokens": []})
    for end_key, end_label in _END_LABELS.items():
        n += 1
        cases.append({
            "id": f"CWRU-EV-{n:02d}",
            "query_text": f"{end_label}轴承型号",
            "expected_status": "resolved", "expected_refused": False,
            "expected_citations": [cwru_doc_id], "question_type": "qa",
            "answer": spec[end_key]["model"],
            "source_field": f"{end_key}.model", "fabricated_tokens": []})
    return cases


def selfcheck(conn, cases: list, cwru_doc_id: str) -> None:
    """0010 课：scratch 库逐题 AND 命中全属 CWRU 文档（失效不落盘）。"""
    from apps.factory.search import search_factory
    for c in cases:
        hits = search_factory(conn, c["query_text"], TENANT, FIXED_TS,
                              allow_or_fallback=False)
        if not hits or any(h["doc_id"] != cwru_doc_id for h in hits):
            raise RuntimeError(
                f"自检失败（公开集 AND 命中漂移）: {c['id']} {c['query_text']} "
                f"hits={[(h['doc_id'],) for h in hits]}")


def main() -> None:
    ap = argparse.ArgumentParser(description="CWRU 公开集派生评测生成器")
    ap.add_argument("--out", default=os.path.join(REPO_ROOT, "data", "factory",
                                                  "external"))
    args = ap.parse_args()
    import sqlite3
    import data.synthetic.seed as seed_mod
    spec = load_spec()
    cases = None
    with tempfile.TemporaryDirectory() as td:
        seed_mod.TENANT_DIR = td
        conn = sqlite3.connect(seed_mod.seed_factory_tenant())
        try:
            doc_id = import_cwru_corpus(conn, TENANT)
            cases = build_cases(spec, doc_id)
            selfcheck(conn, cases, doc_id)
        finally:
            conn.close()
    manifest = {"name": "CWRU-EXT20", "seed": SEED, "total": len(cases),
                "answerable": len(cases), "refused": 0, "synthetic": True,
                "标注": "公开数据集派生，合成 QA（官方公开参数表人工转录；来源 URL+"
                        "官方页标题+转录日期在转录件头；缺数字留空不猜）",
                "derived_from": {"spec": "data/factory/external/cwru_spec.json",
                                 "source_url": spec["source_url"],
                                 "official_title": spec["official_title"],
                                 "transcribed_at": spec["transcribed_at"],
                                 "spec_sha256": CWRU_SPEC_SHA256},
                "kb_map": "data/factory/external/kb_map.json",
                "分母纪律": "公开集派生集（CWRU-EXT20）与 A-EVAL60、G-A60 分母各自"
                            "独立，不得互用",
                "cmapss": {
                    "status": "范围外登记",
                    "reason": "官方公开页（NASA PCoE Data Set Repository）可达但仅"
                              "概述性描述（Four different sets under different "
                              "combinations of operational conditions and fault "
                              "modes），逐子集工况数值表在原始数据包内——与原始数据"
                              "文件不入库（raw/ gitignore）边界冲突，按 S8 第 4 条"
                              "兜底登记；路线图承诺以 CWRU 单集『公开集（≥1 集接入）"
                              "回归可复现』兑现",
                    "checked_url": "https://www.nasa.gov/intelligent-systems-division/"
                                   "discovery-and-systems-health/pcoe/"
                                   "pcoe-data-set-repository/",
                    "checked_at": "2026-11-20"}}
    kb_map = {"tenant_id": TENANT, "base_seq": 3, "map": {"cwru_spec": doc_id}}
    os.makedirs(args.out, exist_ok=True)
    for name, payload in (("cwru_eval.json", {"cases": cases}),
                          ("manifest.json", manifest), ("kb_map.json", kb_map)):
        with open(os.path.join(args.out, name), "w", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False, indent=1) + "\n")
    print(f"CWRU-EXT20 已生成（{len(cases)} 题，语料 KB-ID={doc_id}，seed={SEED}，"
          f"自检 PASS）→ {args.out}")


if __name__ == "__main__":
    main()
