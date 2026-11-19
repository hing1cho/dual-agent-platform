# Specs — A M1 行为规格（WHEN-THEN）

### S1 FactoryAgent 骨架（引用底座@v1.0）
- WHEN apps/factory 服务启动（独立端口? **否——同一 8000 端口分路径前缀 /factory/api/**：单服务双 app 域，排他纪律简单化）
  THEN /factory/api/health+widget+auth（login/logout：factory_demo 用户）可用；底座 F-01/02/06 白嫖零改动。
- WHEN factory_demo 租户 chat-lite（POST /factory/api/chat，机加工查询）
  THEN 规则替身判定：A 包 intents 命中→config 回答（resolved 形状**不计费不计量**，骨架期零计量裁定）；escalation_keywords 命中→escalated；未命中→unresolved fallback——四级顺序铁律**同构复用**（apps/factory 消费 base 判定形状，**不 import apps/service**）。
- WHEN 任意 factory 端点被调
  THEN 审计/trace 白嫖形状与 B 侧同构（received→judged→responded；denied 拒绝路径）。

### S2 行业角色权限矩阵（FR-A01）
- WHEN factory_demo 用户（knowledge_engineer/approver）调用动作
  THEN RBAC 放行集合=矩阵定义（knowledge_engineer：knowledge:manage/search/chat:send/dashboard:view；approver：chat:send/dashboard/view——**报价审批动作=A M4 接入时定名**）；B 侧 admin/agent/viewer 矩阵**零改动**；service 白名单机制不变。
- WHEN 越权组合（viewer×chat 等）
  THEN 403 E_FORBIDDEN+denied 审计 1 行（B 侧同款包络）。

### S3 跨租户 0 泄漏（出口判据）
- WHEN A 租户凭据访问 B 租户资源（/api/chat B 侧 session、B 侧 trace）或反向
  THEN 404 E_CROSS_TENANT 逐字节一致（存在性不泄漏）+denied 审计；**A/B 两域数据物理隔离**（factory_demo 库 vs retail 库）。
- WHEN 渗透反题（跨租户 session/trace/labels 全组合）
  THEN 100% 拦截（pen_test_factory 族）。

### S4 config-only 薄场景包正式化（F-13/A-S0）
- WHEN loader 加载 machining_query.json
  THEN platform=factory 校验通过（E6）；schema v1 全槽位合规（synthetic=1 铁律 1）；**控制面哈希不变**（新文件+接线=新增非改判定，F-13 验收语义）。
- WHEN 新增未预置场景（验收题）
  THEN 只加包与数据文件，控制面代码哈希不变。

### S5 通用
- pytest 全量（B 侧既有零回归+A 新测试族全绿）+gate **25 项**（不扩）+run_eval 主口径零改动+十一验收 rc=0+时钟注入 grep 维持（apps/factory 零 datetime.now——走 base/clock.py D2=A 单点）+key 纪律（骨架零模型调用）。
