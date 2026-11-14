# SIGNOFF — B M1 切片 2（租户隔离 F-01 真实化）

- **签收日期**：2026-11-15 ｜ 签字人：用户（merge/验收签字权唯一持有者）
- **签收依据**：AUDIT.md 审计 2 轮（第 2 轮为独立会话重审取证，确认第 1 轮结论成立）：**Critical=0 且 Important=0，可提交用户签字**；无豁免。S1–S10 逐条 PASS，四基线命令审计者亲跑各两次一致（pytest 100 passed 含渗透 15 例 / accept_tenant 8-8 / accept_skeleton 11-11 / gate.sh 13 项 ALL PASS）。
- **交付物**：demo 仓库（T00–T14，T02/T03/T05/T06 红绿双 commit）；base/tenants/{auth,rbac,db}.py + login/logout/users 端点 + 统一错误包络 + denied 审计（C02）+ 席位薄层；`tests/pen_test_tenant.py` 15 例越权 100% 拦截；既有检查迁移只增不减（S9 经 git 基线比对双向确认）；accept_tenant.py 8 检查项；诚实矩阵 31 行 F-/FR- 据实。
- **Minor 处置**（只登记不修不进复审）：M-1 T13 改 check_network.py 超任务清单授权缺口（design §8/§10 语义内，白名单类别不变，登记）；M-2 框架端点 /docs 等白名单外 200（无数据泄漏）；M-3 框架级 404/405 不走统一包络（业务端点全合规）。
- **建议区归属**：A-2 pytest.ini 纳入 E8 防削弱基线、A-3 C01 措辞与 check_labels MD_TARGETS 统一——**随 G2/G3 批次或下一变更单登记**，不单独开轮；A-1 display_name=username 维持不阻塞。
- **边界如实登记**：token 明文存库/无 HTTPS/无 CSRF/固定合成密码/审批分离未做（F-07 排 M3）——IMPLEMENTATION_STATUS.md F-01 行逐字载明；判定四级顺序与场景包逻辑零改动。
- **下一步**：G2/G3 第二轮派发（specs/gates-g1-g3/tasks.md T-G2-0..4 + T-G3-0..4，handoffs/交接指令-gates-g1-g3.md 第二轮提示；必读追加本切片 design.md）。
