"""三态判定（规则替身）：四级顺序 escalation → block → intent → fallback（docs/solutions/0003）。

T04 先落 load_pack；judge 实现于 T05（TDD）。
"""
import json


def load_pack(path: str) -> dict:
    """加载场景包并校验 platform（E6 预演：包不跨产品混装）。"""
    with open(path, encoding="utf-8") as f:
        pack = json.load(f)
    if pack.get("platform") != "service":
        raise ValueError(f"场景包 platform 校验失败: {pack.get('platform')!r} != 'service'")
    return pack
