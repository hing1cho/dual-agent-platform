# SIGNOFF — SEC1 安全整固批（外部审计两轮修复）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。本批为**修复批**（零新功能；检查面净增 186 断言=只增不减）。

- **签字**：用户 2026-11-21（AskUserQuestion 拍板："现在签收"；Minor×2 纪律登记+Minor-2 措辞签收批顺手对齐；建议区 gate 哨兵/check_health 入 gate 登记后续）
- **审计轨迹（三轮会话）**：首轮 AUDIT.md=**FAIL（Critical=0/Important=1/Minor=2）**——探针 22/22 转绿核心战果全绿，唯一阻塞=Important-1（cpq.py 405 行越 check_health 400 硬判据）→ 修复 i1-fix1（fa4e3f7，405→396）**停止条件③触发**：发现 chat.py 478 行同类越限（审计原始日志双 FAIL 并存而 AUDIT.md 仅引 cpq.py=引用不完整）→ 扩范围授权 CHANGE-PLAN-SEC1-I1-EXT-v1（用户拍板）→ 修复 i1-fix2（0a6545d，chat.py 478→351）→ 复审 AUDIT-fix1.md=**PASS（Important 清零+全量回归全绿+移动纯度 AST 五符号逐字对拍零 diff+tests 零触碰+判据/judge.py 零 diff）**
- **出口判据（specs.md S1–S12，审计逐条亲证+复审核验）**：S1 退款执行守卫（否定/疑问/后退一步零退款+转人工话术+审计 3 行+**judge.py 零 diff 对派发基线**）✓；S2 订单号解析口径（点名 SO-1-005 退该单+未点名转人工+_first_order 退役+期望变更 9+6 在①边界）✓；S3 订单级唯一守卫（二次退款 escalated+「已登记」+orders 回写+after_sales 绑定消 None）✓；S4 服务账号禁签发（authorize(service,quote:approve)=False+硬拒三动作+base v1.4.0）✓；S5 shadow promote 真实化（mode=1→0 真实生效+促升后零 shadow 标注正常计量+accept_shadow 断言真实库态）✓；S6 重开回滚归因（同 session 两单独立重开只回滚各自+对账误差 0+诚实矩阵措辞更正）✓；S7 域守卫（B↔A knowledge/trace 双向 404+渗透解除排除=加测）✓；S8 pack schema 加严（三反题拒载+四包合规）✓；S9 A RAG PII 脱敏（手机号→***，rule/model 双轨同罩）✓；S10 健壮性组（引号三处 422/fresh 对账 200/退款审计 tenant/导出多包/golden missing/JSON 类型 422 零半写入/seed FIXED_TS diff=0/签名字段/自然排序/溯源词边界/损坏 PDF 422）✓；S11 CI 修（ci.yml 三步+check_ci --simulate rc=0+本地逐步骤模拟；GitHub 真跑=推送后核对登记）✓；S12 对抗测试与只增不减（逐 ID 24/24+assert/check 960→1146 净增 186+expected 9 改 6 增在①边界）✓
- **探针转绿定格**：审计独立探针 **22/22 PASS**（首轮）+复审 ①②③⑨⑪ 13/13——**外部审计两轮 30 条全部闭环**（Must 1-10+Should 11-20 修复或登记），"全绿≠安全"盲区全部转化为回归检查
- **期望库变更（变更单①边界核验）**：修改 9 条（c-ref-001..006/c-edg-004/c-sam-001/002，全 intent=refund）+新增 6 条对抗（c-adv-001..006）=两类之内，逐 ID 清单入 RETURN；EXPECTED_CASES 60→66
- **证据链**：三轮会话独立取证（env -u PYTHONPATH/串行净态/取证序列纪律）；i1-fix2 移动纯度=AST 五符号 121 行剪切粘贴 SHA-256 逐字零 diff+chat() 路由主体 68 行原位未动+tests 零触碰；git 链 T00→T11（0a70857）+i1-fix1（fa4e3f7）+i1-fix2（0a6545d）；**demo tag `sec1-signoff`（本签收原子同轮）**；demo/specs/sec1-safety-hardening/{RETURN,EXECUTION-NOTES}.md（期望变更逐 ID+对抗 24 项+偏差 D1-D11+自省四条）
- **Minor 处置（用户拍板 2026-11-21）**：Minor-1（S1 审计形状措辞不一致=specs.md vs design.md，执行层实现安全语义成立）=登记，specs.md 措辞签收批顺手对齐；Minor-2（变更单③行号引用错位：F-08/B05→实际唯一出现处=F-07 行，实质已更正）=登记+specs.md 行号签收批对齐；建议区 1（S5"同事务"措辞）/2（accept_shadow grep 假阳性 helper 标签）/3（check_health 未入 gate+gate 输出非空哨兵）=**登记后续**（gate 改动须变更单，SEC1 后/总装期；A M4-2 建议 3 同源合并）
- **批次定位**：**外部审计两轮 30 条全部闭环**（修复或登记）——"全绿≠安全"盲区转化为回归检查（净增 186 断言）；退款链路安全化（口径变更=解析订单号）+影子真实切正式+回滚归因+域守卫——**演示约束解除：退款/影子切正式两幕自本签收起可演示**。**下一步=A M5 私有化+POC 派发（前置达成——specs/a-m5-privatization-poc/ 四件+指令对+变更单已备）**→总装（specs/final-assembly/ 已备，SEC1 签收=影子幕解锁）→tag demo-exit=Demo 范围完整出口；B-S14 窗口；人力项=标注+D10

## 偏差/登记

D1-D11（执行侧偏差全量见 RETURN）：D9 代理环境伪影闭环（用户亲答关代理后净态复跑全绿——litellm loopback 黑洞+重试，代码零 diff）/期望变更两类边界逐 ID（变更单①）/对抗 24 项（S12）/i1-fix1 停止条件③停机登记（chat.py 发现+审计引用不完整）/i1-fix2 扩范围纯移动（AST 对拍）/Minor-2 行号笔误（spec 起草笔误，签收批对齐）/审计引用不完整（复审 §4 转录，结论不受影响）。**教训候选（签收后入复利笔记）：①全绿≠安全——资金动作路径必须有对抗测试；②check_health 未入 gate=越限漏过一轮的根因（建议 3，与 A M4-2 建议 3 合并登记）；③审计取证引用完整性——复现块须引全部 FAIL 行。**
