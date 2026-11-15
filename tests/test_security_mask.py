"""T05 PII 脱敏测试（B-S5 specs.md S7 / design §4）。

四模式正/负样本各 ≥2（手机号/身份证/银行卡/邮箱）+ 混合文本多命中计数 +
知识 chunk 探测路径。MASK_PATTERNS 模式表=模块级常量（design §4 登记）。
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from base.security.mask import MASK_PATTERNS, detect_pii, mask_pii  # noqa: E402

# —— 手机号 ——
PHONE_POS = ["13912345678", "19800001111"]
PHONE_NEG = ["12345678901", "1391234567"]  # 1[3-9] 外号段 / 9 位不足


# —— 身份证（18 位含校验位简化版） ——
ID_POS = ["11010519491231002X", "440524188001010014"]
ID_NEG = ["110105194912310021", "110105194912"]  # 校验位错 / 位数不足（<13 位不落银行卡区间）


# —— 银行卡（13–19 位数字） ——
CARD_POS = ["6222600260001072444", "4111111111111111"]  # 均 Luhn 可过（银行暗校验）
CARD_NEG = ["6222600260001", "abcd1234"]  # 13 位但 Luhn 不过 / 非纯数字


# —— 邮箱 ——
MAIL_POS = ["user@example.com", "wang.demo@mail.example.org"]
MAIL_NEG = ["user@例.com", "not-an-email"]


def test_mask_patterns_four_registered():
    kinds = {p["kind"] for p in MASK_PATTERNS}
    assert kinds == {"phone", "id_card", "bank_card", "email"}


def test_mask_phone():
    for s in PHONE_POS:
        masked, n = mask_pii(f"电话 {s} 请回电")
        assert s not in masked and "***" in masked and n == 1
    for s in PHONE_NEG:
        masked, n = mask_pii(f"电话 {s} 请回电")
        assert s in masked and n == 0


def test_mask_id_card():
    for s in ID_POS:
        masked, n = mask_pii(f"身份证 {s}")
        assert s not in masked and n >= 1
    for s in ID_NEG:
        masked, n = mask_pii(f"身份证 {s}")
        assert n == 0


def test_mask_bank_card():
    for s in CARD_POS:
        masked, n = mask_pii(f"卡号 {s}")
        assert s not in masked and n >= 1
    for s in CARD_NEG:
        masked, n = mask_pii(f"卡号 {s}")
        assert n == 0


def test_mask_email():
    for s in MAIL_POS:
        masked, n = mask_pii(f"邮箱 {s}")
        assert s not in masked and n == 1
    for s in MAIL_NEG:
        masked, n = mask_pii(f"邮箱 {s}")
        assert n == 0


def test_mask_mixed_text_counts_all_hits():
    text = ("收货人电话 13912345678，身份证 11010519491231002X，"
            "邮箱 a.b@example.com，卡号 4111111111111111。")
    masked, n = mask_pii(text)
    assert n == 4
    for s in ("13912345678", "11010519491231002X", "a.b@example.com",
              "4111111111111111"):
        assert s not in masked
    assert "电话 ***" in masked


def test_mask_idempotent():
    masked, _ = mask_pii("电话 13912345678")
    masked2, n2 = mask_pii(masked)
    assert masked2 == masked and n2 == 0


def test_detect_pii_flag_path():
    """知识 chunk 探测路径（S7：入库打标）。"""
    assert detect_pii("A: 请拨 13912345678 联系。") is True
    assert detect_pii("A: 保修 12 个月。") is False
    assert detect_pii("") is False
