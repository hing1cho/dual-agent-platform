"""F-13 场景包加载器（B-S7 specs.md S2/S3 / design §2/§3）。

load_pack(path, expect_platform="service")：schema 校验 → platform 校验（E6 错装拒载）
→ 返回 pack dict；违规抛 LoadError（不降级不跳过）。
apps 层取包一律经本加载器（judge.load_pack 迁移为薄委托，签名不变）。
resolve_pack_path(pack_id)：按 registry.json（id→路径注册表）解析，未注册即拒。
"""
import json
import os

from base.packs.schema import validate_pack

# pack 注册表（design §3）：id→相对仓库根的 pack 文件路径；可提交、可随新包登记
REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "registry.json")


class LoadError(ValueError):
    """场景包违规拒载：load_path=文件路径；field_path=首个违例字段路径或原因。

    继承 ValueError：保持既有消费者契约（tests/contract/test_consumer_a.py）对
    load_pack 拒载异常类型与「platform 校验失败」消息短语的兼容（E6 机制不变）。
    """

    def __init__(self, load_path: str, field_path: str):
        super().__init__(f"{load_path}: {field_path}")
        self.load_path = load_path
        self.field_path = field_path


def resolve_pack_path(pack_id: str, registry_path: str = None) -> str:
    """按注册表把 pack_id 解析为 pack 文件路径（相对仓库根）；未注册 → LoadError。"""
    rp = registry_path or REGISTRY_PATH
    with open(rp, encoding="utf-8") as f:
        registry = json.load(f)
    if pack_id not in registry:
        raise LoadError(rp, f"pack_id: 未注册 {pack_id!r}")
    return registry[pack_id]


def load_pack(path: str, expect_platform: str = "service") -> dict:
    """按 schema v1 校验并加载场景包；expect_platform 不匹配即拒载（E6）。"""
    try:
        with open(path, encoding="utf-8") as f:
            pack = json.load(f)
    except json.JSONDecodeError as e:
        raise LoadError(path, f"json 解析失败（行 {e.lineno} 列 {e.colno}）") from e
    if not isinstance(pack, dict):
        raise LoadError(path, "pack: 须为 JSON 对象")
    ok, first_error = validate_pack(pack)
    if not ok:
        raise LoadError(path, first_error)
    if pack["platform"] != expect_platform:
        raise LoadError(
            path,
            f"platform 校验失败: 错装拒载（E6）——包 platform={pack['platform']!r}，"
            f"加载路径要求 {expect_platform!r}")
    return pack
