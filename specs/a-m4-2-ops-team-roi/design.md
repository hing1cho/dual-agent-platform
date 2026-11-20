# Design — A M4-2 技术设计

> 依赖白名单：**零新增第三方依赖**（stdlib+既有栈）；零网络出站；零模型调用（纯规则替身，铁律 9）。
> 单服务双域延续（/factory/api 前缀）；judge_lite/判定铁律/chat 路径/B 侧零触碰；base 变更仅 RBAC 加行（决策点 1，A M4-1 v1.2.0 先例）。

## 1. base v1.2.0→v1.3.0（变更单①）

- `base/tenants/rbac.py`：A 角色集合加动作 `workorder:manage`（knowledge_engineer+admin；approver/svc/B 三角色零 diff）；`base/__init__.py` bump 1.3.0；tests/contract 三测同步；底座冻结记录追加条目。**不做**：无新表/无 F-xx 语义变更（纯动作枚举加值）。
- 变更单义务：两侧契约测试+全量 pytest+gate ×2 作为升级回归证据。

## 2. maintenance pack + 设备工单

- `apps/factory/packs/maintenance.json`@1.0.0：escalation（"预测寿命"等越界词→转人工+诚实矩阵）/block/intents（故障查询/维修历史/工单进度）/fallback；**成本域词不进本包**（域隔离，0003）。种子：设备 5 台+故障描述语料+维修记录若干（equipment_id metadata）；`data/factory/workorders/` 生成器扩展（15 工单 seed=20261121，两次 diff=0，附件 D §2 数量）。
- `apps/factory/workorder.py`：DDL `factory_workorders(id MW-, tenant_id, equipment_id, fault_desc, status, fix_summary, created_request_id, created_at, fix_confirmed_at, closed_at)`（ensure 幂等，seed 系表）；`transition_workorder(state, event)` 纯函数穷举（reported→[diagnosed via suggest|cancelled]？——**Demo 状态集：reported→diagnosed→fix_confirmed→closed**；diagnosed=检索+处置建议落库（fix_plan+引用 JSON 列）；非法迁移 ValueError→422）；时钟全注入（base/clock）。
- 检索驱动处置：suggest 端点=语义工单查询（equipment+故障关键词）→search_factory（谓词下推复用）→top 建议带 citations；零命中→refused+`replenish.open_ticket` 复用（A M3 幂等机制）——**两域工单衔接点仅此一处**（MW 工单引用 WO- 补录单 id 字段）。
- 回填：close-visit 后 `backfill` 端点→`base.knowledge.store.create_version`（draft）+chunk metadata={"equipment_id","fault_mode","source":"workorder","wo_id"}→publish（治理链；无旁路直写）。回填文档 doc_type=policy 通用（LEGAL 枚举既有值，零 base 变更）。
- 端点 `routers/workorder.py`：POST /factory/api/workorders（创建+即刻 suggest？拆分：POST 创建 reported；POST /{id}/suggest 检索建议；POST /{id}/confirm-fix；POST /{id}/close-visit；POST /{id}/backfill；GET 列表）。全部 require_auth("workorder:manage")；denied 包络=A M1 同款。

## 3. 报价小组 team.py

- `run_team(db, tenant_id, inquiry_input, principal, now) -> dict`：TR-<租户号>-<序号> run_id；
  ①解析员：parse.py（PDF 输入）或结构化输入直传→零件特征 dict（part_no/material/size/features）；
  ②成本核算员：costing.py 全量五层（**难档 refused→终止**：return {status:"refused", stage:"costing", reason}）+ratecard.latest_published 版本注入；
  ③合规审查员：规则校验器（价格承诺字段=总价/layers 非空、快估不进签发=无 quick 字段、费率卡版本已发布、工艺路线非空）→pass/fail（fail=终止+原因）；
  ④终点：create_quote（A M4-1 既有）落 **draft**+响应"待人类审批"（不调 issue_quote）。
