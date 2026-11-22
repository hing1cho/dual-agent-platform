# G1 gate.sh 验收用例清单

> 地位：CONSTRAINTS §1「待落地门禁清单」G1 行验收标准"一条命令逐项输出 PASS/FAIL"的**用例展开**。G1 批次执行 agent 按此逐项实现并自验；审计按此逐项取证。
> 纪律：每个用例必须"故意喂坏样本能红"——只验证 pass 不验证 fail 的门禁不是门禁（E8 反作弊）。
> 注：2026-11-15 增用例 13（消费者契约最小形态，CHANGE-PLAN-S2-ADJ-v1 D3）。**用例 14/15（G2/G3，specs/gates-g1-g3）与用例 16（B-S3，CHANGE-PLAN-B3B4-ADJ-v1 C03）随后续批次落地增补本清单**（2026-11-15 计划会话补登记，RETURN-b-m3 偏差 D3）。**⟦计数演进：G1–G3 后 16 条 → 补登 17–21（CHANGE-DOC-AUDIT-2026-11-15-v1 C12）→ M4 批次 22–24（specs/m4-batch tasks T14 授权）→ M4F1 批次 25=文档数字对账（specs/m4f1-batch tasks T02 授权，CHANGE-PLAN-REVIEW-2026-11-18-v1 D1=A）——gate 实况：G1–G3 后 16 项、M3 T11 后 21 项、M4 后 24 项、M4F1 T02 后 25 项、A M2 批次 26=A 知识管道 accept_factory（specs/a-m2-knowledge tasks T09 授权）后 26 项、A M3 批次 27=A 问答评测 accept_a3_qa（specs/a-m3-qa-eval tasks T08 授权，CHANGE-PLAN-A3-EVAL-v1）后 27 项、A M4-1 批次 28=A CPQ accept_a4_cpq（specs/a-m4-1-cpq tasks T10 授权，CHANGE-PLAN-A4-CPQ-v1）后 28 项、A M4-2 批次 29=A 设备工单+报价小组+ROI accept_a4_2（specs/a-m4-2-ops-team-roi tasks T08 授权，CHANGE-PLAN-A4-2-v1）后 29 项、A M5 批次 30=A 私有化+POC accept_a5（specs/a-m5-privatization-poc tasks T05 授权，CHANGE-PLAN-A5-PRIV-v1 ③）后 30 项、总装批次 31=一条命令全量验收 accept_final（specs/final-assembly tasks T05 授权，CHANGE-PLAN-FINAL-v1 ①）后 31 项；总数由 scripts/check_doc_numbers.py 机器对账（故意写错即 FAIL）⟧**。

## gate.sh 输出契约

- 逐项打印 `PASS <用例号> <名称>` / `FAIL <用例号> <名称> <原因>`；结尾汇总；任一 FAIL → exit 1。
- 两个扫描脚本（check_labels / check_secrets）只用标准库；目标文件不存在时 PASS 并注明"尚未生成"（切片 1 T00 口径延续）。

## 用例

