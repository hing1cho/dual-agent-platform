"""自动退款执行器（FR-B05，B-S8 T03）：≤100 元真实扣减的 demo 口径实现。

design §2：demo 口径=租户库 refunds 表记账（不接真实支付通道）；失败注入=
测试构造（订单缺失=约束冲突），不引入故障框架。阈值 10000 分（100 元），
超限 100% 转人工（本执行器不写任何表，转人工由调用方进 escalated 通道）。

五路行为（specs.md S3，tests/test_refund_executor.py 穷举；SEC1 T02/S3 扩展
=幂等从 request 级扩为 **request 级 ∧ 订单级** 双重，specs/sec1-safety-hardening
specs.md S3——同订单已有 executed 退款行 → duplicate 零新写，tests/
test_refund_executor_order.py 穷举）：
  executed   —— 金额 ≤10000 分且订单存在：refunds 行 status=executed
                （S3：orders.status 回写 refunded；after_sales_id 缺省=executor
                内建 after_sales 行并绑定——消 chat 路绑定 None）；
  failed     —— 订单缺失（约束冲突）：refunds 行 status=rolled_back（回滚记账）
                + disputes 表入队（话术口径=已转人工核对）；
  disputed   —— open_dispute：已执行退款的争议处置，refunds.status=disputed
                + disputes 入队（design §1 refunds.status 枚举第三值）；
  duplicate  —— 幂等拒绝（防刷），零新写入：①同 request 已有 refunds 行
                （既有语义逐字）②同订单已有 executed 行（SEC1 S3 订单级守卫）；
  over_limit —— 金额 >10000 分：零写操作（100% 转人工）。

审计：执行路径写 1 行 step=refund，detail 形状（design §2 登记，契约 §6 加 step）：
{"order_id", "amount_cents", "status"}。时钟注入：全部时间取注入 now（契约 §3）。
"""
import datetime
import uuid

from base.audit.log import log_step
from base.workflow.closure import iso, ensure_schema as _closure_ensure_schema  # 存储时间串口径单一来源（契约 §3）+ refunds DDL（S3 order_id 列）

REFUND_AUTO_LIMIT_CENTS = 10000  # 平台自动退款上限：100 元（FR-B05，整数分）
DEFAULT_AUDIT_PATH = "logs/audit.jsonl"
REASON_ORDER_MISSING = "order_not_found"  # 约束冲突短原因（不含堆栈/密钥）


def _audit(request_id, tenant_id, after_sales_id, order_id, amount_cents,
           status, now, audit_path=DEFAULT_AUDIT_PATH):
    """step=refund 审计行（design §2 detail 形状逐字；SEC1 S10/变更单④ 加字段：
    tenant_id 行级在场=按租户导出可过滤[审计 Should 11]；detail 增
    after_sales_id=S3 绑定可归因——加字段合规）。"""
    log_step(request_id, tenant_id, None, "refund",
             {"order_id": order_id, "amount_cents": amount_cents,
              "status": status, "after_sales_id": after_sales_id},
             path=audit_path)


