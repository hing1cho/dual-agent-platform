"""共享底座包（F-01..F-13 机制层）。

semver 打版（契约 §7：底座共享包 semver；平台锁定版本；升级=变更单+A/B 两侧
消费者契约测试）。v1.0.0=B M4 批次冻结版（specs/m4-batch tasks T10，
冻结记录=docs/plan/底座v1.0冻结记录.md）；v1.1.0=A M2 追加（specs/a-m2-knowledge
T01，CHANGE-PLAN-A2-BASE-v1 授权：knowledge_chunks 加 metadata 槽位只加字段，
冻结记录追加 v1.1.0 条目）；v1.2.0=A M4-1 追加（specs/a-m4-1-cpq tasks T06，
CHANGE-PLAN-A4-CPQ-v1 ③ 授权，2026-11-20 用户批准——加法演进：RBAC 加行
quote:write/quote:approve（A M1 预留位兑现，B 三角色行零 diff）+meter 事件类型
白名单 BILLABLE_EVENT_TYPES=("resolution","quote_issued")（BILLABLE_EVENT_TYPE
单值常量保留，B 消费面零 diff），无改/删既有字段语义）；v1.3.0=A M4-2 追加
（specs/a-m4-2-ops-team-roi tasks T01，CHANGE-PLAN-A4-2-v1 ① 授权，2026-11-21
用户批准——加法演进：RBAC 加行 workorder:manage 入 knowledge_engineer+admin
（D-T01-1 用户拍板两行加；approver/svc/agent/viewer 不持），只加动作枚举，
无新表无语义变更）；v1.4.0=SEC1 追加（specs/sec1-safety-hardening tasks T03，
CHANGE-PLAN-SEC1-v1 ② 授权，2026-11-21 用户批准——加值演进：rbac 机制级硬拒
元组加值 quote:approve（service 主体结构性禁签发=铁律 7 审批分离扩展到报价
动作，svc 白名单误配也拒绝；user 路径矩阵零 diff），无新表无 user 语义变更，
冻结记录=docs/plan/底座v1.0冻结记录.md §9）。
"""
__version__ = "1.4.0"
