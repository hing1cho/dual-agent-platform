# Design — SEC1 技术设计

> 依赖白名单：**零新增第三方依赖**；base 变更=rbac 硬拒加值+packs schema 加严（v1.4.0，变更单②）；**judge.py 零 diff**（修复全在执行器/编排/校验/loader 层——0003 铁律）。
> 派发基线=A M4-2 签收 tag（其树上执行）；grep 判据（judge.py 零 diff/零 datetime.now/零宿主域 import）全部延续。

## 1. 退款守卫与订单解析（S1/S2；routers/chat.py D9 接线处+executor）

- `refund_guard(text, pack) -> {ok, reason}`（apps/service/refund_guard.py 新模块，纯函数）：否定/疑问词表**进 pack**（retail_aftersales.json 增 `refund_guard` 键：["不要","别","先不","取消","吗","？","?"]——词进包机制进控制面，0003）；命中=拒绝执行。
- 订单解析：`re.findall(r"SO-\d+-\d+", text)` 首个命中→orders 校验（存在+tenant+status 可退）；未命中→转人工。**judge.py 不动**（intent 判定仍是关键词命中 refund——语义=识别意图，执行=guard 决定；判定≠执行边界，切片 1 既有原则）。
- 转人工包络：judged 行照常（resolved(refund intent)）→guard 拒绝后**改道 escalated**？——不行，judged 已落盘。设计：guard 在 **judged 落盘前**（编排层 D9 接线点在 judged 之后执行器之前——M3 补充包 D9 序列=received→judged→refund→metered）。修订：guard 插在 judged 前（判定结果=refund intent 时先跑 guard）→拒绝则 judged 照常（refund intent 属判定）但**status 改写为 escalated+metered 不发生+responded**？——改 judged 结果=判定语义污染。**定稿：guard 在 judged 落盘后、refund 执行器调用前**：拒绝→不调执行器→直接 responded（status 仍 resolved(refund intent) 但 answer=转人工话术+detail.executed=false）→**审计步序=received→judged→responded 恰 3 行（无 refund 无 metered）**——诚实（判定认了意图，执行被守卫拦下，账面零计费零退款）。话术="该请求需人工核对订单信息，已转人工"。expected 变更=refund 用例话术/审计步序（变更单①）。执行期歧义（如 guard 词表边界）停机问。
- executor（S3）：幂等查重加订单级（`SELECT 1 FROM refunds WHERE order_id=? AND status='executed'`）→duplicate；success 路径 UPDATE orders SET status='refunded'+after_sales 绑定（after_sales_id=创建的售后单 id——售后单创建=executor 内联 or handoff？**最小**：refunds.after_sales_id 关联 after_sales 表行（executor 内创建，复用 B-S8 表））。

## 2. rbac/shadow/closure（S4/S5/S6）

- rbac 硬拒元组加 "quote:approve"（v1.4.0 bump；契约测试+test_rbac 穷举+service 白名单若含 quote:approve 则同步移除=双保险，执行期核实）。
- shadow promote：log_step 同事务 `UPDATE tenant_config SET shadow_mode=0 WHERE tenant_id=?`（_platform_conn 单连接内）；accept_shadow 改为：promote 后**断言真实 mode=0**（去手工 UPDATE=检查严格化）；test_shadow 补端点级（promote→chat 无 shadow 标注）。
- closure reopen 归因：billable_events 加 after_sales 归因路径——**不改表**（billable_events 已有 request_id；after_sales↔request 关联=refunds/售后单行内 request_id 或 after_sales_events）→回滚集合=该 after_sales 关联 requests 的 resolution 事件（SQL 改 WHERE request_id IN (归因集)）；recompute exclude 同口径；误差 0 亲测；穷举反题转正测。诚实矩阵措辞更正（变更单③）。

## 3. 域守卫/mask/FTS/对账（S7/S9/S10）

