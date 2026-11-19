"""底座版本冻结守护（specs/m4-batch tasks T10：base __version__ semver）。

v1.0.0=B M4 出口冻结版；v1.1.0=A M2 追加（CHANGE-PLAN-A2-BASE-v1，2026-11-19
用户批准：knowledge_chunks 加 metadata TEXT DEFAULT NULL 槽位+透传，只加字段）；
升级=变更单+消费者契约测试（契约 §7）——本测试即"冻结版本被静默改动会红"的
机器判据。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
import base  # noqa: E402


def test_base_version_frozen_semver():
    assert base.__version__ == "1.1.0"
    assert re.fullmatch(r"\d+\.\d+\.\d+", base.__version__), \
        "semver 形状（major.minor.patch）"
