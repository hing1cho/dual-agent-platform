# RETURN — REF1 批次（冻结后一次重构：labels 真值回流+badcase 靶子+main.py 拆分+消环+accept_lib）执行报告

> ⚠️ 合成演示数据 —— 本文档属 Demo 交付物，全部数据为合成演示口径，不声称生产效果；判定链路为规则替身（非模型判定）。

> 状态：**执行完毕（T00–T12 全部落地+T13 终态回归由主会话接手完成，本文档为定稿，交审计）**。执行形态如实记录：前次执行子代理完成 T00–T12（22 commits）后于 T13 前失联（无通知消失，第二次同型事件），**主会话接手 T13 终态回归与 RETURN**（取证按同一命令集执行）。

## 逐任务记录

### T00 文档同步+前置（commit d593392）

spec 四件+指令对入 demo；AGENTS 副本阶段段=REF1 执行中；EXECUTION-NOTES 建档含**断言影响面 grep 清单**（main 引用族/uvicorn 装配点 6 处/base→apps 环 2 处/protected 影响面/check_network 白名单计划/check_doc_numbers 真值联动 52→54）。前置核验全过。偏差 **D-RBAC-1**：spec 写"9 动作"实测全集=8（7 既有+labels:write），按事实集合执行不发明第 9 动作，交审计定性（0013 课一同族计数笔误）。

### T01 labels 真值回流三处接线（stash pop 红转绿续作，commit 8b921b4）

前次执行 T01 红阶段 WIP 经 stash 保全→主会话 stash pop 续作。base/workflow/labels.py 新模块（source 四枚举越界 ValueError 零副作用/ensure_labels_table 幂等/注入钟/synthetic 显式）+test_labels 12 测试+main.py 三端点接线（reopen 可选 reopen_reason 回滚语义零改动/approve 可选 resolution/POST /api/labels 直录存在性不泄漏）+rbac labels:write 加行+test_rbac 8 动作矩阵穷举 32 组合。偏差 **D-T01-1**（T01a/b 两拍合并单 commit 保绿纪律）。反向红亲测（REOPEN_PLACEHOLDER 扰动→1 FAIL→还原）。绿证据：pytest 503 passed+protected 74。

### T02 重放自动回写+J1 验收判据（TDD，commit a914eaf）

run_eval 增事件→source 映射（escalated→escalation_closed/reopened→reopen/disputed→approve）+write_replay_label 唯一出口（synthetic=1，fail closed）+check_labels_criterion **双锚定**（①物理事件总数=期望库三类计数 ②逐事件租户行数对账——**执行中发现初版判据空转两处并修复，反向红亲测 ×3**：只禁回写→FAIL/整块禁用→FAIL/还原 rc=0）。shadow_report 同类回写（labeler=replay:shadow_report）。绿证据：pytest 514+J1 行=20（retail_demo_1 全 escalation_closed/synthetic=1）。

### T03 badcase 靶子五列+transition 闭环判据（TDD，commit 7ff8bdf）

FIX_TARGET_KINDS 五枚举+TRANSITION_STATUSES 三状态+五列幂等迁移（PRAGMA 逐列核对只增）+transition_badcase（**S2 外部验收判据逐字**：open→fixed 三条件①ref ②run_eval_case_result=(red,green) ③pack_slot before≠after；缺任一 ValueError 表行不变；won't_fix 需 labeler+理由）。**ATTRIBUTIONS 四类枚举零改动守护**（AUD-18 教训）。反向红亲测（禁条件③→恰 1 FAIL→还原）。偏差 **D-T03-1**（两拍合并保绿）+**D-T03-2**（won't_fix 真值落 evidence 追加段，五列清单外零新增列，交审计定性）。绿证据：pytest 527。

### T04 消 base→apps 环 judge_fn 注入（TDD，commit f13332f）

gateway.reply 增 judge_fn=None 形参（缺省首次调用 TypeError fail closed 带语义消息）+stand_in_reply 透传+model_generate 同改（链路不消费 judge 形参统一口径交审计定性）+stub.py 同改。**judge 本体 judge.py 零 diff（判定语义零改动）**。判据：`grep from apps.service in base/`=0（机器化 test_base_zero_apps_imports+亲测 0）。注入等价测试（reply/stub 注入 judge 与直调 judge 逐字段全等，四级判定四路径）+fail-closed ×2。端到端 run_eval 60/60。

### T05–T10 main.py 六步拆分（每步一 commit+全量绿：316771d/1186ed1/c247c8a/fd05b35/2d78956/26db5ef）

- **T05 routers/auth+deps.py**（共享依赖收拢：常量/包络/require_auth/APIError 等原文搬移零 diff）+main 1338→1140。
- **T06 routers/knowledge**（kb 七端点+四 helper）→919。断言影响面执行中发现（0013 课二）：test_injection_knowledge 以节标记切 main 源→守卫读源位置等价迁移（断言文本零改动）。
- **T07 routers/observability+dashboard**（七端点）→769。
- **T08 routers/billing+shadow**→630。**发布闸正确工作**：accept_shadow 检查 5/6 首跑红=process 类变更须 run_eval 先行→60/60 快照刷新→rc=0（非回归，闸流程照章）。
- **T09 routers/workflow**（reopen/approve/labels）→484。**执行中发现两处转录漂移并修复**（accept_closure 检查 4 红逼出+逐字 diff 审计）：refund_approve 存在性检查误写→复原 SELECT 1 FROM refunds 逐字；reopen 响应 {**info}→复原六键显式返回。**新增逐字守恒审计程序**：全部已迁端点+helper 与迁出前 main.py 机器 diff（@app.→@router. 归一）全 verbatim（26 项）。教训登记：手抄迁移必须机器 diff 守恒验证，冒烟只覆盖被触发路径。
- **T10 routers/chat+chat_segments 二级切分+装配收口**：chat() 块 58 行≤60（段化语句逐字搬移）+main.py **66 行**≤200（docstring+app+handlers+middleware+include×7）。偏差 **D-T10-1**：design 单文件范围 vs S3 全仓 files_over_400=0 冲突→二级切分 chat_segments.py（交审计定性）。断言影响面：main_mod 族 6 文件等价迁移 chat_mod+test_gateway 575 行纯文件切分 test_gateway_model（断言逐条守恒）。**手术纪律执行记录：两次回归破功并修复**（①chat.py import 清理过度→49 failed→补回修复 532 passed；②helper 草稿缺陷自查撤回未入 commit）。逐字守恒机器证明：8 原样函数 diff verbatim+段化体=run_eval 60 条 answer/audit_steps 逐字节比对+trace 形状零改动。终判据：files_over_400=0/环=0/datetime=0/main 66 行。

