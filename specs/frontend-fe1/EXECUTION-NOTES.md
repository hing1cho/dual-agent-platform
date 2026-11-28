# EXECUTION-NOTES — FE1 批次执行留痕

> 合成演示数据 · 规则替身（非模型判定）· 只计量不收费

## T00（2026-11-28）

- 前置复核：demo 工作树净态（git status 干净，HEAD=a166173「MT15 真模型轨复测报告」）；tag `demo-exit`+`protect-tail-signoff` 已在历史（git log 可查）。
- 探针①：读 scripts/check_control_plane.py——仅逐行重算已登记条目，无「未登记文件覆盖校验」→ 新静态资产（console/tour）不入 manifest 不会 FAIL，与 spec/design 预核一致。
- 探针②：读 scripts/check_protected.py PATTERNS——含 `tests/**/*.py`（八类模式），tests/web/ 新测试文件命中覆盖校验 → T07 须登记入 protected_baseline.txt（任务行已授权）。
- 探针③：scripts/control_plane_manifest.txt 现 93 行，含 2 行重复登记：apps/factory/routers/roi.py（第 26/27 行）与 apps/factory/roi.py（第 43/44 行），与 spec 记载一致；去重执行=T01/T03 授权点。
- 同步：spec 四件迁入 demo/specs/frontend-fe1/；指令对迁入 demo/handoffs/；demo/AGENTS.md 订正为与根目录权威版一致+在办段写 FE1 执行中；handoffs/README 索引登记 FE1 两件（流转中）并顺手订正 B-S14 行漏更状态（该切片 2026-11-24 已签收 tag `b-s14-signoff`，索引仍挂"可派发"——纯状态行更正，不改任何历史件内容）。
