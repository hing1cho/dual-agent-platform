# Design — B M2 切片 6 技术设计

> 依赖白名单：**零新增第三方依赖**（模型经既有网关/litellm）。判定铁律：安全层（escalation/block）规则实现且先于一切；四级顺序语义不变。

## 1. 路由器（base/dialogue/router.py）

```python
route(text, db, pack, mode) -> {segment: faq|rag|task, confidence, citations?}
```

- **mode=model**：经网关（fast 档）做三分类判定（prompt 内嵌三段定义+输出约束，judge 口径同 #14 C1 裁定——system prompt+temperature=0）；置信=模型自评+检索分数组合（低置信阈值=常量 0.55，design 内注明 provisional，B-S9 校准）。
- **mode=rule_stand_in**：规则版路由（关键词→faq/rag/task 三段映射，实现写死并测试冻结）——离线模式保留（铁律 9）。
- 低置信 → segment=None → 兜底（fallback 文案）。

## 2. 三段实现

- **段1 FAQ 直答**：`base/knowledge/search.py` 检索 doc_type=faq 的 chunk；直答=chunk 内容引用渲染（escape，B-S5 注入隔离复用）；数字经核验（§3）。
- **段2 RAG 回答**：检索 top-k（政策/通用）→ mode=model 时模型基于片段生成回答（prompt：只许改写片段内容、禁止新增数字）；**数字核验**（§3）失败→降级 fallback；引用（doc_id/version/seq）随答案返回。
- **段3 任务型**：进既有 judge 链路（stand_in_reply——语义零改动）；订单/商品数值回答取自核验服务。

## 3. 合成订单服务（base/orders/service.py）

```python
verify_order(db, order_id) -> {exists, order_id, status, amount_cents} | None
verify_product(db, product_id) -> {exists, product_id, name, price_cents, stock} | None
```

- 纯函数查租户库（open_tenant_db 受控入口）；核验结果集合喂 validate_numbers 的 sources（B-S5 机制扩展，签名加可选参数 sources_extra）。
- main.py 接入：finalize_answer 的 sources 扩展为「核验服务返回 ∪ 渲染模板常量」。

## 4. main.py 接入（chat 判定路径重构点）

- 现流程：安全层（escalation/block）→ judge（关键词意图）→ 网关答案。
- 新流程：安全层（规则，不变）→ **路由器**（S2）→ 段1/段2/段3 → finalize_answer（validate+mask，B-S5 机制不变）。
- 审计/trace：judged 主 span detail 增 `segment` 字段（**加字段**，契约 §6 演进规则允许；不新增 step）；审计 3 行不变式/主 span 投影零改动。

## 5. 评测与阈值

- 路由评测：data/eval 60 条（期望三态已有）跑三段式，准确率≥90%（#9）；mode=rule 对照并报。
- 数字一致率：评测集中数字类回答全量比对核验服务=100%。
- #9 实测值 → RETURN → 计划会话 C04 登记。

## 6. 测试与基线

- tests：test_dialogue_safety（安全层先于路由+模型零参与结构断言）、test_dialogue_router（三段路由/低置信兜底/离线回归/降级链）、test_orders_service（核验纯函数/不存在不编造）。
- T13：gate 用例 20=accept_dialogue；control_plane_manifest += base/dialogue/router.py、base/orders/service.py；protected 重算。

## 7. accept_dialogue.py（EXPECTED_CHECKS=8）

1 离线模式全回归（铁律 9 标注）；2 安全层先于路由（block 文本 model 模式仍拦截，不调模型）；3 FAQ 直答带引用；4 RAG 回答数字全溯源+篡改降级；5 订单不存在不编造；6 低置信兜底不计费；7 路由评测 ≥90%（#9 实测）；8 数字一致率 100%（评测集口径）。执行规则沿用 accept_skeleton §9；连跑两次一致。

## 8. 桩替换路线（诚实矩阵）

| 桩 | 本切片 | 真实化于 |
|---|---|---|
| 三级关键词路由 → 三段式（模型/规则双模） | ✓ | 路由阈值 #9 B-S9 复冻 |
| 数字核验（订单/商品服务化） | ✓ | 生产=真实订单 API（FR-B04 生产抽检口径=设计目标） |
| 多轮上下文/流式 | 未做 | 后续切片 |
| 低置信阈值 | provisional 常量 | B-S9 校准 |
