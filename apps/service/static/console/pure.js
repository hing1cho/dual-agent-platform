/* ServiceAgent 控制台纯函数族（FE1-OPT O3；两侧逐字同构复制，不跨侧 import）
   合成演示数据 · 规则替身（非模型判定）· 只计量不收费
   纪律：零 DOM / 零 fetch / 零 token / 零外链；UMD 双通道（浏览器 window.FE1_PURE + node module.exports）。
   函数体从 FE1 app.js 逐字搬运，口径零改动；O5 新增 statusClass 白名单。 */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.FE1_PURE = api;
})(typeof window !== "undefined" ? window : null, function () {
  "use strict";

  function esc(s) {
    return String(s === null || s === undefined ? "" : s)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function fmtCents(c) { return "¥" + (c / 100).toFixed(2); }

  function parseStatementCsv(text) {
    /* text/csv 三段：以空行分隔 rows / summary / disputes（前端解析，S5） */
    var segs = text.replace(/\r/g, "").split(/\n\s*\n/);
    function parseSeg(s) {
      var lines = s.split("\n").filter(function (l) { return l.trim(); });
      if (!lines.length) return { header: [], rows: [] };
      return { header: lines[0].split(","), rows: lines.slice(1).map(function (l) { return l.split(","); }) };
    }
    return { rows: parseSeg(segs[0] || ""), summary: parseSeg(segs[1] || ""),
             disputes: parseSeg(segs[2] || "") };
  }

  function roiMetricValue(cur) {
    /* ROI 现值三分支（FE1 T06 缺口 3 修复口径，逐字搬运）：
       dict+median_seconds / dict+value null 挂起 / dict 其他 JSON / 纯数 / null */
    if (cur && typeof cur === "object") {
      if (cur.median_seconds !== undefined) return esc(cur.median_seconds) + "s（n=" + esc(cur.n) +
        "，截尾单列=" + esc(cur.censored_n !== undefined ? cur.censored_n : "-") + "）";
      if (cur.value === null || cur.value === undefined) return "挂起（" +
        esc(cur.reason || cur.suspended_reason || "无 estimate") + "）";
      return esc(JSON.stringify(cur));
    }
    if (typeof cur === "number") return String(cur);
    return "n/a（挂起/无数据）";
  }

  var BADGE_WHITELIST = {
    resolved: 1, escalated: 1, unresolved: 1, denied: 1,
    refused: 1, approved: 1, published: 1, draft: 1,
    closed: 1, open: 1, info: 1, warn: 1,
  };
  function statusClass(s) {
    /* O5：class 由白名单映射，杜绝把任意响应字段拼进 class 属性 */
    return BADGE_WHITELIST[s] ? s : "info";
  }

  return { esc: esc, fmtCents: fmtCents, parseStatementCsv: parseStatementCsv,
           roiMetricValue: roiMetricValue, statusClass: statusClass };
});
