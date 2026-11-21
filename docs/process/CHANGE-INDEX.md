# CHANGE 登记簿

> 纪律：新变更单先在本簿登记 ID，再落文件；ID 全局递增不复用。模板见 `docs/process/变更单模板.md`。

| ID | 日期 | 状态 | 摘要 | 记录 |
|---|---|---|---|---|
| CHANGE-B-M1-C08-v1 | 2026-11-14 | approved | 切片 1 最小门禁（C08）例外 | `docs/process/CHANGE-B-M1-C08-v1.md` |
| CHANGE-DOC-AUDIT-2026-11-14 | 2026-11-14 | approved | 2026-11-14 审计 P0/P1 修复批次 | `docs/process/CHANGE-DOC-AUDIT-2026-11-14.md` |
| CHANGE-PLAN-S2-ADJ-v1 | 2026-11-15 | approved | 切片 2 规划前裁决批次：铁律 1 扩展 .md 交付物 + denied 审计事件 + §9 23 条裁决 | `docs/process/CHANGE-PLAN-S2-ADJ-v1.md` |
| CHANGE-PLAN-B3B4-ADJ-v1 | 2026-11-15 | approved | B-S3/B-S4 批次规划前裁决：复用清单 F-06 Langfuse 改判（薄层自研 trace）+ 契约 §6 trace 登记 + gate 用例 16/17 扩展授权 + 阈值表登记路径 | `docs/process/CHANGE-PLAN-B3B4-ADJ-v1.md` |
| CHANGE-DOC-S9-LANDING-v1 | 2026-11-15 | approved | 总汇 §9 采纳项文档落点批次：PRD-A×3 / PRD-B×2 / 底座 §3 / 路线图×9 注记 / 验收剧本 v0.2 / PLAYBOOK §7（纯文档，demo 副本随 B-S5 T00 同步） | `docs/process/CHANGE-DOC-S9-LANDING-v1.md` |
| CHANGE-FIX-C1-CLOSE-v1 | 2026-11-15 | approved | B-S4 C1 定向收口授权（不计轮次）：RETURN-fix2 字面量脱敏+交付树复扫+微型复审；常设规则=报告叙事禁写占位串字面量 / B-S5 必含 allowlist 单源化 / 副本须全产出物落盘后复扫 | `docs/process/CHANGE-FIX-C1-CLOSE-v1.md` |
| CHANGE-PLAN-B4-THRESHOLD-v1 | 2026-11-15 | approved | B-S4 实测值登记（C04 路径）：阈值表 #12 成本归因误差 provisional（0.00%，Demo mock 口径，真端点待 key） | `docs/process/CHANGE-PLAN-B4-THRESHOLD-v1.md` |
| CHANGE-PLAN-B5-ADJ-v1 | 2026-11-15 | approved | B-S5 规划前裁决：复用清单 F-05 改判（自研薄层中文模式表，Presidio/LLM Guard 留生产参考）+ RBAC 加行授权（knowledge:manage/search）+ gate 用例 18 + allowlist 单源化落点 + 契约 §1 KB-ID 登记 + ADR-004 槽位声明 | `docs/process/CHANGE-PLAN-B5-ADJ-v1.md` |
| CHANGE-PLAN-M0-THRESHOLD-v1 | 2026-11-15 | approved | M0 实测值登记（C04 路径）：#2 影像 OCR 不达标→人工补录裁决 / #10 引用正确率 jieba 100% / #11 注入拦截 100% 红线；#6/judge 仍待 key | `docs/process/CHANGE-PLAN-M0-THRESHOLD-v1.md` |
| CHANGE-PLAN-M0-KEYTRACK-v1 | 2026-11-15 | approved | key 轨实测登记 + judge 口径裁定（可比 n=52，8 条 null 期望不计分母）：#6 快档优先路由建议（双档质量 9/9，成本 57–62%）+ 新增 #14 judge 一致率 94.23%/98.08% provisional；真端点三场景入 ADR-006（097c3cc） | `docs/process/CHANGE-PLAN-M0-KEYTRACK-v1.md` |
| CHANGE-PLAN-M2-B6-ADJ-v1 | 2026-11-15 | approved | B-S6 审计 Critical-1 裁定：#9 分母=具备路由真值的条数（52，剔除 8 条鉴权/校验层拦截无真值样本）+ PRD-B FR-B03 分母措辞修订 + D1 级联路由执行定稿 + D5 helpers.post 超时 5s→12s 批准（B-S8 T00 落点） | `docs/process/CHANGE-PLAN-M2-B6-ADJ-v1.md` |
| CHANGE-PLAN-M3-ADJ-v1 | 2026-11-15 | approved | M3 批次规划外收口（C01–C04）：ADR-05 补测授权（lab 微批次并行，D1=A）+ RAG 质量评测落点（阈值表 #15 ⏸+剧本加注，D2=A）+ 契约 §6 refund/sla_breach 形状登记与交接指令勘误（C03 已落）+ M3 出口缺口处置决议（C04：escalation_reason/kappa CI/引用判定=M3 后补充任务；仿真库+变更触发回归+周报导出=M4 强制消费项；租户下调/排队=Demo 边界登记；RETURN 挂起声明扩全） | `docs/process/CHANGE-PLAN-M3-ADJ-v1.md` |
| CHANGE-DOC-AUDIT-2026-11-15-v1 | 2026-11-15 | approved | 全项目文档体检 P0/P1 修复批次（三路并行体检 ~34 条）：handoffs/README 对账重建（P0 防重派）、CONSTRAINTS 落地注记（防审计误判）、PRD-A 镜像 ADR-003、复用清单三处旧判残留、复用总账三版本统一 2/20/26、路线图/M0 方案状态列、G1 清单补 17–21 行、specs 陈旧状态行；C15 缓办登记 | `docs/process/CHANGE-DOC-AUDIT-2026-11-15-v1.md` |
| CHANGE-PLAN-REVIEW-2026-11-18-v1 | 外部审计（合并版 2026-11-16）评审落地：18 条定级 17 实证/0 驳回+D1–D12 拍板（D6 搭车窗口因 M4 在执行修正为签收后首批）+P0 七项落地（HANDOFF 横幅/B-S3 补镜像/PRD-A quote_outcome/底座 F-13 三层/路线图 B-S14+阈值 #16/AGENTS 瘦身/MILESTONES 建立/v0.1 指针）+M4 后排期登记 | approved_by_user_2026-11-18（按推荐） |
| CHANGE-PLAN-B14-L1-v1 | B-S14 立项裁定（短期多轮上下文 L1 独立垂直切片）：取号 B-S14+七护栏引用记忆策略 ADR ③+入场券=合成多轮对照题集+窗口=REF1 签收后；验收判据=第二轮省略实体命中/跨会话取回=0/安全层逐位一致/#16 首值 | approved_by_user_2026-11-18（D12=A 按推荐；权威源=作品库 30-决策/记忆策略 ADR） |
| CHANGE-PLAN-A2-BASE-v1 | 底座 v1.0.0→v1.1.0 升级（A M2 随批）：knowledge_chunks 加 metadata 槽位（只加字段）+base 版本 bump+冻结记录追加——变更单义务=两侧消费者契约测试+全量回归 | 已批准（2026-11-19 用户三项全批） |
| CHANGE-PLAN-A3-EVAL-v1 | A M3 随批：gate 26→27（accept_a3_qa 入列，检查只增不减）+阈值表新行 #19（A 问答三指标 provisional，复冻=G-A60 标注后）+#7 规则基线注记+数据飞轮升机器判据（路线图 C4 注记消费：拒答→补录工单→同题复测绿） | 已批准（2026-11-19 用户三项全批） |
| CHANGE-PLAN-A4-CPQ-v1 | 2026-11-20 | approved（2026-11-20 用户批准后派发执行；审计 PASS+签收 tag a-m4-1-signoff，状态行翻转=Minor-1 兑现） | A M4-1 随批：gate 27→28（accept_a4_cpq 9 检查）+D-A2 解除授权（方案 B 双事件计量=chat resolved→metered(resolution)+报价签发→metered(quote_issued)；零计量断言族严格化预授权）+base v1.1.0→v1.2.0 加法演进（RBAC 加行 quote:write/quote:approve+meter 事件白名单+两侧契约测试）+契约 §6 第 11 例 cpq_event 登记+阈值表 #13 注记（无新增阈值行）+check_network 白名单+2 | `docs/process/CHANGE-PLAN-A4-CPQ-v1.md` |
| CHANGE-PLAN-KEYCHAIN-KEY-v1 | 2026-11-20 | approved（2026-11-20 用户拍板"好"） | key 注入口径细化：铁律 2 resting place 允许 macOS Keychain（明文文件/日志/git 仍禁，使用仍只走环境变量）+注入方式 launchctl setenv→Keychain 取用命令（AGENTS 命令节登记；每日重输痛点消除；demo 镜像随 A M4-1 T00 同步） | `docs/process/CHANGE-PLAN-KEYCHAIN-KEY-v1.md` |
| CHANGE-PLAN-DOC-AUDIT-2026-11-20-v1 | 2026-11-20 | approved（2026-11-20 用户拍板"一并修"，随 A M4-1 签收批执行） | 文档一致性批：DOCS-AUDIT 10 条（demo/README 产品化+demo/AGENTS 命令段+PLAYBOOK 形态措辞+IMPLEMENTATION_STATUS 硬数字指针化+F-07 边界句[亲证 create_handoff 零调用方]+handoffs 坏链）+A M4-1 审计建议 1/3（模板 verify_traces 紧邻注记+绝对路径清单节）+建议 2 白名单复核登记后续 | `docs/process/CHANGE-PLAN-DOC-AUDIT-2026-11-20-v1.md` |
| CHANGE-PLAN-A4-2-v1 | 2026-11-21 | approved（2026-11-21 用户决策点三项全批，含角色轨=本批双轨） |
| CHANGE-PLAN-SEC1-v1 | 2026-11-21 | approved（2026-11-21 用户亲批期望边界；派发前置=A M4-2 签收） |
| CHANGE-PLAN-A5-PRIV-v1 | 2026-11-21 | proposed（待批准——决策点 1 Docker 降级已拍板，本单落单确认；②③随 spec 拍板） | A M5 随批：①F-12 验收口径降级（Compose 断网整包→非容器四件举证，Compose=生产参考）②契约 §6 第 13 例 poc_installed ③gate 29→30（accept_a5 8 检查）④wheelhouse 网络豁免登记 | `docs/process/CHANGE-PLAN-A5-PRIV-v1.md` |
| CHANGE-PLAN-FINAL-v1 | 2026-11-21 | proposed（待批准——随总装 spec 拍板） |
| CHANGE-PLAN-SEC1-I1-EXT-v1 | 2026-11-21 | approved（2026-11-21 用户拍板扩范围） | SEC1 Important-1 修复范围扩展：chat.py 478 行同类越限（SEC1 接线+84；审计引用不完整登记）授权纯移动拆分至 ≤400——红线不变（零断言删除/零行为变更/400 阈值不动） | `docs/process/CHANGE-PLAN-SEC1-I1-EXT-v1.md` | 总装随批：①gate 30→31（accept_final 6 检查=一条命令串联）②诚实矩阵纯措辞更正授权（口径级=独立修复批）③Demo 出口口径（复审 PASS+签收=tag demo-exit=范围完整出口）④check_labels TARGETS 扩展 | `docs/process/CHANGE-PLAN-FINAL-v1.md` | 安全整固批随批：①期望库变更授权（refund 类+对抗 ≤12 条，逐 ID 对账）②base v1.3.0→v1.4.0（硬拒元组+quote:approve+pack schema 加严）③诚实矩阵口径更正（回滚粒度=after_sales 归因）④契约 refund 例加 tenant_id ⑤gate 计数不变；judge.py 零 diff=修复全在执行器/编排/校验层 | `docs/process/CHANGE-PLAN-SEC1-v1.md` | A M4-2 随批：base v1.2.0→v1.3.0（RBAC 加行 workorder:manage，B 三角色零 diff）+gate 28→29（accept_a4_2 9 检查）+契约 §6 第 12 例 team_handover+阈值 #20（A ROI 指标 provisional+知识命中率挂起登记） | `docs/process/CHANGE-PLAN-A4-2-v1.md` |
