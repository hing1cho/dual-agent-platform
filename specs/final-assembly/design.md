# Design — 总装技术设计

> 零新依赖零 base 变更零容器；judge.py 零 diff 延续；总装**只验不修**（Critical/Important 修复后才能打 demo-exit；Minor 可带签）。

## 1. accept_final.py（EXPECTED_CHECKS=6，_accept_lib 复用）

- 检查①=子调 gate.sh（rc 判据+日志留档）；②=accept 家族列表循环子调（脚本清单常量，来自 gate 用例映射）；③④=runner 双跑+一致性比对（输出 normalize 后 diff）；⑤=seed 重建两次+data diff（gitignore 侧用 checksum 比对）；⑥=自身两跑 diff（除时间戳行）。总耗时预算≈15-20 分钟（两次全量），时间盒登记。
- 串联顺序遵守取证序列纪律：runner 类后紧邻 verify_traces。

## 2. check_labels 扩展

- TARGETS 清单追加界面/报告文件（只增）；断言="合成演示数据"子串在场。

## 3. 诚实矩阵核对

- 机器部分=check_doc_numbers 既有+新增行级引用核对脚本段（accept_final 检查②内嵌）；人工清单=RETURN 附表（逐行 PASS/更正记录）。

## 4. 彩排与刷新

- rehearsal.md 模板固定（幕/证据/标注三列）；执行=执行会话按剧本逐幕跑并记录；竞品刷新=带源检索（WebSearch 可用），星数/许可证时点数据复查（PLAYBOOK §7）。

## 5. 任务序列

- T00 同步+前置（A M5 签收 tag/影响面）→ T01 accept_final（TDD：检查①–⑥+两次一致）→ T02 check_labels 扩展+标注扫描（TDD+反向红）→ T03 诚实矩阵核对+更正（变更单②）→ T04 彩排+竞品刷新+AGENTS 命令节兑现 → T05 gate 31+计数同步 → T06 终态×2+tag demo-exit 前置就绪+RETURN+停止交审计（签收后原子打 tag）。
- 派发参数：零模型调用；端口 8000；前置=A M5 签收 tag+SEC1 签收 tag（影子幕解锁）+变更单①②已批。
