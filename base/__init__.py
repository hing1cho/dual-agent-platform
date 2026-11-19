"""共享底座包（F-01..F-13 机制层）。

semver 打版（契约 §7：底座共享包 semver；平台锁定版本；升级=变更单+A/B 两侧
消费者契约测试）。v1.0.0=B M4 批次冻结版（specs/m4-batch tasks T10，
冻结记录=docs/plan/底座v1.0冻结记录.md）；v1.1.0=A M2 追加（specs/a-m2-knowledge
T01，CHANGE-PLAN-A2-BASE-v1 授权：knowledge_chunks 加 metadata 槽位只加字段，
冻结记录追加 v1.1.0 条目）。
"""
__version__ = "1.1.0"
