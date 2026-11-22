# SIGNOFF — A M5 批次：私有化+POC（Docker 降级口径，A-S8）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。Docker 降级口径=变更单①（用户 2026-11-21 拍板）：零容器交付物，Compose=生产参考。

- **签字**：用户 2026-11-22（AskUserQuestion 拍板："现在签收"；Minor×2 文档账实差签收批顺手对齐；建议区 4 条随签收兑现）
- **审计结论**：**PASS——Critical=0 且 Important=0，签字门槛达成**（specs/a-m5-privatization-poc/AUDIT.md；审计方三轮 gate 伪影如实登记净态串行复跑排除不计发现：PYTHONPATH shim/Python 版本错配/并发写 DB——SEC1 教训③"复现块须引全部 FAIL 行"在审计侧自我践行）
- **出口判据（specs.md S1–S4，审计逐条亲证）**：S1 部署包（install.sh 四步+--dry-run 零写+wheelhouse 75 件 `--verify` sha256 全等+SOURCE_DATE_EPOCH 钉值两次 diff=0+出网零出站+deploy/README 边界节"Compose=生产参考"在场+**零容器交付物 find/grep 亲证=容器化越界 0**）✓；S2 出厂审计报表（六字段/seed 清单 6 段/checksum 15 件逐件对拍/合成标注核对 all_pass/FIXED_TS 两次字节全等/首键"标注"）✓；S3 POC 工作台（两模板幂等+错名 422 零审计+checklist 四判据全绿+越权 403+denied+跨租户 404 逐字节+**poc_installed 恰 1 行=第 13 例形状核验一致**+view 页 200 标注在场）✓；S4 gate 30 与通用（30 项 ALL PASS+计数 29 run+1 内联+G1 清单 30 行+check_doc_numbers 真值 30+计数四处同步[demo 副本]+accept_a5 ×2+全量 pytest 953 passed+eval 家族零回归+grep 三条+judge.py/judge_lite/packs/B 消费面/base 对 sec1-signoff 零 diff+零新依赖+铁律 1–9 逐条 PASS）✓
- **D-T03-1 定性落地（审计）**：checklist ④ 只读形态=spec 内部冲突按 design §3 明文倾向选边+停机问申报三处+只读校验覆盖 CPQ 可跑三必要条件（表在场/费率卡 published/approver 权限）——与 A M2 D-T07-1 先例同构定 **Minor M-2**，FR-A11"开箱可演示"语义成立；M-1（契约 §6 第 13 例未逐例登记）=口径账实差，**签收批顺手对齐**（契约补登记+specs S3 ④文本对齐+"装载含发布 draft"句）
- **证据链**：审计独立取证（env -u PYTHONPATH/NO_PROXY 净态/串行独占；审计方三轮伪影如实登记）+执行侧 RETURN（绝对路径清单节 0014 课一）；git 链 T00→T06（fa68f45）；**demo tag `a-m5-signoff`（本签收原子同轮）**
- **批次定位**：A 侧第五条链路签收达成（2026-11-22）——**A-S8 全出口**：FR-A10 私有化部署包（非容器四件举证+出厂审计报表=平台增量）+FR-A11 POC 工作台（模板安装→开箱可演示机器判据）；F-09/F-12 从占位→实现；Docker 降级口径=轻量私有化卖点一致延伸（OQ-A3）。**下一步=总装派发（前置=A M5+SEC1 双签收 ✓ 达成——specs/final-assembly/ 四件+指令对+CHANGE-PLAN-FINAL-v1 已备，新执行会话粘贴交接指令-final-assembly.md）→审计→签收 tag `demo-exit`=Demo 范围完整出口**；B-S14 窗口；人力项=标注+D10

## 偏差/登记

执行侧 5 条偏差全量见 RETURN §4（D-T01-1 wheelhouse 三轮演进至 sdist 构建期转 wheel+SOURCE_DATE_EPOCH 钉值/D-T03-1 只读形态申报/D-T03-2 装载含发布 draft 蕴含/D-T03-3 冒烟查询词面/D-T05-1 install.sh rc=1 gotcha 修复+T01 证据更正=0010 课复演）+D-T03-4 环境伪影；审计方三轮伪影转录。**M-1/M-2 签收批兑现：契约 §6 第 13 例补登记+specs S3 ④文本对齐+"装载含发布 draft"句补充（本批文档更正，随签收 commit）**。
