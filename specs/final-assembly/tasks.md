# Tasks — 总装批次

> 前置=A M5 签收 ✓+SEC1 签收 ✓（影子幕解锁）+本 spec 批准+CHANGE-PLAN-FINAL-v1 批准。总装**只验不修**：Critical/Important 修复后才能打 demo-exit。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本=总装执行中；前置核验（A M5 tag/SEC1 tag/端口净态/全家族绿基线）；标注扫描目标清单确认落 EXECUTION-NOTES。commit `T00`。

## T01 accept_final 一条命令（TDD）
tests/test_accept_final.py（检查①–⑥串联/任一环 FAIL 定位/两次一致断言/时间戳注入）→红；scripts/accept_final.py→绿（两次全量连跑亲测，时间盒登记）。commit `T01a/b`。

## T02 标注扫描扩展（TDD）
tests/test_labels_coverage.py（清单逐文件在场/故意删一处反向红）→红；check_labels TARGETS 追加→绿。commit `T02a/b`。

## T03 诚实矩阵核对+更正
逐行核对（机器+人工清单）→不一致行措辞更正（变更单②：零口径变更）→核对后零漂移亲测。commit `T03`。

## T04 彩排+竞品刷新+命令节兑现
reports/rehearsal.md 逐幕走查留档（含 SEC1 解除核对）+竞品对标 §3.1 带源刷新+AGENTS 命令节补"一条命令验收"（开工承诺兑现）。commit `T04`。

## T05 gate 31+计数同步
accept_final 入列 gate 31+G1 清单 31 行+计数行四处同步+check_doc_numbers 真值=31 双向亲测。commit `T05`。

## T06 终态+RETURN+停止
accept_final ×2+gate 31 ×2+全家族零回归+grep 判据+端口净态；RETURN.md（核对清单+彩排记录指针）+**停止，交审计**；复审 PASS 后签收=**tag `demo-exit` 原子同轮**。commit `T06`。
