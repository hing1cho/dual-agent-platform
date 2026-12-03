#!/usr/bin/env python3
"""上线门禁：回放全链路 → 计算 SLO → 输出 go/no-go 报告。

不刷分：SLO 全部从真实审计日志计算；回放用真实 SQLite 写（隔离沙库）。
生产默认 shadow，本脚本临时设 full 跑回放，结束后恢复原档位。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from base.ops.slo import compute_slo, render_report  # noqa: E402
from base.ops.release import load_config  # noqa: E402

AUDIT = ROOT / "logs" / "tool_replay_audit.jsonl"
DB = ROOT / "data" / "tenants" / "tool_replay.db"
REPORT = ROOT / "docs" / "data" / "上线SLO门禁报告-v0.1.md"
REPLAY = ROOT / "scripts" / "replay_common_qa_tools.py"


def main() -> int:
    # 回放脚本自身在 full 口径下产生真实写（隔离副本）
    env = os.environ.copy()
    env["RELEASE_MODE"] = "full"
    r = subprocess.run([sys.executable, str(REPLAY)], cwd=ROOT, env=env,
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        print("回放失败:\n", r.stdout[-2000:], r.stderr[-2000:])
        return 1

    result = compute_slo(str(AUDIT), handoff_db=str(DB))
    md = render_report(result)
    md += "\n\n## 发布档位\n\n"
    cfg = load_config()
    md += f"- 当前档位：{cfg.get('mode')}（生产默认 shadow，需显式 promote）\n"
    md += f"- 回滚：`python3 scripts/release_rollback.py`\n"
    REPORT.write_text(md, encoding="utf-8")
    print(f"SLO={result['decision']} hard_failed={result['hard_failed']} "
          f"soft_failed={result['soft_failed']} -> {REPORT.relative_to(ROOT)}")
    return 0 if result["go"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
