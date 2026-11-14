#!/usr/bin/env python3
"""trace ↔ 审计对账（B-S3，specs.md S5 / design §5）。

仅标准库；不 import 仓库业务模块（对账口径与 G3 verify_export 同精神，可脱离
服务进程独立运行）。默认对 logs/audit.jsonl + logs/trace.jsonl，可用 --audit/--trace
指向副本（供篡改反向验证）。

校验（逐 request_id，任一违例输出 `FAIL <request_id> <原因>` 并以非 0 退出）：
  1. 两侧 request_id 集合相等（多/少/重复行均报）；
  2. 主 span 投影 step 序列 == 审计 step 序列（契约 §6 C02 对账不变式）；
  3. trace 行级字段齐全（C02 形状：ts/request_id/tenant_id/session_id/answer_source/spans）；
  4. spans 顺序规则（received 首、末端恰其一、子 span 宿主 step 正确）。
json 解析失败=红。全过输出 OK 摘要并 exit 0。
"""
import argparse
import json
import os
import sys

ROW_KEYS = {"ts", "request_id", "tenant_id", "session_id", "answer_source", "spans"}
SPAN_KEYS = {"step", "name", "ts", "detail", "status"}
STATUSES = {"ok", "denied", "degraded"}
TERMINALS = {"metered", "responded", "denied"}


def load_jsonl(path: str, fails: list) -> list:
    """读 jsonl；文件不存在或行解析失败记 FAIL（`-` 作 request_id 占位）。"""
    rows = []
    if not os.path.exists(path):
        fails.append("FAIL - 文件不存在: %s" % path)
        return rows
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except ValueError:
                fails.append("FAIL - 第 %d 行 JSON 解析失败: %s" % (n, path))
    return rows


def is_child(span: dict) -> bool:
    """子 span：name 含 ':'（judge:*/gateway:*）。"""
    return ":" in span.get("name", "")


def check_row(rid: str, row: dict, fails: list) -> None:
    """行级字段齐全（C02 形状）+ spans 形状与顺序规则。"""
    if not isinstance(row, dict):
        fails.append("FAIL %s trace 行不是 JSON 对象" % rid)
        return
    missing = ROW_KEYS - set(row.keys())
    if missing:
        fails.append("FAIL %s trace 行缺字段: %s" % (rid, ",".join(sorted(missing))))
        return
    spans = row["spans"]
    if not isinstance(spans, list) or not spans:
        fails.append("FAIL %s spans 非法（须为非空数组）" % rid)
        return

    for i, sp in enumerate(spans):
        if not isinstance(sp, dict) or set(sp.keys()) != SPAN_KEYS:
            fails.append("FAIL %s 第 %d 个 span 形状违例（须含 %s）"
                         % (rid, i, ",".join(sorted(SPAN_KEYS))))
            return
        if sp["status"] not in STATUSES:
            fails.append("FAIL %s 第 %d 个 span status 非法: %r" % (rid, i, sp["status"]))
            return
        if not isinstance(sp["detail"], dict):
            fails.append("FAIL %s 第 %d 个 span detail 非 JSON 对象" % (rid, i))
            return

    mains = [sp for sp in spans if not is_child(sp)]
    if not mains:
        fails.append("FAIL %s 无主 span" % rid)
        return
    # 主 span name 与 step 同名
    for sp in mains:
        if sp["name"] != sp["step"]:
            fails.append("FAIL %s 主 span name 与 step 不同名: %r/%r"
                         % (rid, sp["name"], sp["step"]))
            return
    # 首个 span：received 主 span（denied 路径=单 denied 主 span）
    if not (spans[0]["name"] == "received"
            or (len(spans) == 1 and spans[0]["name"] == "denied")):
        fails.append("FAIL %s 首个 span 非法（应为主 span received，或 denied 单主 span）" % rid)
        return
    # 末端主 span 恰其一：最后一个主 span ∈ {metered, responded, denied}，且为末位 span
    last_main = mains[-1]
    if last_main["step"] not in TERMINALS:
        fails.append("FAIL %s 末端主 span 非法: %r（应 metered/responded/denied 恰其一）"
                     % (rid, last_main["step"]))
        return
    if spans[-1] is not last_main:
        fails.append("FAIL %s 末端主 span 后仍有 span（末端必须是最后一个 span）" % rid)
        return
    # 子 span 宿主 step 正确：子 span 的 step == 其后最近主 span 的 step
    for i, sp in enumerate(spans):
        if not is_child(sp):
            continue
        host = next((m for m in spans[i + 1:] if not is_child(m)), None)
        if host is None or host["step"] != sp["step"]:
            fails.append("FAIL %s 第 %d 个子 span 宿主 step 错误: %r（宿主缺失或不匹配）"
                         % (rid, i, sp["step"]))
            return


def main() -> int:
    parser = argparse.ArgumentParser(description="trace ↔ 审计对账（C02 不变式）")
    parser.add_argument("--audit", default=os.path.join("logs", "audit.jsonl"))
    parser.add_argument("--trace", default=os.path.join("logs", "trace.jsonl"))
    args = parser.parse_args()

    fails = []
    audit_rows = load_jsonl(args.audit, fails)
    trace_rows = load_jsonl(args.trace, fails)

    # 审计侧按 request_id 归并 step 序列（trust=审计为对账基准）
    audit_steps = {}
    for row in audit_rows:
        rid = row.get("request_id") if isinstance(row, dict) else None
        if not isinstance(rid, str):
            fails.append("FAIL - 审计行缺 request_id: %r" % (row,))
            continue
        audit_steps.setdefault(rid, []).append(row.get("step"))

    # trace 侧按 request_id 归并行（重复行=违例）
    trace_by_rid = {}
    for row in trace_rows:
        rid = row.get("request_id") if isinstance(row, dict) else None
        if not isinstance(rid, str):
            fails.append("FAIL - trace 行缺 request_id: %r" % (row,))
            continue
        trace_by_rid.setdefault(rid, []).append(row)

    # 1. 两侧 request_id 集合相等（多/少/重复行均报）
    for rid in sorted(set(audit_steps) - set(trace_by_rid)):
        fails.append("FAIL %s trace 缺行（审计有该 request_id）" % rid)
    for rid in sorted(set(trace_by_rid) - set(audit_steps)):
        fails.append("FAIL %s trace 多行（审计无该 request_id）" % rid)
    for rid, rows in sorted(trace_by_rid.items()):
        if rid not in audit_steps:
            continue  # 集合外 rid 已在上一步报 FAIL，不进入深度校验
        if len(rows) > 1:
            fails.append("FAIL %s trace 重复行 %d 行（应恰 1 行）" % (rid, len(rows)))
            continue
        if len(rows) != 1:
            continue
        # 3/4. 行级字段 + spans 形状与顺序
        check_row(rid, rows[0], fails)
        # 2. 主 span 投影 step 序列 == 审计 step 序列
        row = rows[0]
        if isinstance(row, dict) and isinstance(row.get("spans"), list):
            projection = [sp.get("step") for sp in row["spans"]
                          if isinstance(sp, dict) and not is_child(sp)]
            if projection != audit_steps[rid]:
                fails.append("FAIL %s 主 span 投影 %r != 审计序列 %r"
                             % (rid, projection, audit_steps[rid]))

    for line in fails:
        print(line)
    if fails:
        print("对账结论：FAIL（%d 项违例）" % len(fails))
        return 1
    print("对账结论：OK（audit %d 行 / trace %d 行 / request_id %d 个，"
          "主 span 投影与审计序列逐元素相等）" % (len(audit_rows), len(trace_rows),
                                            len(audit_steps)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
