# RETURN — A M5 批次：私有化+POC（Docker 降级口径）

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费。
> 授权链=specs/a-m5-privatization-poc/ 四件（proposal/specs/design/tasks）+CHANGE-PLAN-A5-PRIV-v1（①-④）+交接指令-a-m5-privatization-poc.md。
> 执行会话=2026-11-22（排他窗口归本会话）；T00–T06 全部完成；**本文档落盘后停止，交审计**（审计指令-a-m5-privatization-poc.md）。

## 0. 完成的定义对照（交接指令逐项）

| 项 | 结果 | 证据 |
|---|---|---|
| accept_a5 8/8 ×2 | ✓ | 终态轮两跑"共 8 项检查，8 项 PASS（期望 8）/验收结论：全部 PASS"（本 RETURN §2；T06 会话取证） |
| gate 30 ×2 | ✓ | rc=0 ×2，`ALL PASS（30 项用例）`×2，238 PASS 行/0 FAIL 行（/tmp/a5_t06_gate_1.log、/tmp/a5_t06_gate_2.log） |
| 全家族回归零回归 | ✓ | pytest 953 passed / run_eval（B）66 全 PASS / run_eval_factory 60/60 ×2（三指标 100%/100%/0% 与 #19 基线逐值一致）/ accept_skeleton 11/11 / verify_traces OK（紧邻 runner 清场后，0013 课三） |
| install 干跑留档 | ✓ | full rc=0 + dry rc=0 + dry 目标目录零创建（/tmp/a5_t06_install_full.log、/tmp/a5_t06_install_dry.log）；accept_a5 检查①同判据两跑全绿 |
| wheelhouse diff=0 | ✓ | 两次独立构建文件名集合+sha256 全等（75 件纯 wheel 闭包）；`--verify` 离线核验 PASS=清单快照（deploy/wheelhouse_manifest.txt 入库）比对全等 |
| 开箱 checklist 全绿 | ✓ | 模板安装（machining）→GET checklist all_green=true 四判据全绿（accept_a5 检查④+tests/factory/test_factory_poc.py 8/8）——FR-A11"模板安装后 S1/S2 开箱可演示"机器判据达成 |
| 出厂报表核对 | ✓ | reports/factory_manifest_20261114.json：五字段齐/五 manifest 汇总+workorder 派生段/checksum 15 件逐件重算对拍/synthetic_label_check all_pass/FIXED_TS 注入钟两次 diff=0/导出物首键"合成演示数据"标注 |
| RETURN+停止 | ✓ | 本文件；Docker 降级口径偏差登记见 §4；**停止，交审计** |

## 1. 交付物清单（commit 链 ff39fa9→T06）

| commit | 内容 |
|---|---|
| ff39fa9 T00 | spec 四件+指令对+CHANGE-PLAN-A5-PRIV-v1 入 demo+CHANGE-INDEX 权威源整份覆盖（0006 单向）+AGENTS 副本在办段+handoffs README 去重+EXECUTION-NOTES（前置核验+影响面四项+基线 grep 五项） |
| 6ae7da9 T01 | deploy/install.sh（四步函数化+--target/--dry-run 零写）+scripts/build_wheelhouse.py（两次 diff=0+SOURCE_DATE_EPOCH 钉值+sdist 构建期转 wheel+--verify）+deploy/OFFLINE.md+deploy/README.md（边界节=Compose 生产参考）+.gitignore wheelhouse/ |
| 9a90b7c T02a / dc75d7c T02b | 出厂报表测试先行（红=ModuleNotFoundError）→export_factory_manifest.py 绿（6/6；FIXED_TS importlib 单一来源；reports/factory_manifest_*.json gitignore；protected 登记） |
| a7675e1 T03a / 613272c T03b | POC 工作台测试先行（红=7 failed 路由缺位）→poc.py+routers/poc.py+main 挂载绿（8 项判据 7/7 用例+全量 952 passed；manifest/protected 随动重算） |
| de6b6b6 T04 | POC view 页（string.Template+合成标注+checklist 渲染）+view 渲染测试（8/8）+live 亲测 HTTP 200 |
| 8d38f79 T05 | accept_a5.py（8 检查）+gate.sh 用例 30（29 run+1 内联）+G1 清单 30 行+计数四处同步+protected 重算+诚实矩阵 F-09/F-12/FR-A10/A11 行+路线图 A-S8+总汇 §8 行 |
| T06（本 commit） | 终态回归×2 全绿+install 干跑留档+本 RETURN+停止 |

## 2. T06 终态回归证据（净态 NO_PROXY='*'，D-T03-4）