| # | 用例 | 验证方法（正样本） | 反向验证（必须能红） |
|---|---|---|---|
| 1 | pytest 全量绿 | `pytest tests/ -q` 全过 | 人为注入一个失败断言（临时分支验证后还原）→ FAIL |
| 2 | pytest 无 skip | 收集阶段 skip 数=0 | 临时加 `@pytest.mark.skip` → FAIL |
| 3 | 合成标注覆盖（E2/F-09） | check_labels 扫 widget/看板/导出模板，字面含"合成演示数据"/"非模型判定" | 删掉一处标注 → FAIL |
| 4 | 无 key 落盘（E3） | check_secrets 扫 `sk-`/`api_key=`/私钥头，全仓 0 命中（.venv/缓存除外） | 临时文件写 `api_key=test` → FAIL |
| 5 | 黄金集不入公开仓库（E4） | 公开目录 0 命中黄金集路径/文件名 deny 规则 | 私藏文件复制进公开目录 → FAIL |
| 6 | 场景包不跨产品混装（E6） | 加载器对全部 packs 校验 platform 字段通过 | 把 B 包 platform 改 A → 加载拒 → FAIL |
| 7 | 验收脚本全绿 | 本切片 accept 脚本逐项 PASS，检查数==EXPECTED_CHECKS | 任一检查注入失败 → exit 1 |
| 8 | 依赖锁定 | requirements.lock.txt 与已装依赖 diff=0；无清单外 import（AST 扫描） | 新增未登记 import → FAIL |
| 9 | 无网络出站代码 | 静态扫描 socket/requests/httpx 调用点均在白名单模块 | 白名单外新增出站调用 → FAIL |
| 10 | 控制面哈希（涉及时） | 控制面文件清单哈希与登记一致 | 改控制面任一文件 → FAIL |
| 11 | CI/本地同脚本（契约 §8；E8 管不削弱） | CI workflow 调用同一 gate.sh（grep 取证） | —（结构性检查） |
| 12 | 检查文件防削弱（E8） | tests/gate/阈值文件 git diff 无未批准改动（用户批准标记核对） | 无标记改动 → FAIL |
| 13 | 消费者契约最小形态（§9#6，2026-11-15 用户批复 D3） | A/B 各一假消费者测试跑底座 schema 断言（audit 五例 detail 形状 / 错误包络 / 包 schema / 四级判定顺序），两侧全绿 | 断言任一字段形状改错 → FAIL |
| 14 | eval 回归（G2，T-G2-4） | `scripts/run_eval.py` 重放 data/eval 60 条全过 | 注入坏期望 → FAIL（NEG-14） |
| 15 | 越权套件（G3，T-G3-4） | `tests/pen_test_tenant.py` 15 例全绿=越权 100% 拦截 | 任一越权用例改放行 → FAIL（NEG-15） |
| 16 | observability 验收（B-S3，C03 授权） | `scripts/accept_observability.py` 8/8（含 verify_traces 对账） | 篡改 trace 副本 → 复算红（检查 7） |
| 17 | 网关验收（B-S4） | `scripts/accept_gateway.py` 8/8 | 注入降级失败/归因偏差 → FAIL |
| 18 | 知识管道验收（B-S5，gate 18 授权） | `scripts/accept_knowledge.py` 8/8 | 政策越权可见/废止未零召回 → FAIL |
| 19 | 场景包验收题（B-S7） | 未预置场景只加包+数据跑通，控制面哈希不变 | 哈希漂移/错装混装 → FAIL |
| 20 | 对话验收（B-S6） | `scripts/accept_dialogue.py` 8/8 | 数字核验/安全层先于路由破坏 → FAIL |
| 21 | 办结闭环验收（M3，T11 授权） | `scripts/accept_closure.py` 8/8 ×2 一致 | 状态机穷举/回滚/执行器任一路注入 → FAIL |
| 26 | A 知识管道验收（A M2，specs/a-m2-knowledge tasks T09 授权） | `scripts/accept_factory.py` 9/9（样本 diff=0/解析达标 210 分母/效期双边界/工序级发布态/废止零召回+版本回溯/导入脏数据反题/RBAC 矩阵/跨租户 absence/时钟 grep） | 削弱解析器→达标红/过期卡未滤/脏行入库/datetime 直调 → FAIL 
| 27 | A 问答评测验收（A M3，specs/a-m3-qa-eval tasks T08 授权+CHANGE-PLAN-A3-EVAL-v1） | `scripts/accept_a3_qa.py` 8/8（①A-EVAL60 diff=0 ②runner 60/60×2 一致 ③三指标 ≥95%/≥90% ④反向红削弱 CONF_FLOOR→误拒率红→还原+hash 复位 ⑤飞轮机器判据 ⑥公开集 CWRU ⑦黄金集挂起 ⑧RBAC+judge_lite 零 diff） | 反向=检查④亲测；阈值门 FLOOR=1.01 削弱 runner FAIL |
| 28 | A CPQ 验收（A M4-1，specs/a-m4-1-cpq tasks T10 授权+CHANGE-PLAN-A4-CPQ-v1） | `scripts/accept_a4_cpq.py` 9/9（①种子在位费率卡逐字+manifest 对账 ②历史报价 40 引擎重算误差 0 ③快估两向 ④端到端 metered(quote_issued) ⑤签发红线 403/denied/not_issued/valid ⑥bump 失效+回流验收题 ⑦解释页下钻+HTML 标注 ⑧计量对账误差 0 ⑨RBAC 四向+零 diff） | 取证纪律=verify_traces 置于 runner 清场后（0013 课三）；反向=check ②对拍/D-T06-1 教训 |
| 29 | A 设备工单+报价小组+ROI 验收（A M4-2，specs/a-m4-2-ops-team-roi tasks T08 授权+CHANGE-PLAN-A4-2-v1） | `scripts/accept_a4_2.py` 9/9（①maintenance pack 加载+E6 错装拒载+控制面哈希不变 ②工单状态机穷举+双步办结反题 ③回填治理链+回填前/后检索双态 ④检索处置带引用+无依据拒答转补录 WO- 衔接幂等 ⑤团队交接留痕投影对账（team_handover 恰 3 行五键+trace 投影） ⑥不可绕过人类签发（engineer issue=403+approver 正向） ⑦团队产出 vs 独立 costing 对拍误差 0（team_guard 固化单点）+难档终止如实 ⑧ROI 四指标对账误差 0+截尾单列+知识命中率挂起 ⑨RBAC 越权矩阵+judge_lite/pack/B 消费面零 diff+base v1.3.0） | 取证纪律=verify_traces 置于 runner 清场后（0013 课三）；model 轨=mock 端点机制面（真端点 401 挂起登记）；反向=检查⑦对拍/⑧对账 |
| 30 | A 私有化+POC 验收（A M5，specs/a-m5-privatization-poc tasks T05 授权+CHANGE-PLAN-A5-PRIV-v1 ③） | `scripts/accept_a5.py` 8/8（①install.sh 干跑 mktemp 四步+--dry-run 零写 ②wheelhouse --verify=两次构建 diff=0 清单快照 ③出厂报表 diff=0+checksum 逐件对拍+all_pass ④模板安装→开箱 checklist 四判据全绿 ⑤出网白名单 check_network 全量 ⑥POC RBAC 403+404+422 ⑦部署包文档边界在场（Compose=生产参考） ⑧合成标注四载体） | 反向=干跑目标目录不创建/错模板名 422 零审计行/RBAC denied 逐行；wheelhouse 构建期网络一次=授权豁免（变更单④）；checklist ④只读形态=D-T03-1 审计定性 |
| 31 | 一条命令全量验收（总装，specs/final-assembly specs.md S5/design §1/tasks T05 授权+CHANGE-PLAN-FINAL-v1 ①） | `scripts/accept_final.py` 6/6（①gate 31 全项 rc=0 ×2[内层防递归=ACCEPT_FINAL_INNER 排除 31 自身] ②accept 家族 16 脚本 rc=0 ×2+诚实矩阵行级引用核对内嵌 ③run_eval+run_eval_factory 各连跑 ×2 两次一致 ④verify_traces OK 紧邻最后 runner ⑤seed 重建两次租户库 checksum diff=0[platform.db 排除=salt 随机 by design，D-T01-5] ⑥两次全量捕获 diff=0[除时间戳行+ID/时长归一]） | 时间盒≈31 分钟/调用（D-T01-3 实测登记）；日志留档 /tmp/accept_final/；反向=任一环 FAIL exit 1+首差异行定位（hermetic 桩树 9 判据 tests/test_accept_final.py）；**登记=家族循环抓出 accept_tenant 检查8 期望未随 SEC1 订单级守卫同步=缺陷 F-1（停止条件②，修复批处理）** |
| 22 | 计费验收（B-S10，specs/m4-batch tasks T14 授权） | `scripts/accept_billing.py` 9/9（BE- ID/24h 边界注入/对账误差 0/对账单四态+跨租户 404 逐字节/阶梯计价/防刷/影子期免费/时钟 grep 含 billing） | 同族断言注入失败 → exit 1；同 request 双计量 → UNIQUE 拦截红 |
| 23 | 看板验收（B-S11，specs/m4-batch tasks T14 授权） | `scripts/accept_dashboard.py` 6/6（看板数=重算数 13 列逐项/口径文档带分母+CSAT D4=A/ADR-007 记录命中预设规则/跨租户 absence/首响中位=重算） | 渲染值与重算任一不等 → FAIL |
| 24 | 影子+仿真库+发布闸验收（B-S12，specs/m4-batch tasks T14 授权） | `scripts/accept_shadow.py` 6/6（台账≥50 亲算/影子报告端到端回放 108/零计量零外发 runtime/发布闸快照比对/篡改副本反向红） | 篡改快照副本 → FAIL 差异类别；台账 <50 → FAIL |
| 25 | 文档数字机器对账（AUD-01/D1，specs/m4f1-batch tasks T02 授权） | `scripts/check_doc_numbers.py` 全过（5 真值文件系统推 vs 白名单活文档计数行，输出真值清单） | 白名单活文档写错计数 → FAIL（故意错→FAIL/改回→PASS 双向亲测；计数行全缺 → FAIL 防空转） |

## 完成定义（DoD）

1. 当批适用条目全部 PASS（用例 11 为结构性检查，反向=N/A），且每项的反向验证做过一次并记录输出（现行总数见头部计数演进注记）；
2. gate.sh 在 CI 与本地各跑一遍输出一致；
3. RETURN.md 附逐项输出截图/文本；审计按本清单抽查 ≥5 项（含 3/4/5 三个数据红线项）。