### T11 accept_lib 提取+11 脚本迁移（T11.1–T11.11，commits 至 646765f）

`scripts/_accept_lib.py`（净态清理/输出/EXPECTED_CHECKS 自断言/登录/audit_rows）+11 个 accept 脚本逐一迁移（每脚本一 commit+独立 rc=0×2 取证）；**断言逐条守恒**（迁移 diff=样板删除+lib 调用，检查调用点与断言文本未动）+EXPECTED_CHECKS 计数不变（8/8/8/8/8/8/8/9/6/6/11）。断言影响面执行中发现（0013 课二）：T10 文件切分把 test_gateway_model.py 带进 accept_gateway 检查 8 allowlist 封闭清单未随迁→[gateway-check8] 第 8 项登记+冻结断言 7→8 项等价迁移（**非 0008 打地鼠=切分派生而非新增豁免对象**，tasks T10/T11 授权）。**T11 终态：accept 家族 11/11 独立 rc=0**。

### T12 文本同步（commit bdcdeb7）

**scripts/check_health.py 新建**（判据 1 files_over_400=0 全仓硬判据 PASS=158 文件；判据 2 复杂度：REF1 拆分产出面全函数 ≤15 硬判据 PASS（chat=8 最大）；存量 47 处报告制=偏差 **D-T12-1**（全仓拆解=清单外范围，如实列出不冒充达标））；不入 gate=gate 保持 25 项口径（本批次完成定义）。protected 78 行+诚实矩阵 5 行（J1/J2/AUD-07/08/09）+头部更新行+总汇 §8 REF1 段（含执行教训五条）+AGENTS 副本阶段段。绿证据：check_health/doc_numbers/check_labels/check_protected PASS。

### T13 终态回归+RETURN（主会话接手，本 commit）

- 前次执行子代理于 T12 后失联（无通知消失，第二次同型事件——first=执行期中断有用户指令背景，本次无背景，**子代理基础设施稳定性登记为环境事项**）；主会话接手，取证按审计指令同序命令集执行。
- 第一轮：pytest **532 passed**（0 failed 0 skip）+十一验收 **11/11 独立 rc=0**（skeleton/tenant/observability/gateway/knowledge/scenepack/dialogue/closure/billing/dashboard/shadow）。
- 第二轮：gate **25 项 ALL PASS ×2**（/tmp/ref1_t13_gate1.log、gate2.log；含 pytest 全量+accept 家族+run_eval 60/60+doc numbers+发布闸反向红）+run_eval 独立 **60/60**（主口径零改动+快照刷新）+verify_traces **OK**（171/58/58 投影对账）+check_health PASS（files_over_400=0/复杂度≤15 拆分面）+端口净态。

## 铁律自查

- 判定四级顺序/安全层/包判定语义：judge.py 本体零 diff（T04 消环仅注入化）；route.py 未移动（拆分只动 main.py+routers 新文件）；安全层反题回归在 gate 全量内。
- 断言守恒：11 accept 迁移 diff 逐条可复核+EXPECTED_CHECKS 不变；main_mod 引用族等价迁移；**零删除零放宽**。
- key 纪律：本批次零 key 相关代码；check_secrets 全 PASS。
- 时钟注入：四业务目录+新增模块零 datetime.now；窗口/时间轴逻辑确定性（D2=A base/clock.py 单点维持）。
- 合成标注：本 RETURN 首行+check_labels 全 PASS。
- manifest/protected：随任务重算（43→53/74→77+check_health 登记），逐 commit 含授权链。

## 偏差清单

- **D-RBAC-1**（T00）：spec 9 动作 vs 实测 8——按事实集合执行交审计定性。
- **D-T01-1/D-T03-1**：T01/T03 两拍合并单 commit 保绿纪律。
- **D-T03-2**：won't_fix 真值落 evidence 追加段（五列清单外零新增列）。
- **D-T10-1**：chat.py 单文件>400 与 files_over_400=0 冲突→二级切分 chat_segments.py（chat 域承载不变）。
- **D-T12-1**：check_health 复杂度判据=拆分产出面硬判据+存量 47 处报告制（全仓拆解=清单外，如实列出）。
- **D-T11.10-1**：test_gateway_model.py 切分派生字面量进 accept_gateway 检查 8 封闭清单→第 8 项登记+冻结断言 7→8 等价迁移（非打地鼠）。
- **D-exec-1**（环境）：执行子代理两次失联（T01 中断有用户指令背景；T12 后 T13 前无背景消失）——主会话接手 T13；**子代理基础设施稳定性登记为环境事项**，批次完整性由 commit 链+EXECUTION-NOTES 保证未受影响。