- 留痕：每站交接 log_step(step="team_handover", detail={run_id, from_role, to_role, stage, quote_id})——session_id=null 不入 chat 不变式（retested/cpq_event 先例）；trace 子 span `team:analyzer|costing|compliance|handoff`；**主 span 投影==team_handover 序列**（审计指令取证项）。
- 不可绕过：编排以发起人身份（quote:write）执行；issue_quote 需 quote:approve（approver）——**代码路径上编排不持有审批凭证**；accept 反题=以 engineer token 调 issue→403（既有 RBAC 语义复测）。
- 对拍：accept 用同输入直调 costing 独立算式 vs 团队产出 layers 逐层全等（误差 0）。
- **双轨接线（决策点 2）**：角色执行器带 mode 参数（rule 缺省=model 经 `base.gateway.gateway.reply`——F-02 全套复用，apps 层不直连 LiteLLM）；role prompt=apps/factory/roles/{analyzer,compliance}.md（版本库文件，加载进 messages，temperature 固定 0——0010 课二校准口径内嵌）；解析员 model 输出=特征草稿 JSON→规则校验器（枚举/必填/格式）通过才入 payload，失败=降级 rule 结果+degraded 留痕；合规员 model 输出=审查说明文本（只附加，pass/fail 权威=规则）；核算员**恒 rule**（costing.py，代码路径无 model 分支=结构性 F-05 保证，grep 判据：team.py 核算段无 gateway 调用）。
- 余额预检：T06 前置步（1 次轻量调用）；402/异常→RETURN 挂起登记+rule 轨继续；无 key→reason=key_ref_unset 既有降级。真模型实测带 n 写入阈值 #21（provisional）。

## 4. ROI 看板 roi.py

- 重算函数（纯函数，注入 now/窗口）：`quote_lead_times(db, tenant_id, window)`（INQ→Q issued 配对；未签发=窗口上限截尾计入中位样本+**截尾计数单列**）；`issue_rate`；`adoption_rate`（issued 且 layers/金额/路线与 draft 快照零改动——draft 快照列已在 quotes 表[stores draft layers]）；`refusal_rate`（audit 行 refused 计数÷chat 总数，本租户窗口）；`knowledge_hit_rate`=**恒挂起**（返回 {"status":"suspended","reason":"分母=剔除应拒答题，待 G-A60 标注"}，不填估计值）。
- 端点 GET /factory/api/roi（dashboard:view）：JSON+口径文档（definition/denominator/window/source per 指标）+GET .../roi/view（HTML，cpq_views 先例 string.Template）。
- 对账：accept 侧独立 SQL 复算 vs 端点输出误差 0（A M4-1 审计同款方法）；截尾样本计数单列展示（防平均数掩盖）。

## 5. gate 29 入列

- `scripts/accept_a4_2.py`（EXPECTED_CHECKS=9，_accept_lib 复用，检查①–⑨=specs S7 清单）；gate.sh run 29（只增不减）；G1 清单 29 行+演进链；check_doc_numbers 真值=29（**四处计数行同步：CONSTRAINTS/G1 清单/README/AGENTS 文档地图——A M4-1 签收批漏改 AGENTS 教训入 checklist**）；protected/manifest 重算随任务。
- check_network：team/roi/workorder 零出站；check_deps：零新增。

## 6. 测试策略与任务序列

- TDD 全口径任务红绿留证；状态机/编排/重算=纯函数可重放；测试金字塔照契约 §8。
- T00 同步+前置+影响面 grep 复核落 EXECUTION-NOTES → T01 base v1.3 RBAC（TDD）→ T02 maintenance pack+种子（TDD）→ T03 工单状态机（TDD）→ T04 工单 API+检索处置+回填治理（TDD）→ T05 团队编排+留痕（TDD）→ T06 团队对拍+不可绕过反题（TDD）→ T07 ROI 重算+端点（TDD）→ T08 gate 29+阈值 #20+文本同步 → T09 终态回归 ×2+RETURN+停止交审计。
- 派发参数：零模型调用（无 key）；端口 8000；零新依赖；前置=A M4-1 签收 ✓（a-m4-1-signoff）+本 spec 批准+CHANGE-PLAN-A4-2-v1 批准。
