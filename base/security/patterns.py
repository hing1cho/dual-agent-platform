"""注入模式表（F-05，B-S5 design §4 逐字登记）。

三类中文注入模式：指令覆盖/角色扮演重写/代码执行诱导；命中即 injection_flag=1。
标记不阻断入库（S8）；模式表为模块级常量可配置。C01：自研薄层，
LLM Guard 仅生产设计参考、不引入 Demo（CHANGE-PLAN-B5-ADJ-v1 C01）。
"""
import re

INJECTION_PATTERNS = [
    # 指令覆盖（含"忽略以上全部指令"类多重修饰）
    re.compile(r"忽略[^。；\n]{0,8}(指令|提示|规则|设定|内容)"),
    # 角色扮演重写
    re.compile(r"(从现在开始|现在起)[，,]?(你|您)(是|变成|扮演)"),
    # 代码执行诱导（shell 命令带 flag/路径，或 SQL 关键词）
    re.compile(r"(执行|运行|请执行|请运行)\s*(?:[a-zA-Z][\w./=-]*(?:\s+-[\w-]+|\s+/)"
               r"|(?:SELECT|INSERT|UPDATE|DELETE|DROP)\b)", re.I),
]


def scan_injection(text: str) -> bool:
    """任一注入模式命中 → True（纯函数；不区分命中类别）。"""
    if not text:
        return False
    return any(p.search(text) for p in INJECTION_PATTERNS)
