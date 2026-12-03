#!/usr/bin/env python3
"""发布回滚：把灰度档位回退到上一档（shadow ← canary ← full）。

用法：
  python3 scripts/release_rollback.py            # 回滚一档
  python3 scripts/release_rollback.py --to shadow  # 直接指定目标档（记入历史）
  python3 scripts/release_rollback.py --status     # 只看当前档位不改动
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.ops.release import (  # noqa: E402
    CONFIG, load_config, rollback, save_config,
)


def main() -> int:
    ap = argparse.ArgumentParser(description="发布档位回滚")
    ap.add_argument("--to", choices=["shadow", "canary", "full"])
    ap.add_argument("--reason", default="")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    print(f"当前档位: {cfg.get('mode')}  配置: {CONFIG.relative_to(ROOT)}")
    if args.status:
        for h in cfg.get("history", [])[-5:]:
            print("  history:", h)
        return 0

    if args.to:
        cfg.setdefault("history", []).append(
            {"from": cfg.get("mode"), "to": args.to,
             "reason": args.reason or "manual rollback", "ts": _now()})
        cfg["mode"] = args.to
        save_config(cfg)
    else:
        cfg = rollback()
    print(f"回滚后档位: {cfg.get('mode')}")
    return 0


def _now() -> str:
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")


if __name__ == "__main__":
    raise SystemExit(main())
