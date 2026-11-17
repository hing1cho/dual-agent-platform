# EXECUTION-NOTES — M4F1 批次执行交接笔记（边执行边维护）

> ⚠️ 合成演示数据 —— 本笔记属 Demo 交付物工作记录，全部数据为合成演示口径。

- T00（2026-11-18）：spec 四件+交接指令对入 demo（specs/m4f1-batch/ 四件+handoffs/交接指令-m4f1-batch.md）；AGENTS 副本阶段段=M4F1 执行中；本档案建档。key 核对：`launchctl getenv MODEL_API_KEY` 导入 shell 后 `${MODEL_API_KEY:+SET}`=SET（非空；长度实测 35 字节，派发注记 36 字节差 1 字符——按"非空即 SET"口径放行，值未打印未落盘）。前置核验：m4-exit tag 在 HEAD（57dbae1）✓、git 干净 ✓、端口 8000/8001/8002 lsof 净态 ✓、gate 24 项基线绿（/tmp/m4f1_gate_baseline.log）。