| 检查 | 结果 |
|---|---|
| pytest 全量 | **953 passed** rc=0（8 用例文件新增净增：test_factory_manifest 6+test_factory_poc 8） |
| run_eval_factory ×2 | 60/60 全 PASS ×2（引用正确率 100% n=30/拒答率 100% n=30/误拒率 0%——与 #19 provisional 基线逐值一致=零回归） |
| verify_traces（紧邻 runner） | OK（audit 240 行/trace 60 行/request_id 60 个，主 span 投影==审计序列） |
| run_eval（B） | 66 全 PASS（变更触发台账快照更新=generated_at 时间戳，内容哈希零变化——tracked 生成物随 T06 commit） |
| accept_skeleton（十一验收） | 11/11 PASS |
| accept_a5 ×2 | 8/8 PASS ×2 |
| gate.sh ×2 | rc=0 ×2 / ALL PASS（30 项用例）×2 / 238 PASS 行·0 FAIL 行 |
| install.sh 留档 | full rc=0+dry rc=0+dry 目标目录零创建（§4 D-T05-1 修复后） |
| grep 判据 | ①apps/factory 零 datetime.now ✓ ②apps.service=2 处（docstring 引用非 import=T00 基线既有）✓ ③base 零 apps import ✓ ④judge.py 对 sec1-signoff diff=0 行 ✓ ⑤judge_lite/packs 对 sec1-signoff diff=0 行 ✓ |
| check_deps | pip freeze==lock 79 项一致（零新增） |
| check_protected/check_control_plane/check_network/check_secrets/check_labels/check_doc_numbers/check_health | 全 PASS（121/92/17 白名单/零命中/六目标/真值 30 双向亲测/files_over_400=0） |
| 端口净态 | lsof 8000/8001/8002 零占用 ✓；git 树=tracked 台账快照随 commit，无其他未跟踪残留 |

## 3. wheelhouse 网络一次注记（变更单④ 诚实登记）

- **全批唯一需网络操作=scripts/build_wheelhouse.py 构建模式**（pip download -c lock+sdist 构建期转 wheel 的构建使能件取件）；`--verify`/install.sh/seed/服务/全量 gate 零出站。
- "网络一次"语义=构建操作一次性（离线部署前构建一次）；本批构建会话执行 4 轮（设计演进 D-T01-1 三轮+定稿重跑），每轮=download+转换一次会话——诚实计数，非"项目生命周期字面单次"。
- 构建期网络会话全部发生在 T01 开发窗口；T05/T06 验收面（accept_a5 检查②）只用 `--verify` 离线核验=零网络。

## 4. Docker 降级口径偏差登记（交接指令关键边界）

**Docker 降级口径**（变更单①，用户 2026-11-21 拍板）：零容器交付物 ✓（仓库无 Dockerfile/compose.yaml/任何容器运行时引用——grep 亲证）；install.sh 非容器四步 ✓；Compose=生产参考登记于 deploy/README.md 边界节（"Docker Compose=生产参考（本批未交付容器）"+轻量私有化=非容器单机形态 OQ-A3）与诚实矩阵 F-12 行边界 ✓。**未发生任何容器化"顺手"实现**（停止条件③ 零触发）。

### 偏差与偏差性质逐条（全批 5 条，均留证于 EXECUTION-NOTES）

| ID | 内容 | 处置/定性 |
|---|---|---|
| D-T01-1 | wheelhouse 设计演进三轮：specs 字面命令（sdist 直落）→离线安装失败（jieba 缺构建使能件）→追加 setuptools/wheel 仍失败（PyYAML py≥3.13 硬需 Cython=C 编译器 fragility）→定稿=**sdist 构建期转 wheel+SOURCE_DATE_EPOCH 钉值**（wheelhouse=纯 wheel 闭包，离线安装零构建零编译器）。中途触发停止条件②（两次 diff≠0）→根因对账=zip 成员时间戳取 mtime→钉常量后两跑字节一致亲测→diff=0 PASS。specs 括注"（版本锁定于 lock）"+"两次构建 diff=0"为行为判据（机器判据双绿达成），pip download 命令行形态为示例非判据本体 | 实现满足判据的必要演进；交审计定性 |
| **D-T03-1** | **checklist ④ CPQ 冒烟形态歧义（停止条件④）**：specs.md S3"草稿创建冒烟"vs design §3"接口可达（权限/表存在校验）非真实创建避免污染"。T03 到达该点**已按指令 AskUserQuestion 停机问计划会话**（选项=A 真实创建写库/B 只读校验/C 事务回滚）——**未获回复**。按 0013 课一"超时≠批准"：不视为批准、不追认；**未选择写库方案**（指令明确禁区），按 design §3 明文倾向执行只读形态（表在场+latest_published 费率卡+approver 持 quote:approve 权限层校验；零写库幂等一行可回滚）。checklist detail.form="read_only_reachability" 自曝+测试固化+view 页注记 | **交审计定性（本批最重大偏差，审计请优先核）** |
| D-T03-2 | 模板安装语义=装载+发布 draft 工艺卡（specs S3 未提发布；FR-A11 判据"安装后 S1/S2 开箱可演示"要求 published 态检索命中——种子 draft 检索零命中，不发布则 checklist ③ 必红）。仅发布 draft 行，published/deprecated 不触碰 | FR-A11 判据蕴含；交审计定性 |
| D-T03-3 | checklist ③ 冒烟查询="车削"（种子工艺卡 chunk=工序段分块，"法兰"仅在标题不在 chunk=零命中）——design"预置查询"未指定词面 | 实现细节 |
| D-T05-1 | install.sh 末行 `[ "$DRY_RUN" -eq 1 ] && echo …` 复合命令在完整安装分支返回 1=脚本 rc=1（set -e 下的经典 gotcha）——T05 accept_a5 首跑抓出，修复=显式 exit 0。**T01 绿证据更正**：T01 期完整安装/dry-run 双跑经管道 `| tail` 取证，rc 被遮蔽未直读（当时交付物行为=摘要全打+文件全落，但 rc=1）——0010 课"脚本就绪≠可用"+0008 课"验证绿三要素"教训复演：领域工具 rc 必须直取不可经管道遮蔽；修复后 T06 终态 full rc=0+dry rc=0 直取留档 | 真 bug 修复（修实现非修检查）+证据更正登记 |

