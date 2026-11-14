#!/usr/bin/env python3
"""用例 6：场景包不跨产品混装（E6）。仅标准库。

遍历 apps/service/packs/*.json，逐个 json.load 后断言 platform=="service"
（与 apps/service/judge.py load_pack 同规则）。缺 platform 字段或非 service → FAIL。
"""
import glob
import json
import sys

EXPECTED_PLATFORM = "service"  # 与 judge.load_pack 同规则；切片 2 后新增产品平台需走变更单同步
fail = False
packs = sorted(glob.glob("apps/service/packs/*.json"))
if not packs:
    print("FAIL pack_platform 未找到任何场景包（apps/service/packs/*.json）")
    sys.exit(1)
for path in packs:
    try:
        pack = json.load(open(path, encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        print(f"FAIL pack_platform {path} 无法解析: {e}")
        fail = True
        continue
    platform = pack.get("platform")
    if platform == EXPECTED_PLATFORM:
        print(f"PASS pack_platform {path} platform={platform!r}")
    else:
        print(f"FAIL pack_platform {path} platform={platform!r} != {EXPECTED_PLATFORM!r}（缺字段或混装）")
        fail = True
sys.exit(1 if fail else 0)
