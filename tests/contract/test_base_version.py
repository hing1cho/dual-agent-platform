"""底座版本冻结守护（specs/m4-batch tasks T10：base __version__ semver）。

v1.0.0=B M4 出口冻结版；v1.1.0=A M2 追加（CHANGE-PLAN-A2-BASE-v1，2026-11-19
用户批准：knowledge_chunks 加 metadata TEXT DEFAULT NULL 槽位+透传，只加字段）；
v1.2.0=A M4-1 追加（CHANGE-PLAN-A4-CPQ-v1 ③，2026-11-20 用户批准：RBAC 加行
quote:write/quote:approve（A M1 预留位兑现，B 三角色行零 diff）+meter 事件类型
白名单 BILLABLE_EVENT_TYPES=("resolution","quote_issued")（BILLABLE_EVENT_TYPE
单值常量保留，B 消费面零 diff）——加法演进，无改/删既有字段语义）；
v1.3.0=A M4-2 追加（CHANGE-PLAN-A4-2-v1 ①，2026-11-21 用户批准：RBAC 加行
workorder:manage 入 knowledge_engineer+admin 两行（A 设备工单域动作，域语义独立
不复用 knowledge:manage；approver/svc/agent/viewer 不持）——加法演进，只加动作
枚举，无新表无语义变更）；
v1.4.0=SEC1 追加（specs/sec1-safety-hardening tasks T03+CHANGE-PLAN-SEC1-v1 ②，
2026-11-21 用户批准：rbac 硬拒元组加值 quote:approve[service 主体结构性禁签发
=铁律 7 审批分离扩展到报价动作]——加值演进，user 路径矩阵零 diff，无新表）；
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
    assert base.__version__ == "1.4.0"  # SEC1 T03（CHANGE-PLAN-SEC1-v1 ②）
    assert re.fullmatch(r"\d+\.\d+\.\d+", base.__version__), \
        "semver 形状（major.minor.patch）"
