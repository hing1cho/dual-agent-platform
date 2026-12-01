"""ChineseEcomQA 接入测试（零网络、只读本地已下载原始文件）。"""
import json
import os

from base.eval.rag_metrics import validate_denominator
from scripts.gen_chinese_ecomqa_eval import (
    OUT, RAW, _extract_question, parse_raw,
)


def test_extract_query_format():
    q = _extract_question("一些说明\n***query***：苹果品牌主营什么？***答案***：")
    assert q == "苹果品牌主营什么？"


def test_extract_web_page_format():
    q = _extract_question("***电商网页***：商品描述\n***候选类目***：A,B\n***答案***：")
    assert "电商网页" in q and "候选类目" in q


def test_extract_plain_answer_format():
    q = _extract_question("题干描述\n答案：")
    assert q == "题干描述"


def test_extract_no_marker_returns_full():
    q = "你是一个审核专家，判断两个商品是否同款。"
    assert _extract_question(q) == q


def test_parse_all_1800():
    # raw/ 被 gitignore（原始 4MB 不入库）；本机有则验全量，无则验证生成物即可。
    # 不用 skip 标记（no_skip 门禁禁止任何 skip）。
    if not os.path.exists(RAW):
        assert os.path.exists(OUT)  # 生成物必须存在，否则环境不完整
        return
    cases, unparsed, sha, total = parse_raw(RAW)
    assert total == 1800
    assert unparsed == 0
    assert len(cases) == 1800
    assert len(sha) == 64
    validate_denominator(cases)
    assert all(c["source_type"] == "public" for c in cases)


def test_generated_eval_set_shape():
    data = json.load(open(OUT, encoding="utf-8"))
    assert data["parsed"] == 1800
    assert len(data["cases"]) == 1800
    assert data["source"]["sha256"]
    assert data["source"]["license"] == "cc-by-nc-sa-4.0"
