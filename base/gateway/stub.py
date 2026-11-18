"""规则替身，非模型判定。真模型接入仅替换本模块（F-02，B-S4/M1 窗口）。零网络出站。

REF1 T04（specs/refactor1-batch specs.md S4，tasks T04）：judge 由调用方注入
（judge_fn 形参，缺省 None=调用即 TypeError fail closed）——本模块零 apps import
（base/ 全目录零 apps.service import 判据；消 base→apps 环）。
"""


def stand_in_reply(text: str, pack: dict, db, judge_fn=None):
    """模型替身入口：转发到调用方注入的 judge（三态判定本体零改动）。

    返回 {status, answer, intent, hits}（judge 结果逐字透传）。
    """
    if judge_fn is None:
        raise TypeError("stand_in_reply() 缺 judge_fn（judge 由调用方注入，fail closed）")
    return judge_fn(text, pack, db)
