"""发布门禁与灰度控制：shadow / canary / full 三档。

- shadow：所有 side_effect 工具只生成计划（dry_run），不写库；
- canary：仅白名单租户+白名单工具自动写，其余 shadow；
- full：全部按现有规则执行。

配置来自 data/ops/release_config.json（可回滚到历史档位）；
环境变量 RELEASE_MODE 可临时覆盖（用于灰度验证，不改文件）。
生产默认 shadow——必须显式 promote 才放大流量。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "data" / "ops" / "release_config.json"

DEFAULT_CONFIG = {
    "mode": "shadow",
    "canary_tenants": ["retail_demo_1"],
    "canary_tools": ["create_handoff", "create_after_sales"],
    "note": "生产默认影子；显式 promote 到 canary/full 才放大流量。",
    "history": [],
}


def load_config() -> dict:
    if CONFIG.exists():
        try:
            cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        except ValueError:
            cfg = dict(DEFAULT_CONFIG)
    else:
        cfg = dict(DEFAULT_CONFIG)
    env_mode = os.environ.get("RELEASE_MODE")
    if env_mode in ("shadow", "canary", "full"):
        cfg["mode"] = env_mode
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG.parent.mkdir(parents=True, exist_ok=True)
    CONFIG.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def should_execute(tenant_id: str, tool: str, side_effect: bool,
                   cfg: dict | None = None) -> bool:
    """返回该工具调用是否允许真实写；只读工具恒允许。"""
    if not side_effect:
        return True
    c = cfg or load_config()
    mode = c.get("mode", "shadow")
    if mode == "full":
        return True
    if mode == "canary":
        return (tenant_id in c.get("canary_tenants", [])
                and tool in c.get("canary_tools", []))
    return False  # shadow


def promote(mode: str, reason: str = "") -> dict:
    """显式放大流量（写历史，可回滚）。"""
    if mode not in ("shadow", "canary", "full"):
        raise ValueError(f"未知发布档位: {mode}")
    cfg = load_config()
    cfg["history"].append({"from": cfg.get("mode"), "to": mode,
                           "reason": reason, "ts": _now()})
    cfg["mode"] = mode
    save_config(cfg)
    return cfg


def rollback() -> dict:
    """回滚到上一档位（从 history 弹出）。"""
    cfg = load_config()
    hist = cfg.get("history", [])
    if not hist:
        return cfg  # 无可回滚，保持当前档
    last = hist.pop()
    cfg["mode"] = last["from"]
    cfg.setdefault("history", []).append({"from": last["to"], "to": cfg["mode"],
                                          "reason": "rollback", "ts": _now()})
    save_config(cfg)
    return cfg


def _now() -> str:
    import datetime
    return datetime.datetime.now().isoformat(timespec="seconds")
