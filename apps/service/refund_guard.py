r"""退款执行前置守卫+订单号解析（SEC1 T01，specs/sec1-safety-hardening specs.md
S1/S2/design §1；审计 ROUND1/ROUND2 Must 1/Must 2）。

**判定主干零触碰**（0003 铁律/变更单 SEC1 零授权判定层）：本模块=执行器/编排层
机制，在 judged 落盘后、退款执行器调用前由 chat 编排层调用；judge.py 零 diff。
词进包、机制进控制面（solutions/0003）：否定/疑问词表=pack 内 `refund_guard`
键（retail_aftersales.json 承载），本模块只承载匹配机制。

- `parse_order_id(text)`：S2 订单号解析口径（用户 2026-11-21 拍板=解析订单号，
  恒首单语义退役）——`SO-\d+-\d+` 形态首个命中，未命中=None。
- `refund_guard(text, pack)`：否定/疑问词表命中=拒绝执行退款（宁可转人工）；
  词表缺失（machining/maintenance/digital3c 无 refund intent）=零影响放行。
  返回 {"ok", "reason", "keyword"}；reason=refund_guard_hit（词表命中）。

SEC1 I1-EXT（CHANGE-PLAN-SEC1-I1-EXT-v1，用户 2026-11-21 拍板扩范围）：D9 refund
超限预判/订单解析包装/执行器接线/执行段五符号自 routers/chat.py **纯移动**并入本
模块（剪切粘贴逐字零逻辑改动；路由调用点留在 chat.py；_chat_refund_wiring 由
chat.py 回 import 供 tests/test_chat_refund_wiring.py 直调兼容）。判定主干零触碰
口径不变。
"""
import re

from base import clock
from base.orders.refund_executor import REFUND_AUTO_LIMIT_CENTS, execute_refund
from base.workflow.closure import ensure_schema as closure_ensure_schema

from apps.service.deps import AUDIT_PATH

ORDER_ID_RE = re.compile(r"SO-\d+-\d+")


def parse_order_id(text: str):
    r"""S2：文本中首个 `SO-\d+-\d+` 形态订单号；未命中 None（不猜不编造）。"""
    if not isinstance(text, str):
        return None
    m = ORDER_ID_RE.search(text)
    return m.group() if m else None


def refund_guard(text: str, pack: dict) -> dict:
    """S1 ①否定/疑问检测（judged 后执行器前调用）：词表命中=拒绝执行。

    词表=pack["refund_guard"]（缺失/形状非法=空词表→放行，A 侧包零影响）；
    命中返回 {"ok": False, "reason": "refund_guard_hit", "keyword": 命中词}；
    未命中 {"ok": True, "reason": None, "keyword": None}。
    """
    words = pack.get("refund_guard")
    if not isinstance(words, list):
        words = []
    hit = next((k for k in words if isinstance(k, str) and k and k in text),
               None)
    if hit is not None:
        return {"ok": False, "reason": "refund_guard_hit", "keyword": hit}
    return {"ok": True, "reason": None, "keyword": None}


# ============ D9 refund 执行接线段（SEC1 I1-EXT 自 routers/chat.py 纯移动下沉：
# 剪切粘贴逐字零逻辑改动；路由调用点留在 chat.py） ============


def _chat_refund_wiring(db, request_id, tenant_id, order_id, amount_cents,
                        initiator, answer, now, pack):
    """D9 退款执行器接线（specs/m3-supplement specs.md S1；授权链=CHANGE-PLAN-M3-ADJ-v1
    C04 + proposal D1 用户拍板=A）：resolved+intent=refund → execute_refund →
    话术/状态按结果分支（契约 §6 例外一：成功→metered、失败→responded，恰 4 行审计；
    超限不进执行器——零 refund 事件，100% 转人工，FR-B05 口径）。话术=场景包字段
    （行业内容不进控制面，solutions/0001）。返回 (status, answer, refund_detail)，
    refund_detail 非 None 时由调用方补写 trace 主 span（与审计 refund 行同形状同序）。
    """
    closure_ensure_schema(db)  # refunds/disputes 运行期建表（幂等，M3 D4 同口径）
    if amount_cents > REFUND_AUTO_LIMIT_CENTS:
        return "escalated", pack["refund_over_limit_answer"], None
    result = execute_refund(db, request_id, None, order_id, amount_cents, now,
                            audit_path=AUDIT_PATH, initiator=initiator,
                            tenant_id=tenant_id)
    st = result["status"]
    if st == "executed":
        # 成功=登记完成口径（judge/model 渲染答案保留；S2 点名订单的模板改写由
        # 调用方在 rule 替身模式执行——模型模式答案不重写，见 _refund_execute）；
        # refund_detail 与审计 refund 行同形状同序（契约 §6 例外一）——SEC1 S10/
        # 变更单④ 加字段 after_sales_id 双写（审计行=trace span 形状一致）
        return "resolved", answer, {"order_id": order_id,
                                    "amount_cents": amount_cents,
                                    "status": "executed",
                                    "after_sales_id": result["after_sales_id"]}
    if st == "duplicate":
        return "escalated", pack["refund_duplicate_answer"], None
    # failed：refunds=rolled_back（回滚记账）+disputes 入队 → 已转人工核对口径
    return "escalated", pack["refund_fail_answer"], {"order_id": order_id,
                                                     "amount_cents": amount_cents,
                                                     "status": "rolled_back"}


