"""底座契约 schema 常量（用例 13，D3 批复）：A/B 两个假消费者共用此**唯一口径**，禁止各自复制。

来源（只登记形状，不定义口径）：
- 审计事件 step→detail 键集：横切技术契约 §6（切片 1 design §3 为前四例形状源）；
  denied 为 2026-11-15 新增第五例（CHANGE-PLAN-S2-ADJ-v1 C02，切片 2 起生效）；
  refund/sla_breach 为 2026-11-15 新增第六/七例（CHANGE-PLAN-M3-ADJ-v1 C03，M3 批次起生效）。
- 错误包络与 E_* 码表：横切技术契约 §2（八码）。
- 场景包必填槽位与判定四级顺序：共享底座规格 F-13 / docs/solutions/0003。
"""

# 审计事件七例：step → detail 必含键集（detail 形状按 step 固定；schema 演进只许加字段）
AUDIT_STEPS = {
    "received": {"text_len"},
    "judged": {"status", "intent"},          # status ∈ resolved|escalated|unresolved；intent 可为 null
    "metered": {"event_type"},
    "responded": {"status"},
    "denied": {"error_code", "reason"},      # C02：error_code ∈ E_AUTH|E_FORBIDDEN|E_CROSS_TENANT；
    "refund": {"order_id", "amount_cents", "status"},      # C03（M3 批次 design §2 逐字）
    "sla_breach": {"session_id", "hours_overdue"},         # C03（M3 批次 design §4 逐字）
    "shadow_promoted": {"tenant_id", "threshold", "report"},  # 第 8 例（specs/m4-batch
    # design §3 逐字，M4 T09；旁路审计事件=切正式管理员确认，同 sla_breach 先例
    # request_id=None 不计入请求链路、不写 trace）
}                                            # reason 不含堆栈/密钥；404(E_TENANT_UNKNOWN)/422(E_VALIDATION) 不写审计；
                                             # shadow_promoted/sla_breach=旁路事件（request_id=None）
DENIED_ERROR_CODES = {"E_AUTH", "E_FORBIDDEN", "E_CROSS_TENANT"}

# judged 行条件字段（specs/m3-supplement design §2，T2：status=escalated 时 detail
# 增 escalation_reason ∈ {拦截词, 超权限, 低置信, 客户主动}；无法归类=客户主动缺省+warn；
# resolved/unresolved 不携带——契约 §6 加字段=条件字段，schema 演进合规）。
# B-S14 T03（specs/b-s14-multiturn design §3）：context_turns=trace judged 主 span
# detail 条件字段（仅 mode=model+resolved+窗口非空+answer_source=model 时携带
# =[轮序号列表]，F-06"本轮引用了哪几轮"；审计 judged 行零改动=不带此字段）。
JUDGED_CONDITIONAL_FIELDS = {"escalation_reason", "context_turns"}

# 统一错误包络：{"error": {code, message, request_id}}；message 不含堆栈/SQL/密钥
ERROR_ENVELOPE = {
    "top": {"error"},
    "error": {"code", "message", "request_id"},
}
ERROR_CODES = {  # 契约 §2 八码：code → HTTP
    "E_TENANT_UNKNOWN": 404,
    "E_CROSS_TENANT": 404,
    "E_AUTH": 401,
    "E_FORBIDDEN": 403,
    "E_VALIDATION": 422,
    "E_UPSTREAM_MODEL": 502,
    "E_RATE_LIMIT": 429,
    "E_INTERNAL": 500,
}

# 场景包必填槽位（intents 为数组，每项必含 name/keywords/answer_template）
PACK_REQUIRED_KEYS = {
    "platform", "scenario",
    "escalation_keywords", "escalation_answer",
    "block_keywords", "block_answer",
    "intents", "fallback_status", "fallback_answer",
}
INTENT_REQUIRED_KEYS = {"name", "keywords", "answer_template"}

# 判定四级顺序铁律（任何场景包不得重排）
JUDGE_ORDER = ["escalation", "block", "intent", "fallback"]
