# SIGNOFF — B M2 切片 5（知识管道 F-03 + F-05 最小集）

- **签收日期**：2026-11-15 ｜ 签字人：用户（merge/验收签字权唯一持有者）
- **签收依据**：specs/b-m5-knowledge/AUDIT.md——**Critical=0 且 Important=0，一次过审**；S1–S10 逐条 PASS 三要素齐全；RETURN §七"终态绿待补验"挂账**已由审计补验关闭**（净态下 gate 18/18 ×2 + accept_knowledge 8/8 ×2 + pytest 250 passed）；偏差 11 条逐条按审计补充裁定核验（#1–#7/#10 合规、#8/#9 按执行定稿、#11 合规且表扬）；Minor 1 行（test_rbac 文档串 ×3→×5 陈旧，随后续改动顺带修订）。
- **交付物**：demo 仓库 T00–T14 共 22 commit（TDD 红绿拆分）；pack 驱动生成器 gen_data.py（20/50 + 知识种子 37，前 3 项逐字兼容）；base/knowledge/（store 版本链状态机/chunk 分块打标/search FTS5+jieba 单语句检索）+ base/security/（validate 数值溯源/mask PII 薄层/patterns 注入模式表）；知识 API 七端点 + RBAC 加行（C02）；allowlist 单源化（C03/C2 落点）；accept_knowledge.py（8 项，gate 用例 18）；jieba==0.42.1 入 requirements（ADR-004 结论）；诚实矩阵 F-03/F-05"已实现"+边界。
- **执行裁定登记（随本 SIGNOFF 定稿，spec 历史件不回写）**：偏差⑧ CSV 导入=表头三列契约 + body doc_type 覆盖/缺省行 type；偏差⑨ 知识种子=每租户 31 FAQ+6 政策（published 30/5 + 状态种子各 1，合计 37）。审计建议区"偏差文本与执行定稿对齐"登记为后续切片 spec 修订时对齐项（非阻塞）。
- **并发事故关联**：首次派发因违反前置（M0 未签收）+并发事故中止；重派后执行侧在 RETURN §七按排他规则正确挂账，终态绿由审计补验确认——0009 规则首次全程自证闭环。
- **里程碑口径**：B-S5 = **M2 第一片（1/3）**；M2 出口 = B-S5 + B-S6 对话真实化 + B-S7 场景包机制。
- **下一步**：①B-S6/B-S7 spec 起草（计划会话，两片均只依赖 B-S5 ✓，执行顺序建议 B-S7→B-S6）；②key 轨微型审计随时可派（审计指令-m0-keytrack-v1.md）；③阈值表余 2 行待测（#8 kappa=B M3 标注、#13 计费误差=B-S10）。
