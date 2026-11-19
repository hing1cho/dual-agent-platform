# CHANGE-PLAN-A2-BASE-v1 — 底座 v1.0.0→v1.1.0 升级（A M2 随批）

> 状态：**已批准（2026-11-19 用户拍板，随 A M2 spec 三项决策点一并全批）**｜ 日期：2026-11-19 ｜ 提案：计划会话（A M2 spec 起草）
> 授权依据：契约 §7（底座共享包 semver；升级=变更单+A/B 两侧消费者契约测试）+PLAYBOOK §2（底座二次消费者才提取——A 为 F-03 第二消费者）+底座 v1.0 冻结记录升级路径条款。

## 变更内容（只加字段）

1. `base/knowledge/store.py`：knowledge_chunks DDL 加 `metadata TEXT DEFAULT NULL`；create_document/create_version 的 chunk dict 透传 `metadata` 键（JSON 序列化；缺省/非 dict=NULL）。
2. `base/__init__.py`：`__version__` 1.0.0→1.1.0。
3. `docs/plan/底座v1.0冻结记录.md`：追加 v1.1.0 条目（变更内容/日期/本变更单号/回归证据指针）。
4. `tests/contract/test_base_version.py`：守护断言同步 1.1.0。
5. ⟦2026-11-19 审计 M-1 补登（用户拍板=审计建议 1 采纳）：`base/knowledge/store.py` LEGAL doc_type 枚举值加 `process_card`——A M2 T06 执行期落地（RETURN D-T06-1，S5 逐字要求；只增不减，faq/policy 保留，B 路由自有字面校验不变=B 域不收 process_card 隔离保持，B 侧零回归有据）；原「变更内容」四项未逐字列此项=口径账实不一致，本项补登消除。⟧

## 语义与影响

- B 侧零影响：B 调用点不传 metadata=NULL，既有 B 测试/accept 零回归义务；F-13/判定/审计形状零触碰。
- A 侧受益：零件号/版本/工序/效期等行业 chunk 元数据有承载槽位（行业内容不入 base 列定义，0001）。
- 演进合规：schema 演进只许加字段（契约 §6 同款纪律）。

## 回归义务（批准后强制）

两侧消费者契约测试全绿（tests/contract 9 测）+全量 pytest+gate 全项+run_eval 60/60——升级 commit 与 A M2 T01 内提供证据；任一红=停机。

## stop_conditions

①两侧任一契约测试红且修后仍红 → 停机交计划会话；②发现需删/改既有列语义才能实现 → 停机（本单只授权加字段）；③回归义务缺证 → 不得合并。
