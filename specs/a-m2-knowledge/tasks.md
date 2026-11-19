# Tasks — A M2 切片

> 前置=A M1 签收 ✓（am1-signoff）+本 spec 用户批准+CHANGE-PLAN-A2-BASE-v1 批准（用户随 spec 拍板）。TDD 红绿留证；每任务一 commit；全量 pytest 每 task 绿后再 commit（0005 规则）。

## T00 同步+前置核验
spec 四件+指令对+变更单入 demo；AGENTS 副本阶段段=A M2 执行中；前置核验（am1-signoff tag/端口净态/git 干净/依赖现状）；断言影响面 grep 复核（proposal 盘点逐项复核+tenant_config/knowledge 表读取者双维度扫描）落 EXECUTION-NOTES。commit `T00`。

## T01 底座 v1.1.0 升级（TDD）
tests/contract/test_base_version.py 同步 1.1.0（红）→ store.py chunks.metadata 列+create_document/create_version 透传（缺省 NULL=B 零影响）+base/__init__ bump+底座冻结记录追加 v1.1 条目→绿（两侧契约测试+全量 pytest 零回归）。变更单=CHANGE-PLAN-A2-BASE-v1（已批）。manifest 两行重算。commit `T01a/b`。

## T02 依赖三项（无 TDD，验证步骤）
requirements.txt 增 pdfplumber/reportlab/openpyxl → .venv 安装 → pip freeze 刷新 lock → check_deps 白名单 ALLOWED_THIRD_PARTY 三项+protected 两行重算 → 验证：check_deps PASS+import 冒烟+全量 pytest。commit `T02`。

## T03 冻结样本集（TDD）
tests/factory/test_factory_samples.py（两次 diff=0/计数 30×7/合成标注在 PDF 文本/manifest 字段）→红；scripts/gen_factory_parse_samples.py（reportlab，seed=20261119，KV10+表格10+图纸10，子串碰撞对抗样本≥1）→绿；data/factory/parse_samples/ 入 git。commit `T03a/b`。

## T04 解析层（TDD）
tests/factory/test_factory_parse.py（分版式字段/sources 溯源/text_layer=False 分支/不猜值/0002 三件套单测）→红；apps/factory/parse.py（pdfplumber）→绿。commit `T04a/b`。

## T05 解析达标+反向红（TDD）
tests/factory/test_factory_parse_acceptance.py（210 字段 ≥90%+分版式 n=70 报告+削弱桩反向红）→红（对未完成解析面自然红）→全量达标绿；阈值登记=阈值基线表 A 解析行（provisional）。commit `T05a/b`。

## T06 行业分块+效期/工序级发布态（TDD）
tests/factory/test_factory_knowledge_ext.py（chunking 工序段切分/metadata 注入/效期双边界时钟注入/published_processes 子集过滤/谓词下推单句断言/跨租户）→红；apps/factory/chunking.py+search.py+factory_knowledge_ext 表→绿。commit `T06a/b`。

## T07 A 知识 API+RBAC（TDD）
tests/factory/test_factory_knowledge_api.py（导入两形态/PDF 解析失败 422 逐字段/版本链/发布带 published_processes/废止/检索引用/越权矩阵 403/denied 审计）→红；apps/factory/routers/knowledge.py（base64 上传形态）→绿。commit `T07a/b`。

## T08 ERP/MES 导入+定时入口（TDD）
tests/factory/test_factory_import.py（CSV/Excel 同口径校验/invalid 零入库/告警报告/dup skipped/dry-run/批量端点 RBAC）→红；scripts/factory_import.py+批量端点→绿；seed.py factory knowledge 系表+最小种子（test_seed 同步）。commit `T08a/b`。

## T09 gate 26+文本同步（TDD）
scripts/accept_factory.py（EXPECTED_CHECKS=9，_accept_lib 复用）+gate.sh run 26+G1 清单第 26 行+白名单 gate 总数行三处同步 26（check_doc_numbers 真值联动）；诚实矩阵（F-03 行 v1.1/A 节 FR-A02/03/09 行+影像人工补录边界+同义词暂空+定时导入形态）+路线图 A-S2 状态列+总汇登记。commit `T09`。

## T10 终态回归+RETURN+停止
gate 26 ALL PASS ×2+run_eval 60/60 ×2+十一验收 11/11+accept_factory 连跑两次+verify_traces+check_health+grep 判据+端口净态；RETURN.md（证据+偏差登记）+**停止，交审计**（用户亲自派发）。commit `T10`。
