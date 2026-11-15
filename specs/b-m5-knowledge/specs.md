# Specs — B M2 切片 5 行为规格（WHEN-THEN）

> 审计第一段逐条核验本文件。判定逻辑零改动贯穿全部条目（judge/四级铁律/场景包不触碰）。

## S1 数据生成器（pack 驱动，附件 D §1/§2）

- WHEN `python3 scripts/gen_data.py`（seed=20261114）
  THEN 每租户生成：商品 20（含 ≥1 个 0 库存、多价位）、订单 50（状态覆盖待发货/已发货/已签收/退款中/已完成）、FAQ 30（售前/售后/物流/政策四类）、政策 5（含拆封不退、超期不退条款）——租户 2 数据差异化非镜像。
- WHEN 既有断言兼容
  THEN 前 3 商品与前 3 订单**逐字等于切片 1 种子**（P-1-001 不锈钢螺栓 M8/1200/500 等，design §2 冻结表）；created_at 固定值不变；synthetic=1 全覆盖；两次运行 diff=0。
- WHEN 生成完成
  THEN `data/synthetic/knowledge_manifest.json` 更新（仅 schema/数量/种子/档位，不含内容答案，可提交）。
  验证：tests/test_gen_data.py（diff=0、计数、前 3 项逐字）+ accept_knowledge 检查 1。

## S2 知识存储与版本链（F-03）

- WHEN admin 导入知识文档（POST /api/knowledge/documents）
  THEN 创建 `KB-<租户号>-<3 位序>` 文档：status=draft、version=1、content_hash=sha256(content)[:16]；**入库即分块并注入模式扫描打标**。
- WHEN admin 提交新版本（PUT，content 变更）
  THEN version+1，旧版本行**保留**（版本链可回溯），文档 content_hash 更新，status 回到 draft（变更须重新发布）。
- WHEN admin 发布（POST /{id}/publish）
  THEN status=published + **同步重建 FTS 索引**（仅当前 published 版本的 chunks 入索引）——政策变更生效延迟=同步完成时间（«5 分钟，验收口径以"同步即时"达成）。
- WHEN admin 废止（POST /{id}/deprecate）
  THEN status=deprecated + 该文档 chunks **即刻移出索引**→ 废止零召回。
- WHEN 非法状态迁移（draft→deprecated 跳过发布 / 同版本重复发布 / 废止后再发布）
  THEN 拒绝（422 E_VALIDATION），状态机穷举测试覆盖。
  验证：tests/test_knowledge.py（纯函数穷举）+ accept_knowledge 检查 2/3。

## S3 检索层（F-03 硬验收）

- WHEN 检索（GET /api/knowledge/search?q=…）
  THEN 返回 top-k（k=5）命中 chunks，每条含 `{doc_id, doc_title, version, seq, text, injection_flag, score}`；**实现按 ADR-004 冻结结论**（trigram / jieba FTS5 / 阶梯②，槽位填入后不得自换）。
- WHEN 文档状态为 draft / deprecated
  THEN **检索零召回**（未发布不可见/废止零召回，行为级测试）。
- WHEN 权限谓词进检索
  THEN status/租户过滤与 FTS MATCH **同一条 SQL 语句**完成（先过滤再检索；禁止先取全量再内存过滤——代码结构断言 + 行为测试双证）；跨租户不可见由 per-tenant DB 结构性保证（复用 open_tenant_db）。
- WHEN 查询无命中
  THEN 200 空列表（非错误）；查询空串/超长 → 422。
  验证：tests/test_knowledge_search.py + accept_knowledge 检查 4/5。

## S4 知识 API 与 RBAC（C02 矩阵加行）

- WHEN `knowledge:manage`（导入/PUT 新版本/publish/deprecate）
  THEN admin ✓；agent/viewer/service ✗ → 403 E_FORBIDDEN+denied 审计。
- WHEN `knowledge:search`
  THEN admin/agent/viewer ✓；service ✗（Agent 不直接检索，回答经 B-S6 管道）。
- WHEN 请求体校验失败（缺 title/type、content 空、doc_type 非枚举、CSV 解析失败）
  THEN 422 E_VALIDATION 包络。
- 切片 2 既有矩阵行（chat:send/dashboard:view/admin:users）**零改动**；test_rbac 参数化穷举扩展至 4 主体 × 5 动作（授权迁移，C02）。
  验证：tests/test_rbac.py 扩展 + tests/test_knowledge_api.py + accept_knowledge 检查 6。

