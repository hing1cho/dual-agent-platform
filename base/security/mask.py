"""PII 脱敏薄层（F-05，B-S5 design §4 模式表逐字登记）。

MASK_PATTERNS（模块级常量，可配置；C01 自研薄层，Presidio 仅生产设计参考）：
- 手机号：1[3-9]\\d{9}
- 身份证：18 位含校验位（GB11643 加权校验，简化版）
- 银行卡：13–19 位数字 + Luhn 暗校验（design §4"可选"项启用：与 18 位身份证号段
  重叠，无暗校验会把校验位错的身份号误判为卡号）
- 邮箱：常见 RFC 简化模式
替换为 ***。mask_pii(text)->(masked_text, n_hits) 纯函数；
detect_pii(text)->bool 供入库打标（S7：内容原文入库、引用渲染时脱敏）。
应用顺序 phone→id_card→bank_card→email（长号段后判，避免互相吞匹配）。
"""
import re

_ID_CHECK = "10X98765432"
_ID_WEIGHTS = (7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2)


def _id_checksum_ok(id17: str, last: str) -> bool:
    s = sum(int(c) * w for c, w in zip(id17, _ID_WEIGHTS))
    return _ID_CHECK[s % 11] == last.upper()


def _luhn_ok(digits: str) -> bool:
    total = 0
    for i, c in enumerate(reversed(digits)):
        d = int(c)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0


MASK_PATTERNS = [
    {"kind": "phone",
     "re": re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")},
    {"kind": "id_card",
     "re": re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"),
     "verify": lambda m: _id_checksum_ok(m.group()[:17], m.group()[17])},
    {"kind": "bank_card",
     "re": re.compile(r"(?<!\d)\d{13,19}(?!\d)"),
     "verify": lambda m: _luhn_ok(m.group())},
    {"kind": "email",
     "re": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")},
]


def mask_pii(text: str) -> tuple:
    """按模式表脱敏：命中片段替换为 ***，返回 (masked_text, 命中数)。纯函数。"""
    masked = text or ""
    n_hits = 0
    for p in MASK_PATTERNS:
        def _sub(m, _p=p):
            nonlocal n_hits
            verify = _p.get("verify")
            if verify and not verify(m):
                return m.group()  # 校验位不符不视为 PII（负样本语义）
            n_hits += 1
            return "***"
        masked = p["re"].sub(_sub, masked)
    return masked, n_hits


def detect_pii(text: str) -> bool:
    """任一 PII 模式命中 → True（入库打标 pii_flag 用；纯函数）。"""
    if not text:
        return False
    for p in MASK_PATTERNS:
        for m in p["re"].finditer(text):
            verify = p.get("verify")
            if verify is None or verify(m):
                return True
    return False
