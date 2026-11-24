"""契约/常量一致性断言（b14-audit-fix T3 / AUDIT Important-3）。

权威源 docs/plan/横切技术契约-v0.1.md §6 须登记 context_turns 条件字段，且明确
「仅 trace judged 主 span detail；审计 judged 行不带」语义——与 base_schema.
JUDGED_CONDITIONAL_FIELDS 注释归属一致（三处不同文=Important-3 缺陷）。
"""
import os

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONTRACT = os.path.join(REPO, "docs", "plan", "横切技术契约-v0.1.md")


def test_contract_section6_registers_context_turns():
    """契约 §6 必须登记 context_turns（Important-3 先红判据）。"""
    text = open(CONTRACT, encoding="utf-8").read()
    assert "context_turns" in text, "契约 §6 未登记 context_turns（归属不同文）"


def test_contract_distinguishes_trace_vs_audit_judged():
    """契约须区分 trace judged 主 span 携带 / 审计 judged 行不带（语义一致性）。"""
    text = open(CONTRACT, encoding="utf-8").read()
    # 两种可接受表述：显式"审计 judged 行不带"或"审计 judged 行零改动/不携带"
    has_trace = "trace" in text and "judged" in text
    has_audit_absent = ("审计 judged 行不带" in text
                        or "审计 judged 行不携带" in text
                        or "审计 judged 行零改动" in text)
    assert has_trace and has_audit_absent, (
        "契约须写明 context_turns 仅 trace judged 主 span、审计 judged 行不带")