def _refund_answer_for_order(db, PACK: dict, order_id: str,
                             order_status: str = None):
    """S2 点名订单答案渲染（编排层；judge.py 零 diff）：refund 模板字段=解析
    订单行。order_status 缺省查库（T02 执行后回写 refunded——渲染时序=请求时点
    状态由调用方透传，与 judge._render judged 时点语义一致）。模板缺失=None。"""
    template = next((i["answer_template"] for i in PACK["intents"]
                     if i["name"] == "refund"), None)
    if template is None:
        return None
    if order_status is None:
        row = db.execute("SELECT status FROM orders WHERE id=?",
                         (order_id,)).fetchone()
        if row is None:
            return None
        order_status = row[0]
    return (template.replace("{order_id}", order_id)
            .replace("{order_status}", order_status))


# 状态可退校验 denylist（S2"状态可退"种子态语义；"refunded"态由 S3 执行器
# 订单级守卫承载=分层：guard 管种子态、执行器管退款历史——EXECUTION-NOTES §3.2）
REFUND_BLOCKED_ORDER_STATUSES = ("退款中",)


def _refund_over_limit_precheck(db, status: str, intent, answer: str, PACK: dict,
                                text: str = ""):
    """D9 超限预判+S2 订单解析（judged 落盘前；specs/m3-supplement design §2
    "权限上限→超权限"+SEC1 specs.md S2 口径=解析订单号，用户 2026-11-21 拍板）：

    - 未点名订单（文本无 SO-\\d+-\\d+）→ guard_reason=order_not_specified
      （恒首单语义退役——不执行不编造，转人工）；
    - 点名订单不存在（per-tenant 库结构隔离=归属语义；存在性不泄漏包络）→
      guard_reason=order_unresolvable；
    - 点名订单状态不可退（refundng 种子态）→ guard_reason=order_status_not_refundable；
    - 点名订单金额>自动上限=权限上限转人工，judged 行即如实记 escalated+
      escalation_reason=超权限；超限不进执行器（契约 §6：零 refund 事件）；
    - 通过 → refund_order=(order_id, amount_cents) 进执行器。

    guard_reason 非 None 时 refund_order 恒 None（拒绝路径零执行器零计量——
    拒绝裁决在 judged 落盘后由 refund_guard 复核定稿，本预判=解析+超限）。
    返回 (status, answer, refund_order, forced_reason, guard_reason)。"""
    refund_order = None
    forced_reason = None
    guard_reason = None
    if status == "resolved" and intent == "refund":
        order_id = parse_order_id(text)
        if order_id is None:
            # S2：未点名订单=转人工（宁可转人工；不执行不编造）
            return status, answer, None, None, "order_not_specified"
        row = db.execute("SELECT amount_cents, status FROM orders WHERE id=?",
                         (order_id,)).fetchone()
        if row is None:
            # S2：不存在/跨租户（per-tenant 库结构隔离=归属语义）→ 转人工，
            # 存在性不泄漏包络（不编造不区分）
            return status, answer, None, None, "order_unresolvable"
        if row[0] > REFUND_AUTO_LIMIT_CENTS:
            status = "escalated"
            forced_reason = "超权限"
            answer = PACK["refund_over_limit_answer"]
        elif row[1] in REFUND_BLOCKED_ORDER_STATUSES:
            guard_reason = "order_status_not_refundable"
        else:
            # (order_id, amount_cents, order_status@请求时点)——答案渲染与超限
            # 预判同源同时点（judge._render judged 时点语义保持）
            refund_order = (order_id, row[0], row[1])
    return status, answer, refund_order, forced_reason, guard_reason


def _refund_execute(db, trace, request_id, principal, status, answer, refund_order,
                    guard_reason, shadow_on: bool, PACK: dict,
                    answer_from_rule: bool = True):
    """D9 执行段（judged 落盘后——契约 §6 judged→refund 顺序）：影子模式跳过
    执行器（dry-run 只建议不执行=零副作用，specs.md S3 零对外发送口径；判定
    超限预判仍执行——judged 行忠实反映判定链）。判定链路（judge/安全层/路由）
    零改动——本段只消费判定结果。S1 守卫拒绝（guard_reason 非 None）→不调执行器
    +话术改写 refund_guard_answer（诚实：判定认了意图，执行被守卫拦下，账面零
    计费零退款——design §1 定稿）。refund 主 span 与审计 refund 行同形状同序
    （契约 §6 例外一，verify_traces 投影对账）；幂等无 refund 事件（执行器零写）；
    超限已在预判拦截，不会进本段。返回 (status, answer, refund_detail)。"""
    refund_detail = None
    if refund_order is not None:
        if not shadow_on:
            status, answer, refund_detail = _chat_refund_wiring(
                db, request_id, principal.get("tenant_id"), refund_order[0],
                refund_order[1],
                initiator=principal.get("principal_id"), answer=answer,
                now=clock.now(), pack=PACK)
            if refund_detail is not None:
                trace.span("refund", "refund", refund_detail)
        # S2 点名订单答案（仅 rule 替身模式改写——judge._render 的 {order_id}
        # 恒首行，编排层以解析订单重渲染；模型模式答案不重写=模型轨语义不变；
        # 影子 dry-run 同罩——影子答案与正式目标一致；状态=请求时点透传）
        if answer_from_rule and status == "resolved":
            answer = (_refund_answer_for_order(db, PACK, refund_order[0],
                                               refund_order[2]) or answer)
    elif guard_reason is not None and status == "resolved":
        answer = PACK["refund_guard_answer"]
    return status, answer, refund_detail