## S5 CSV 批量导入（FR-B02）

- WHEN admin POST /api/knowledge/import-csv（doc_type=faq|policy，content=CSV 文本，stdlib csv 解析）
  THEN 按 CSV 行批量建文档（每行一文档或合并为一文档多条款——以 design §3 冻结格式为准）；行级错误（缺列/空值）逐行报 422 明细，**合法行不受非法行牵连**（部分成功语义，响应含 per-row 结果）。
  验证：tests/test_knowledge_api.py CSV 用例（含脏行混合样本）。

## S6 F-05 输出校验（数值溯源，校验不可旁路）

- WHEN 任一 /api/chat 渲染答案产生
  THEN 经 `base/security/validate.py` 纯函数：答案中每个数值 token（整数/小数/金额）必须存在于本次渲染的来源集合（DB 字段值+模板常量）；**校验失败=该答案被拒绝渲染**（返回 fallback 文案，不静默放行——"校验不可旁路"）。
- WHEN 既有模板正常渲染
  THEN 全部通过（零误伤——既有全部测试/验收不回归）。
  验证：tests/test_output_validation.py（正常/篡改/旁路尝试）+ 既有 accept 全绿。

## S7 F-05 PII 脱敏（自研薄层，C01）

- WHEN 答案渲染管线出口
  THEN `base/security/mask.py` 按中文模式表脱敏：手机号（1[3-9]\d{9}）、身份证（18 位含校验位规则简化版）、银行卡（13–19 位数字，Luhn 可选）、邮箱——替换为 `***`；模式表为模块级常量可配置（登记于 design §4）。
- WHEN 知识内容含 PII
  THEN 入库时同管线打标（`pii_flag`），检索返回带标记；答案渲染时该 chunk 内容经 mask。
  验证：tests/test_security_mask.py（每模式正/负样本各 ≥2）。

## S8 F-05 注入防护（外部内容不作为指令）

- WHEN 知识内容入库
  THEN 注入模式表扫描（base/security/patterns.py：指令覆盖/角色扮演重写/代码执行诱导三类中文模式）→ chunk 标记 `injection_flag`；**标记不阻断入库**（内容仍可检索），但 flag 随引用返回。
- WHEN 检索结果参与任何渲染
  THEN 仅作**引用文本**（转义展示），不进入 judge 意图匹配/不作为控制流输入（结构断言：检索调用点不 import judge）。
- WHEN 对抗回归（附件 D §3"文档内嵌注入句"+M0 injection_cases 知识场景扩展）
  THEN 注入内容经知识链路**零执行语义**（无指令后果、无越权数据出现在答案）——拦截率红线 100%，进 pytest 与 accept_knowledge。
  验证：tests/test_injection_knowledge.py + accept_knowledge 检查 7。

## S9 allowlist 单源化（CHANGE-FIX-C1-CLOSE-v1 C2 落点）

- WHEN accept_gateway 检查 8 执行
  THEN `allowed` 从 `scripts/secrets_scan_allowlist.txt` `[gateway-check8]` 节读取（7 项登记，行为等价——既有篡改反向验证仍红）；扫描逻辑/排除集/MARKERS 零改动；secrets_scan_allowlist.txt 原有节（check_secrets 豁免）语义不变。
  验证：gate 用例 4/17 全绿 + 等价性断言（单源读取值==原内联集合）+ RETURN 取证。

## S10 既有检查迁移与诚实矩阵（不削弱）

- WHEN 切片 1 种子扩为 20/50
  THEN 计数类断言（test_seed 2×3×3→2×20/50/知识种子）与 accept_skeleton 依赖计数项授权迁移，**断言强度只增不减**；首行渲染类断言（SO-1-001/P-1-001 值）不变。
- WHEN 切片完成
  THEN IMPLEMENTATION_STATUS.md：F-03 行"已实现（Demo 薄层）"（版本链/发布态/分块/检索/权限谓词 ✓；边界：无 OCR 解析层/无同义词归一/知识操作未写审计/管理无 UI）；F-05 行"已实现（Demo 最小集）"（数值溯源/PII 薄层/注入标记+引用隔离 ✓；边界：模式表覆盖有限、无模型态防护——真模型注入防护随 B-S6 深化）；FR-B02 行更新；A 产品段不变。
  验证：抽查 ≥5 行（必含 F-03/F-05 与边界行）；gate.sh **18 项**全 PASS。
