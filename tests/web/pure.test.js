/* FE1-OPT O3：pure.js 纯函数族（node --test，零新增依赖）。
   取样 B 侧 pure.js（两侧逐字相等由 Python parity 桥接保证）。 */
"use strict";
const test = require("node:test");
const assert = require("node:assert/strict");
const P = require("../../apps/service/static/console/pure.js");

test("esc：四种特殊字符与 null/undefined", () => {
  assert.equal(P.esc('a&b<c>d"e'), "a&amp;b&lt;c&gt;d&quot;e");
  assert.equal(P.esc(null), "");
  assert.equal(P.esc(undefined), "");
  assert.equal(P.esc(0), "0");
});

test("fmtCents：cents 转 ¥ 两位小数", () => {
  assert.equal(P.fmtCents(2249855), "¥22498.55");
  assert.equal(P.fmtCents(0), "¥0.00");
  assert.equal(P.fmtCents(105), "¥1.05");
});

test("parseStatementCsv：空行分三段 + header/rows", () => {
  const csv = "month,amount\n2026-11,100\n\ntotal,amount\nT,100\n\ndate,reason\n2026-11,test\n";
  const seg = P.parseStatementCsv(csv);
  assert.deepEqual(seg.rows, { header: ["month", "amount"], rows: [["2026-11", "100"]] });
  assert.deepEqual(seg.summary, { header: ["total", "amount"], rows: [["T", "100"]] });
  assert.deepEqual(seg.disputes, { header: ["date", "reason"], rows: [["2026-11", "test"]] });
  const empty = P.parseStatementCsv("");
  assert.deepEqual(empty.rows, { header: [], rows: [] });
});

test("roiMetricValue：纯数 / dict 三分支 / null 挂起", () => {
  assert.equal(P.roiMetricValue(42), "42");
  assert.equal(P.roiMetricValue({ median_seconds: 3.2, n: 8, censored_n: 1 }),
               "3.2s（n=8，截尾单列=1）");
  assert.equal(P.roiMetricValue({ value: null, reason: "待 G-A60 标注" }),
               "挂起（待 G-A60 标注）");
  // FE1 原口径=esc(JSON.stringify(cur))，引号 HTML 转义，逐字搬运不改口径
  assert.equal(P.roiMetricValue({ value: 7, label: "x" }), '{&quot;value&quot;:7,&quot;label&quot;:&quot;x&quot;}');
  assert.equal(P.roiMetricValue(null), "n/a（挂起/无数据）");
});

test("statusClass：仅输出白名单 class", () => {
  for (const s of ["resolved", "escalated", "unresolved", "denied", "refused",
                   "approved", "published", "draft", "closed", "open"]) {
    assert.equal(P.statusClass(s), s);
  }
  assert.equal(P.statusClass("<script>"), "info");
  assert.equal(P.statusClass("x y"), "info");
  assert.equal(P.statusClass(null), "info");
});