- 域守卫：`deps.require_platform(platform)` 依赖（A=factory，B=service）挂 knowledge/trace/workorder 端点（A M1 chat D-A1 语义推广：错域租户在写前拒→404 E_CROSS_TENANT+denied）；trace 端点同守卫。
- A RAG mask：rag_answer 答出分支出口 `mask_pii(answer)`（base.security.mask 复用，B finalize 同款）——PII 反题入测。
- FTS：`clean_fts_token(t)`（去 `"`/`(``)`/`*` 等 FTS5 语法字符，清洗后空 token 剔除）+`except sqlite3.OperationalError → ValueError`（调用层既有 422 映射）；三处（base/knowledge/search.py+apps/factory/search.py+rag 调用路径）同函数单源。
- statement：`if not os.path.exists(audit_path): return []`（recompute/billing）。
- 审计 tenant：refund_executor/handoff 调用点传 tenant_id（detail 或行级字段=加字段合规，契约 §6 refund 例括注）；export_audit 按 tenant 过滤断言补。
- 导出多包：export_audit/verify_export 的 pack 名从 tenant_config.pack_id 解析（消 "retail_aftersales" 硬编码字面量）。
- golden：tri_state_compare/citation 前置 `predicted.get(cid)` 判缺（missing_predictions 语义=部分缺失进 mismatches，不 KeyError——golden.py+eval_golden.py 同修）。
- JSON 类型：cpq/knowledge/auth 端点写字段前置 isinstance 校验（422 包络）；孤儿 doc=create_document 与 ext 写入包 try/回滚（或先 validate 后写——执行期按最小面定，歧义停机）。
- seed：knowledge 三调用传 `now=FIXED_TS`（create_document/publish/deprecate 签名已支持注入——A M2 时点未传=漏）；test_seed 加 diff=0 严断言。
- quote_signature 覆盖字段扩展（qty/part_no）→**签名值变**→既有 expected 签名相关用例?（签名只入 verify 对比，expected 不存签名值——执行期核实，涉期望走变更单①边界）；latest_published=`ORDER BY published_at DESC, version DESC`（自然排序 sql case 或版本解析函数）。
- 数字溯源词边界：validate_numbers 的数字正则加单位边界（(?:元|天|小时) 前后文）——**仅校验器**；涉 expected 走边界。
- 损坏 PDF：parse_pdf 异常捕获→`{"fields":{},...,"text_layer":False,"error":"corrupt"}`→422（A M2 S2 语义延伸：不抛不猜）。

## 4. CI（S11）

- ci.yml：on push/pr→jobs.test：runs-on ubuntu-latest、python 3.12、步骤如 specs S11；requirements.lock.txt 一致性=漂移红（lock 权威）；check_ci.py 升级：断言 ci.yml 含 venv 创建/lock diff/gate 三步（AST/YAML 解析，非 grep 字面量）+本地模拟 runner（scripts/ci_local_sim.sh? **不加新脚本**——check_ci 内置 --simulate 步骤执行）。GitHub 真跑=范围外登记。
- python 版本口径：契约 ≥3.10；本地 3.15.2 为主，CI 3.12=兼容下限验证（诚实矩阵注记）。

## 5. 任务序列与测试策略

- T00 同步+前置（**派发基线 tag=A M4-2 签收**；影响面 grep 复核：refund 用例逐 ID 清单/grep 硬拒元组/accept_shadow 手工 UPDATE 位置/pen 排除清单）落 EXECUTION-NOTES → T01 退款守卫+订单解析（TDD+expected 变更逐 ID）→ T02 executor 订单守卫+绑定+状态回写（TDD）→ T03 rbac 硬拒+base v1.4（TDD）→ T04 shadow promote 真实化（TDD）→ T05 回滚归因+口径更正（TDD）→ T06 域守卫+渗透扩展（TDD）→ T07 schema 加严+既有包合规（TDD）→ T08 A RAG mask+FTS+statement+审计 tenant+导出多包（TDD）→ T09 golden+JSON 类型+seed FIXED_TS+签名/排序+溯源边界+损坏 PDF（TDD）→ T10 CI 修+check_ci 升级 → T11 终态回归×2+审计探针全转绿复跑+RETURN+停止交审计。
- 派发参数：**派发基线=A M4-2 签收 tag**；key 需求=零（纯规则修复）；端口 8000；零新依赖；变更单①②③已批。