### 环境伪影（非偏差）

- D-T03-4：本会话 macOS 系统代理在位（scutil --proxy），SEC1 T11 D9 同款 loopback 伪影——模型轨 5F+1E；NO_PROXY='*' 净态复跑 39/39+全量 952/953 passed 全绿，gateway/模型轨代码零 diff。T06 终态全部取证均在 NO_PROXY='*' 净态执行。

## 5. spec 外自查（越界=零）

- 范围外清单逐项核对：Docker/Compose 任何形态=零交付 ✓；license/激活/多机/K8s=零触碰 ✓；B 侧 POC=零触碰 ✓；CI 真跑=零触碰 ✓；真实租户数据=零 ✓。
- 零 base 变更：base/ 全目录对 sec1-signoff diff=0 行（judge.py/judge_lite.py/packs 含内）亲证；base/__version__ 维持 1.4.0。
- 零新依赖：requirements.txt/lock 零 diff；check_deps 79 项一致。
- check_labels 零触碰（deploy 文档+view 页标注=tests+accept_a5 检查⑧ 承载；TARGETS 扩展=CHANGE-PLAN-FINAL-v1 ④ 总装批授权，本批不动）。

## 6. 给审计的指针（取证序列建议）

1. 先读 EXECUTION-NOTES §0–§5（前置核验/影响面/基线 grep/偏差实录）；
2. accept_a5 8/8 ×2 + gate 30 ×2（本轮日志 /tmp/a5_t06_gate_*.log 可复跑验证）；
3. **D-T03-1 定性**（checklist ④ 只读形态 vs specs S3 字面——设计倾向+超时≠批准边界，参照 M-2/D-T07-1 先例）；
4. wheelhouse：`--verify` 离线复跑+deploy/wheelhouse_manifest.txt 对拍+两次构建 diff=0 判据（构建需网络=授权豁免，非缺陷）；
5. grep 三条+judge.py/judge_lite/packs 对 sec1-signoff 零 diff+check_* 家族全 PASS+零容器交付物 grep。

## 7. 绝对路径清单（0014 课一：本批新增交付物全清单）

| 路径 | 形态 |
|---|---|
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/deploy/install.sh | 非容器安装脚本（四步） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/deploy/README.md | 部署手册（边界节=Compose 生产参考） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/deploy/OFFLINE.md | 离线依赖指引（网络一次注记） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/deploy/wheelhouse_manifest.txt | 清单快照（diff=0 入库证据） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/scripts/build_wheelhouse.py | 构建器（两次 diff=0/--verify） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/scripts/export_factory_manifest.py | 出厂报表导出器 |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/scripts/accept_a5.py | 验收脚本（8 检查） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/apps/factory/poc.py | POC 业务层（安装器+checklist+view 渲染） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/apps/factory/routers/poc.py | POC 路由（3 端点） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests/factory/test_factory_manifest.py | 出厂报表测试（6 用例） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/tests/factory/test_factory_poc.py | POC 工作台测试（8 用例） |
| /Users/zuxing-mac/Desktop/平台方向论证-2026-11-14/demo/specs/a-m5-privatization-poc/{EXECUTION-NOTES,RETURN}.md | 执行侧记录（本文件） |
| 留档（/tmp，会话级） | /tmp/a5_t06_gate_1.log、/tmp/a5_t06_gate_2.log、/tmp/a5_t06_install_full.log、/tmp/a5_t06_install_dry.log |

**停止，交审计。**（审计=handoffs/审计指令-a-m5-privatization-poc.md，输出=论证目录 specs/a-m5-privatization-poc/AUDIT.md）