def execute_refund(db, request_id: str, after_sales_id: str, order_id: str,
                   amount_cents: int, now: datetime.datetime,
                   audit_path: str = DEFAULT_AUDIT_PATH,
                   initiator: str = None, tenant_id: str = None) -> dict:
    """执行自动退款：返回 {"status": executed|failed|duplicate|over_limit, ...}。

    幂等检查先于金额检查（同 request 重复请求无论金额一律拒绝；S3 订单级守卫
    同前置）；超限零写。initiator（可选，T04）：发起主体 principal_id，落
    refunds.initiator 供审批分离绑定校验（发起主体≠审批主体）；demo 直调缺省
    None=发起不可证（审批层 fail closed 拒绝）。S3：success 路 orders.status
    回写 refunded+after_sales_id 缺省=executor 内建 after_sales 行绑定（显式
    传入=透传绑定，不重复建行）；返回 executed 时附 after_sales_id（加字段）。
    """
    _closure_ensure_schema(db)  # refunds/after_sales DDL（幂等；order_id 列迁移）
    # ④ 幂等拒绝（防刷）：同 request 已入 refunds 表 → 拒绝，零新写
    if db.execute("SELECT 1 FROM refunds WHERE request_id=?",
                  (request_id,)).fetchone():
        return {"status": "duplicate"}
    # ④b 订单级守卫（SEC1 S3）：同订单已有 executed 退款行 → 拒绝，零新写
    #（审计 Must 3：重复退款=两行 executed 的根因修复；rolled_back 不拦重试）
    if db.execute("SELECT 1 FROM refunds WHERE order_id=? AND status='executed'",
                  (order_id,)).fetchone():
        return {"status": "duplicate"}
    # ⑤ 超限：100% 转人工，不进执行器写路径
    if amount_cents > REFUND_AUTO_LIMIT_CENTS:
        return {"status": "over_limit"}
    # 订单存在性=真实扣减前置约束；缺失即失败路（测试构造=引用不存在订单）
    exists = db.execute("SELECT 1 FROM orders WHERE id=?", (order_id,)).fetchone()
    ts = iso(now)
    if exists is None:
        # ②失败回滚 + ③disputed 入队：refunds 行记 rolled_back（回滚记账），
        # disputes 表入队供人工核对（话术口径=已转人工核对，不由本模块渲染）
        dispute_id = f"DSP-{uuid.uuid4().hex[:12]}"
        db.execute("INSERT INTO refunds(request_id, after_sales_id, order_id,"
                   " amount_cents, status, initiator, created_at)"
                   " VALUES(?,?,?,?,?,?,?)",
                   (request_id, after_sales_id, order_id, amount_cents,
                    "rolled_back", initiator, ts))
        db.execute("INSERT INTO disputes(id, request_id, reason, created_at)"
                   " VALUES(?,?,?,?)",
                   (dispute_id, request_id, REASON_ORDER_MISSING, ts))
        db.commit()
        _audit(request_id, tenant_id, None, order_id, amount_cents,
               "rolled_back", now, audit_path)
        return {"status": "failed", "dispute_id": dispute_id}
    # ①成功（S3）：after_sales 绑定——缺省=executor 内建售后单行（未受理初始
    # 态 state NULL，复用 B-S8 after_sales 表）；orders.status 回写 refunded
    #（执行结果查库可证，不只有审计行）
    if after_sales_id is None:
        after_sales_id = f"AS-{uuid.uuid4().hex[:12]}"
        db.execute("INSERT INTO after_sales(id, session_id, order_id, state,"
                   " opened_at, closed_at, refund_cents, synthetic)"
                   " VALUES(?,?,?,NULL,?,NULL,NULL,1)",
                   (after_sales_id, None, order_id, ts))
    db.execute("UPDATE orders SET status='refunded' WHERE id=?", (order_id,))
    db.execute("INSERT INTO refunds(request_id, after_sales_id, order_id,"
               " amount_cents, status, initiator, created_at)"
               " VALUES(?,?,?,?,?,?,?)",
               (request_id, after_sales_id, order_id, amount_cents, "executed",
                initiator, ts))
    db.commit()
    _audit(request_id, tenant_id, after_sales_id, order_id, amount_cents,
           "executed", now, audit_path)
    return {"status": "executed", "after_sales_id": after_sales_id}


def open_dispute(db, request_id: str, reason: str,
                 now: datetime.datetime) -> dict:
    """已执行退款的争议处置（③b）：refunds.status=disputed + disputes 入队。

    仅对 refunds 行存在（任何状态）的 request 生效；无行=KeyError 由调用方处理。
    """
    row = db.execute("SELECT status FROM refunds WHERE request_id=?",
                     (request_id,)).fetchone()
    if row is None:
        raise KeyError(f"退款请求不存在: {request_id!r}")
    dispute_id = f"DSP-{uuid.uuid4().hex[:12]}"
    db.execute("UPDATE refunds SET status='disputed' WHERE request_id=?",
               (request_id,))
    db.execute("INSERT INTO disputes(id, request_id, reason, created_at)"
               " VALUES(?,?,?,?)",
               (dispute_id, request_id, reason, iso(now)))
    db.commit()
    return {"status": "disputed", "dispute_id": dispute_id}
