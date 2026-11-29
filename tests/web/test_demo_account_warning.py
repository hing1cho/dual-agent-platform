"""FE1-OPT O7：演示账号「生产前必须移除」警示在场 + 账号字面值零改动。"""
import os
import re

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
APP = {
    "service": os.path.join(REPO, "apps/service/static/console/app.js"),
    "factory": os.path.join(REPO, "apps/factory/static/console/app.js"),
}

# FE1 基期账号（字面值零改动，逐字登记于此防漂移）
BASELINE = {
    "service": ("admin_1", "agent_1", "viewer_1", "admin_2", "agent_2", "viewer_2",
                "svc_after_sales_1", "svc_after_sales_2"),
    "factory": ("admin_f1", "knowledge_engineer_1", "approver_1",
                "knowledge_engineer_2", "approver_2"),
}


def _read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def test_production_removal_warning():
    for side, path in APP.items():
        js = _read(path)
        assert "生产前必须移除" in js, f"{side}: 缺生产前移除警示"
        assert "禁止用于真实登录" in js, f"{side}: 缺禁止真实登录警示"


def test_account_literals_unchanged():
    for side, path in APP.items():
        js = _read(path)
        m = re.search(r"var DEMO_ACCOUNTS = \{(.*?)\n\};", js, re.S)
        assert m, f"{side}: DEMO_ACCOUNTS 块未找到"
        block = m.group(1)
        for acct in BASELINE[side]:
            assert re.search(r'\b' + re.escape(acct) + r'\s*:', block), \
                f"{side}: 基期账号 {acct} 缺失"
