# SIGNOFF — B M2 切片 6（对话真实化 FR-B03/04）

- **签收日期**：2026-11-15 ｜ 签字人：用户
- **签收依据**：AUDIT.md + 复审记录（终局）——首轮 Critical=1（#9 分母口径跨指标挪用），用户裁定路径 2（可比口径+变更单 CHANGE-PLAN-M2-B6-ADJ-v1 C1/C2）后复审终局：**Critical=0 且 Important=0**（C1 授权口径 52/52=100% 达成；剔除 8 条与裁定清单逐字一致、确无路由真值；PRD 修订镜像逐字同步；全量回归 321×2/六验收/gate 20 项零影响）。执行侧其余全部一次通过（安全层模型零参与双证、数字核验 100%、D5 如实挂账、D7 转发器纪律）。
- **交付物**：base/dialogue/router.py（三段式双模+级联定稿 C3）、base/orders/service.py（数字核验）、安全层规则前置（judge.safety_check）、judged span segment 加字段、route_eval/accept_dialogue（gate 用例 20）、manifest 35 文件（seed 包移出=B-S7 建议区 A 落点）、FR-B03/04 诚实矩阵。
- **阈值登记（C04）**：#9 = 100.0%（可比口径 n=52；model 口径 model_decided=3 样本量注记如实）。
- **挂起项**：真模型 RAG 回答生成质量评测（路由分类已走真模型；RAG model 版经 mock 验证机制）→ B-S9/评测剧本口径；#8 kappa（用户标注中）。
- **里程碑口径**：B-S6 = **M2 第三片——M2 出口达成（B-S5+S6+S7 三片齐）**。下一步 M3（specs/m3-batch-bs8s9/ 已就绪）。
