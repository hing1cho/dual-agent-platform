"""底座版本冻结守护（specs/m4-batch tasks T10：base __version__=1.0.0 semver）。

v1.0.0=B M4 出口冻结版；升级=变更单+消费者契约测试（契约 §7）——本测试即
"冻结版本被静默改动会红"的机器判据。
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
import base  # noqa: E402


def test_base_version_frozen_semver():
    assert base.__version__ == "1.0.0"
    assert re.fullmatch(r"\d+\.\d+\.\d+", base.__version__), \
        "semver 形状（major.minor.patch）"
