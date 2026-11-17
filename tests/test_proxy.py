"""T04 满意度代理指标测试（TDD：先写先红；specs/m4f1-batch specs.md S4/design §3，
tasks T04；授权链=CHANGE-PLAN-REVIEW-2026-11-18-v1 D7=A（M4 D4=A CSAT 口径分立的
外部规则补充：标注为代理、不叫 CSAT）。

口径（S4）：
- 会话内用户消息≥2 且任两消息关键词重叠（jieba 分词名词交集）→ 疑似未解决
  会话（重开+二次追问启发式）；
- 结果必须带代理标注（metric=满意度代理（重开+二次追问），not_csat=True）；
- 阈值表新增行"满意度代理（重开+二次追问）"（⏸ provisional，口径=启发式，
  标注代理、不叫 CSAT）；
- 口径文档化：定义/分母/局限（学习曲线报告注记+阈值表行）。
"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
THRESHOLD = os.path.join(REPO, "docs", "plan", "阈值基线表-v0.1.md")


def compute(*messages):
    from base.eval.proxy import compute_proxy
    return compute_proxy(list(messages))


def test_single_message_not_proxy():
    """单消息会话：不构成二次追问 → False。"""
    r = compute("我要退款")
    assert r["proxy_flag"] is False


def test_two_messages_without_overlap():
    """两消息无名词交集 → False（启发式不误报）。"""
    r = compute("今天天气怎么样", "给我推荐一部电影")
    assert r["proxy_flag"] is False


def test_two_messages_with_overlap():
    """两消息共享名词（二次追问形态）→ True+共享词留痕。"""
    r = compute("我的快递到哪了", "快递怎么还没到")
    assert r["proxy_flag"] is True
    assert r["shared_keywords"], "共享关键词须留痕"


def test_proxy_annotation_not_csat():
    """代理标注：metric 名称带"代理"，not_csat=True（不冒充 CSAT——D7/M4 D4=A）。"""
    r = compute("退款到账了吗", "退款还没到账")
    assert "代理" in r["metric"]
    assert "CSAT" not in r["metric"]
    assert r["not_csat"] is True


def test_deterministic_pure_function():
    """纯函数确定性：同输入两次一致。"""
    msgs = ["发货了吗", "什么时候发货", "到底发货了没有"]
    assert compute(*msgs) == compute(*msgs)


def test_threshold_table_row_registered():
    """阈值表新增行：满意度代理（重开+二次追问）/启发式/⏸/代理标注/非 CSAT 分立。"""
    text = open(THRESHOLD, encoding="utf-8").read()
    assert "满意度代理（重开+二次追问）" in text
    lines = text.splitlines()
    row = next(ln for ln in lines
               if "满意度代理（重开+二次追问）" in ln)
    assert row.startswith("| 17 |"), "须新增行（不改既有行）"
    # Important-2 修复守护：#17/#16 须位于带表头分隔行的主表格块内（不得游离于维护纪律之后）
    def _in_table_block(lines, idx):
        i = idx - 1
        while i >= 0 and lines[i].strip():
            if lines[i].lstrip().startswith("|--"):
                return True
            i -= 1
        return False
    idx = lines.index(row)
    assert _in_table_block(lines, idx), "#17 须在 GFM 表格块内（不得游离于维护纪律之后）"
    idx16 = next(i for i, ln in enumerate(lines) if ln.startswith("| 16 |"))
    assert _in_table_block(lines, idx16), "#16 须在 GFM 表格块内"
    assert text.index("| 16 |") < text.index("## 维护纪律"), "#16/#17 须在维护纪律节之前"
    assert "启发式" in row and "代理" in row
    assert "CSAT" in row and ("不叫" in row or "分立" in row or "非 CSAT" in row)
    assert "⏸" in row or "provisional" in row


def test_curve_report_documents_proxy_scope():
    """口径文档化：学习曲线报告含代理口径注记（定义/局限/列未接入原因）。"""
    import subprocess
    import sys
    r = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "learning_curve.py"),
         "--now", "2026-11-18T09:00:00"],
        cwd=REPO, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-300:]
    md = open(os.path.join(REPO, "reports", "learning_curve.md"),
              encoding="utf-8").read()
    assert "满意度代理" in md and "启发式" in md
