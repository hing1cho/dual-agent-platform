"""规则替身，非模型判定。真模型接入仅替换本模块（F-02，B-S4/M1 窗口）。零网络出站。

注意：judge 必须在函数体内懒加载 import——T03 先于 judge.py 存在，
模块顶层导入 apps.service.judge 会在本任务时点 ImportError。
"""


def stand_in_reply(text: str, pack: dict, db):
    """模型替身入口：内部转发到三态判定 judge（T05 接通）。

    返回 {status, answer}（T05 接通后经 judge 补齐 intent）。
    """
    from apps.service.judge import judge  # 懒加载，顶层禁止 import

    return judge(text, pack, db)
