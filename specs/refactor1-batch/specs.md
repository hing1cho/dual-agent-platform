# Specs — REF1 行为规格（WHEN-THEN）

### S1 labels 真值回流（D5=A，AUD-10/J1）
- WHEN reopen 端点收到可选 body.reopen_reason
  THEN 回滚照旧（M3 语义零改动）+labels 自动写一行(source=reopen, label=reopen_reason, labeler=principal)；缺省 reason=写 labels(source=reopen, label="（未提供原因）")——**三类真值不允许蒸发**。
- WHEN approve 争议处置带可选 resolution
  THEN labels(source=approve, label=resolution)。
- WHEN POST /api/labels（labels:write=admin+agent；viewer/svc 403+denied 审计；跨租户 request 404 存在性不泄漏）
  THEN 直录 labels(source=抽检|escalation_closed|…)；source 非法 422。
- WHEN 重放仿真库 60 条
  THEN labels 行数=(escalated+reopened+disputed) 计数（逐 request 恰 1 行）且全部 synthetic=1（铁律 1）；**labels 行数=三类事件计数（验收判据，J1 机器可否证）**。

### S2 badcase 靶子（AUD-11/J2）
- WHEN badcase open→fixed
  THEN 必须同时：①fix_target_ref 指向物存在/被改 ②run_eval 该 case 由红转绿 ③pack_slot 类 pack_version_before≠after；缺任一 → transition 拒绝（ValueError，表行不变）；won't_fix 需 labeler+理由。badcases 五新列只增不改既有行；**ATTRIBUTIONS 四类枚举零改动**（AUD-18 教训：上下文缺失走可空列，禁加第五类）。

### S3 main.py 拆分（AUD-07）
- WHEN 拆分完成
  THEN routers/{auth,chat,workflow,observability,billing,shadow,knowledge,dashboard}.py 按域承载；chat() ≤60 行（判定链纯函数段化）；全仓 files_over_400=0、单函数复杂度 ≤15（体检脚本判据）；**全部端点行为/审计形状/trace 投影/错误包络/存在性不泄漏逐位不变**（全量 pytest+gate 25+run_eval+十验收零回归）；控制面哈希变化=本单授权（F-13 验收题语义不受影响：新增场景仍只加包与数据）。

### S4 消 base→apps 环（AUD-08）
- WHEN gateway.reply/model_generate/stand_in_reply 被调用
  THEN judge 由调用方注入（judge_fn 参数，缺省 None=TypeError fail closed）；`grep -rn "from apps.service" base/` 零命中；**行为零改动**（judge 逻辑本体零 diff——apps/service/judge.py）。

### S5 accept_lib 提取（AUD-09）
- WHEN 迁移完成
  THEN scripts/_accept_lib.py 承载公共样板（净态清理/输出/EXPECTED_CHECKS 自断言/登录/audit_rows）；11 个 accept 脚本逐一迁移；**断言集合逐条守恒**（迁移前后逐脚本检查数与断言文本等价——迁移 diff 审计可复核）；零放宽零删除（铁律 6）。

### S6 通用
- pytest 全量+gate **25 项**+run_eval 零回归 ×2+十验收 rc=0；manifest/protected 随任务重算（文件集变化=本单授权）；时钟注入 grep 维持；合成标注全覆盖；**判定四级顺序/安全层/包判定语义零 diff**（apps/service/judge.py+base/security+router 判定主干 diff=空——拆分允许移动位置，禁改语义）。
