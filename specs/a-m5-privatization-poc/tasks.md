# Tasks — A M5 批次

> 前置=SEC1 签收 ✓（派发基线 tag 以其 SIGNOFF 为准）+本 spec 用户批准+CHANGE-PLAN-A5-PRIV-v1 批准。每任务一 commit；commit 前 check_protected+check_control_plane。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本=A M5 执行中；前置核验（SEC1 签收 tag/端口净态/git 干净）；影响面 grep 复核（wheelhouse 文档字面量豁免面/check_network 白名单/POC 端点 RBAC 面）落 EXECUTION-NOTES。commit `T00`。

## T01 部署包+wheelhouse（验证步骤）
deploy/install.sh（--target/--dry-run，四步函数化）+scripts/build_wheelhouse.py（两次 diff=0）+deploy/{OFFLINE,README}.md（含 Compose=生产参考边界节）→验证：临时目录干跑亲测+离线安装亲测+wheelhouse 构建亲测（需网络一次，诚实登记）；.gitignore+wheelhouse。commit `T01`。

## T02 出厂报表（TDD）
tests/factory/test_factory_manifest.py（字段齐/seed 汇总/checksum 合成标注核对/两次 diff=0 FIXED_TS/导出标注）→红；scripts/export_factory_manifest.py→绿。commit `T02a/b`。

## T03 POC 工作台 API（TDD）
tests/factory/test_factory_poc.py（两模板安装幂等/错名 422/checklist 四判据/越权 403+denied/跨租户 404/安装审计 1 行）→红；apps/factory/poc.py+routers/poc.py+main 挂载→绿（checklist ④形态歧义=CPQ 冒烟只读化，歧义停机问）。commit `T03a/b`。

## T04 POC HTML 页（验证步骤）
GET /factory/api/poc/view（string.Template+合成标注+checklist 渲染）亲测+check_labels PASS。commit `T04`。

## T05 gate 30+计数同步
scripts/accept_a5.py（EXPECTED_CHECKS=8）+gate.sh run 30+G1 清单 30 行+**计数行四处同步**（CONSTRAINTS/G1/README/AGENTS——checklist 化）+check_doc_numbers 真值=30 双向亲测；诚实矩阵（F-09/F-12 行=A M5 实现+Docker 降级口径边界+FR-A10/11 行）+路线图 A-S8 状态列+总汇 §8 A M5 段。commit `T05`。

## T06 终态回归+RETURN+停止
accept_a5 8/8 ×2+gate 30 ×2+全家族回归（run_eval_factory/run_eval/十一验收）+grep 判据+judge_lite 零 diff+端口净态；install.sh 干跑留档；RETURN.md（Docker 降级口径偏差登记+wheelhouse 网络一次注记）+**停止，交审计**。commit `T06`。
