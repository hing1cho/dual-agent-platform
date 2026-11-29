/* FactoryAgent 控制台 app.js（FE1 T03 骨架基座；T04 五功能区扩展）——同构复制 B 侧不跨侧共享
   合成演示数据 · 规则替身（非模型判定）· 只计量不收费
   纪律：零外链/零 CDN；token 只存 JS 内存（不落 localStorage/cookie）；
   RBAC 只做可见性（矩阵真值=base/tenants/rbac.py ROLE_MATRIX 副本，
   tests/web 断言一致性）——隐藏≠防线，后端照旧拦截。 */
"use strict";

/* ===== role→动作矩阵副本（与 base/tenants/rbac.py ROLE_MATRIX 逐字一致；
   断言一致性测试=tests/web/test_console_auth_flow.py；svc 三动作机制级硬拒
   由后端 authorize 机制保证，此处 service 主体按登录响应 actions[] 渲染）==== */
var ROLE_MATRIX = {
  admin: ["chat:send", "dashboard:view", "admin:users",
          "knowledge:manage", "knowledge:search", "admin:approve",
          "shadow:promote", "labels:write",
          "workorder:manage"],
  agent: ["chat:send", "dashboard:view", "knowledge:search",
          "labels:write"],
  viewer: ["dashboard:view", "knowledge:search"],
  knowledge_engineer: ["knowledge:manage", "knowledge:search",
                       "chat:send", "dashboard:view",
                       "quote:write",
                       "workorder:manage"],
  approver: ["chat:send", "dashboard:view",
             "quote:approve"],
};

/* ===== 演示账号（凭据为合成演示值，生产禁用；来源=data/synthetic/seed.py）==== */
var DEMO_ACCOUNTS = {
  admin_f1: { password: "Admin-Demo-2026", service: false },
  knowledge_engineer_1: { password: "KE-Demo-2026", service: false },
  approver_1: { password: "AP-Demo-2026", service: false },
  knowledge_engineer_2: { password: "KE2-Demo-2026", service: false },
  approver_2: { password: "AP2-Demo-2026", service: false },
};

/* ===== 状态（只存 JS 内存；刷新即回登录=演示可接受）==== */
var state = { token: null, username: null, role: null, actions: null, principalType: null };

function hasAction(action) {
  if (state.principalType === "service") {
    // 机制级硬拒三动作仅 user 角色行（rbac.py authorize：svc 白名单误配也拒绝）
    if (["admin:approve", "shadow:promote", "quote:approve"].indexOf(action) >= 0) return false;
    return (state.actions || []).indexOf(action) >= 0;
  }
  return ROLE_MATRIX[state.role] ? ROLE_MATRIX[state.role].indexOf(action) >= 0 : false;
}

/* ===== API 客户端：统一错误包络 {error:{code,message,request_id}}（契约 §2）==== */
function api(path, opts) {
  opts = opts || {};
  var headers = { "Content-Type": "application/json" };
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  return fetch(path, {
    method: opts.method || "GET",
    headers: headers,
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  }).then(function (res) {
    return res.json().catch(function () { return {}; }).then(function (data) {
      if (res.status === 401) {  // 401 自动清 token 回登录视图（S3）
        clearSession();
        showLogin("登录已失效，请重新登录");
        throw { handled: true };
      }
      if (res.status === 403) {
        var err = (data && data.error) || {};
        showMsg("E_FORBIDDEN 无权操作（request_id=" + (err.request_id || "-") + "）", "error");
        throw { handled: true, code: err.code };
      }
      if (res.status === 429) {
        var err2 = (data && data.error) || {};
        showMsg("限流（E_RATE_LIMIT）：" + (err2.message || "请求过于频繁，请稍后再试") +
                "（request_id=" + (err2.request_id || "-") + "）", "error");
        throw { handled: true, code: "E_RATE_LIMIT" };
      }
      if (!res.ok) {
        var err3 = (data && data.error) || {};
        throw { code: err3.code || "E_INTERNAL", message: err3.message || ("HTTP " + res.status),
                requestId: err3.request_id || "-", status: res.status };
      }
      return data;
    });
  });
}

function errText(e) {
  if (e && e.handled) return null;
  if (e && e.code) return e.code + "：" + (e.message || "") + "（request_id=" + (e.requestId || "-") + "）";
  return String(e);
}

/* ===== 提示区 ===== */
function showMsg(text, cls) {
  var area = document.getElementById("msg-area");
  area.className = cls || "";
  area.textContent = text;
  area.classList.remove("hidden");
  clearTimeout(showMsg._t);
  showMsg._t = setTimeout(function () { area.classList.add("hidden"); }, 8000);
}

/* ===== 登录/登出（S3）==== */
function showLogin(errText_) {
  state = { token: null, username: null, role: null, actions: null, principalType: null };
  document.getElementById("view-app").classList.add("hidden");
  document.getElementById("view-login").classList.remove("hidden");
  document.getElementById("logout-btn").classList.add("hidden");
  document.getElementById("who").textContent = "";
  var el = document.getElementById("login-error");
  if (errText_) { el.textContent = errText_; el.classList.remove("hidden"); }
  else { el.classList.add("hidden"); }
}

function clearSession() { state = { token: null, username: null, role: null, actions: null, principalType: null }; }

function doLogin() {
  var sel = document.getElementById("login-user");
  var username = sel.value;
  var password = document.getElementById("login-password").value;
  if (!username || !password) { showLogin("请选择演示账号并输入密码"); return; }
  var body = { username: username, password: password };  // A 侧登录无 service 分支（S3）
  fetch("/factory/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" },
                             body: JSON.stringify(body) })
    .then(function (r) { return r.json().then(function (d) { return { status: r.status, d: d }; }); })
    .then(function (res) {
      if (res.status !== 200) {
        var err = res.d && res.d.error || {};
        showLogin("登录失败：" + (err.code || res.status) + " " + (err.message || ""));
        return;
      }
      state.token = res.d.token;
      state.principalType = res.d.principal_type || "user";
      state.username = res.d.username || username;
      state.role = res.d.role || null;
      state.actions = res.d.actions || null;
      enterApp();
    })
    .catch(function (e) { showLogin("登录失败：" + errText(e)); });
}

function doLogout() {
  if (state.token) {
    fetch("/factory/api/auth/logout", { method: "POST", headers: { "Authorization": "Bearer " + state.token } });
  }
  showLogin();
}

function enterApp() {
  document.getElementById("view-login").classList.add("hidden");
  document.getElementById("view-app").classList.remove("hidden");
  document.getElementById("logout-btn").classList.remove("hidden");
  document.getElementById("who").textContent =
    state.username + "（" + (state.principalType === "service" ? "服务账号" : state.role) + "）";
  applyVisibility();
  route();
}

/* ===== RBAC 可见性（仅可见性；不发明第二套权限判定，S4）==== */
function applyVisibility() {
  document.querySelectorAll("#main-nav a[data-need]").forEach(function (a) {
    a.classList.toggle("hidden", !hasAction(a.getAttribute("data-need")));
  });
}

/* ===== hash 路由 ===== */
var ZONES = ["chat", "knowledge", "cpq", "workorder", "roi"];

function route() {
  if (!state.token) return;
  var name = (location.hash || "#/chat").replace(/^#\//, "") || "chat";
  if (ZONES.indexOf(name) < 0) name = "chat";
  // O1：可见性真值唯一来自导航 data-need（与 rbac.py ROLE_MATRIX 一致），不另设硬编码表
  var navNeed = {};
  document.querySelectorAll("#main-nav a[data-nav][data-need]").forEach(function (a) {
    navNeed[a.getAttribute("data-nav")] = a.getAttribute("data-need");
  });
  if (navNeed[name] && !hasAction(navNeed[name])) name = "chat"; // 不可见导航直达兜底（S4）
  ZONES.forEach(function (z) {
    document.getElementById("zone-" + z).classList.toggle("hidden", z !== name);
  });
  document.querySelectorAll("#main-nav a").forEach(function (a) {
    a.classList.toggle("active", a.getAttribute("data-nav") === name);
  });
  var renderFn = window.ZONE_RENDER && window.ZONE_RENDER[name];
  if (renderFn) renderFn();
}

/* ===== 事件接线 ===== */
document.getElementById("login-btn").addEventListener("click", doLogin);
document.getElementById("login-password").addEventListener("keydown", function (e) {
  if (e.key === "Enter") doLogin();
});
document.getElementById("login-user").addEventListener("change", function () {
  var acct = DEMO_ACCOUNTS[this.value];
  document.getElementById("login-password").value = acct ? acct.password : "";
});
document.getElementById("logout-btn").addEventListener("click", doLogout);
window.addEventListener("hashchange", route);


/* ================= FE1 T04：A 侧五功能区 =================
   字段以 routers 源码为准逐端点抄录（design §3 纪律）；citations/refused/ticket_id
   =条件字段（仅 RAG 路径携带——缺键不显示引用区，S6）；A 侧无数字溯源响应字段
   （该机制为 B 侧实现）——不虚构渲染。 */

function esc(s) {
  return String(s === null || s === undefined ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function fmtCents(c) { return "¥" + (c / 100).toFixed(2); }

/* ===== 工厂问答（citations 条件字段）==== */
var chatTurns = [];

function renderChatMessages() {
  var el = document.getElementById("chat-messages");
  if (!chatTurns.length) {
    el.innerHTML = '<div class="empty">暂无问答（空态）。RAG 答出路径需先发布知识文档——见知识管道区发布或 POC 一键装载 machining 模板。</div>';
    return;
  }
  var html = "";
  chatTurns.forEach(function (t) {
    html += '<div class="card"><b>问：</b>' + esc(t.text) + "<br><b>答：</b>" + esc(t.answer || "") +
      ' <span class="badge ' + esc(t.status) + '">' + esc(t.status) + "</span>" +
      ' <span class="badge info">mode=' + esc(t.mode || "-") + "</span>";
    if ("citations" in t) {  // 条件字段：仅 RAG 路径携带，缺键不显示引用区
      html += '<div class="citations">' + (t.citations && t.citations.length
        ? "引用：" + t.citations.map(function (c) { return esc(c.doc_id + "@" + c.version); }).join("；")
        : "无引用") + "</div>";
    }
    if (t.refused === true) {
      html += '<div class="citations">已拒答（不给假数）；补录工单 <b>' + esc(t.ticket_id) +
        '</b> 已建立（补录→发布后 retest 闭环见下方）。</div>';
    }
    html += '<div class="citations">request_id=' + esc(t.request_id) +
      ' <a href="#/chat" class="trace-link" data-rid="' + esc(t.request_id) + '">查看 trace</a>' +
      (t.synthetic ? ' <span class="hint">合成演示数据</span>' : "") + "</div></div>";
  });
  el.innerHTML = html;
  el.querySelectorAll(".trace-link").forEach(function (a) {
    a.addEventListener("click", function () {
      document.getElementById("trace-rid").value = a.getAttribute("data-rid");
      loadTrace("trace-panel", a.getAttribute("data-rid"));
    });
  });
}

function sendChat() {
  var text = document.getElementById("chat-text").value.trim();
  if (!text) { showMsg("请输入问题"); return; }
  var body = { text: text };
  var sid = document.getElementById("chat-session").value.trim();
  if (sid) body.session_id = sid;
  api("/factory/api/chat", { method: "POST", body: body }).then(function (resp) {
    document.getElementById("chat-session").value = resp.session_id || sid;
    chatTurns.push({
      text: text, answer: resp.answer, status: resp.status, mode: resp.mode,
      citations: resp.citations, refused: resp.refused, ticket_id: resp.ticket_id,
      synthetic: resp.synthetic, request_id: resp.request_id,
    });
    renderChatMessages();
    document.getElementById("notice-mode").textContent =
      resp.mode === "model" ? "真模型判定" : "规则替身（非模型判定）";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== Trace 时间线（A 侧 /factory/api/trace/{rid}）==== */
function renderTrace(panelId, row) {
  var panel = document.getElementById(panelId);
  if (!row || !row.spans || !row.spans.length) {
    panel.innerHTML = '<div class="empty">未找到该 request_id 的 trace（或无 spans）</div>';
    return;
  }
  var html = "<table><tr><th>#</th><th>step</th><th>name</th><th>status</th></tr>";
  row.spans.forEach(function (sp, i) {
    var st = sp.status || "";
    html += "<tr><td>" + (i + 1) + "</td><td>" + esc(sp.step || "") + "</td><td>" +
      esc(sp.name || "") + '</td><td><span class="' + (st === "denied" || st === "error" ? "badge denied" : "badge info") +
      '">' + esc(st) + "</span></td></tr>";
  });
  panel.innerHTML = html + "</table>";
}

function loadTrace(panelId, rid) {
  if (!rid) { showMsg("请输入 request_id"); return; }
  api("/factory/api/trace/" + encodeURIComponent(rid)).then(function (row) {
    renderTrace(panelId, row);
  }).catch(function (e) {
    var t = errText(e); if (t) document.getElementById(panelId).innerHTML = '<div class="empty">' + esc(t) + "</div>";
  });
}

/* ===== 知识管道 ===== */
function aKbSearch() {
  var q = document.getElementById("kb-search-q").value.trim();
  if (!q) { showMsg("查询词必选（A 侧无文档列表端点，列表以 search 驱动）"); return; }
  api("/factory/api/knowledge/search?q=" + encodeURIComponent(q)).then(function (d) {
    var el = document.getElementById("kb-search-results");
    if (!d.results || !d.results.length) {
      el.innerHTML = '<div class="empty">无命中（空态：published 知识 0 条为开箱态——先发布或 POC 一键装载 machining 模板）</div>';
      return;
    }
    var html = "<table><tr><th>doc_id</th><th>标题</th><th>版本</th><th>片段</th><th>score</th></tr>";
    d.results.forEach(function (r) {
      html += "<tr><td>" + esc(r.doc_id) + "</td><td>" + esc(r.doc_title) + "</td><td>" +
        esc(r.version) + "</td><td>" + esc(r.text) + "</td><td>" + esc(r.score) + "</td></tr>";
    });
    el.innerHTML = html + "</table>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function aKbCreate() {
  var body = { title: document.getElementById("kb-new-title").value.trim(),
               content: document.getElementById("kb-new-content").value };
  try { body.fields = JSON.parse(document.getElementById("kb-new-fields").value); }
  catch (e) { showMsg("fields 必须为合法 JSON（必含「工序路线」）"); return; }
  api("/factory/api/knowledge/documents", { method: "POST", body: body }).then(function (d) {
    showMsg("已创建 " + d.id + "（draft v" + d.version + "），发布后可检索（request_id=" + d.request_id + "）", "ok");
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function aKbUpload() {
  var body = { title: document.getElementById("kb-up-title").value.trim(),
               content_b64: document.getElementById("kb-up-b64").value.trim() };
  if (!body.title || !body.content_b64) { showMsg("title 与 content_b64 必填"); return; }
  api("/factory/api/knowledge/documents", { method: "POST", body: body }).then(function (d) {
    var rep = document.getElementById("kb-up-report");
    var miss = d.missing_fields || [];
    rep.innerHTML = miss.length
      ? '<div class="empty">入库成功但缺字段：' + miss.map(esc).join("、") + "（解析报告）</div>"
      : '<span class="badge resolved">解析成功</span> parsed_fields：' + esc(JSON.stringify(d.parsed_fields || {}));
  }).catch(function (e) {
    var rep = document.getElementById("kb-up-report");
    if (e.code === "E_VALIDATION" && e.message) {
      rep.innerHTML = '<div class="empty">422 逐字段报告：' + esc(e.message) + "</div>";
    } else { var t = errText(e); if (t) rep.innerHTML = '<div class="empty">' + esc(t) + "</div>"; }
  });
}

function aKbTransition(op) {
  var id = document.getElementById("kb-pub-id").value.trim();
  if (!id) { showMsg("请填 doc_id"); return; }
  var body = {};
  if (op === "publish") {
    var procs = document.getElementById("kb-pub-procs").value.trim();
    if (procs) body.published_processes = procs.split(/[,，]/).map(function (s) { return s.trim(); }).filter(Boolean);
  }
  api("/factory/api/knowledge/documents/" + encodeURIComponent(id) + "/" + op,
      { method: "POST", body: body }).then(function (d) {
    showMsg("已" + (op === "publish" ? "发布" : "下线") + " " + id +
            (body.published_processes ? "（工序白名单：" + body.published_processes.join("/") + "）" : "") +
            " → " + (d.status || "ok"), "ok");
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function aKbImportBatch() {
  var rowsRaw = document.getElementById("kb-batch-rows").value.trim();
  if (!rowsRaw) { showMsg("rows 必选（JSON 行对象列表）"); return; }
  var rows;
  try { rows = JSON.parse(rowsRaw); } catch (e) { showMsg("rows 必须为合法 JSON 数组"); return; }
  var body = { rows: rows };
  if (document.getElementById("kb-batch-dry").checked) body.dry_run = true;
  api("/factory/api/knowledge/import-batch", { method: "POST", body: body }).then(function (d) {
    var rep = document.getElementById("kb-batch-report");
    rep.innerHTML = "<pre>" + esc(JSON.stringify(d.report, null, 2)) + "</pre>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* 补录工单（数据飞轮：retest=唯一关闭出口） */
function renderReplenish(tickets) {
  var el = document.getElementById("replenish-list");
  if (!tickets || !tickets.length) {
    el.innerHTML = '<div class="empty">补录工单 0（空态：拒答时现场建立——问答区触发零命中即建 WO- 工单）</div>';
    return;
  }
  var html = "<table><tr><th>ticket_id</th><th>query</th><th>status</th><th>操作</th></tr>";
  tickets.forEach(function (t) {
    html += "<tr><td>" + esc(t.id || t.ticket_id) + "</td><td>" + esc(t.query_text || "") +
      '</td><td><span class="' + (t.status === "resolved" || t.status === "retest_green" ? "badge resolved" : "badge escalated") +
      '">' + esc(t.status) + '</span></td><td><button data-action="retest" data-id="' +
      esc(t.id || t.ticket_id) + '" data-need="knowledge:manage">retest 复测</button></td></tr>';
  });
  el.innerHTML = html + "</table>";
  applyVisibility();  // 动态行按钮的 data-need 也要过矩阵（S4）
}

function refreshReplenish() {
  api("/factory/api/replenish").then(function (d) { renderReplenish(d.tickets); })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function retestTicket(id) {
  api("/factory/api/replenish/" + encodeURIComponent(id) + "/retest", { method: "POST", body: {} })
    .then(function (d) {
      showMsg("retest：" + (d.resolution || JSON.stringify(d)) + "（答出=resolved/retest_green 关闭；仍拒=open 保持，如实）", "ok");
      refreshReplenish();
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* 费率卡版本链 */
function loadRateCards() {
  api("/factory/api/rate-cards").then(function (d) {
    var el = document.getElementById("ratecards-list");
    var html = "<table><tr><th>version</th><th>status</th><th>published_at</th><th>params</th></tr>";
    (d.rate_cards || []).forEach(function (r) {
      html += "<tr><td>" + esc(r.version) + '</td><td><span class="' +
        (r.status === "published" ? "badge resolved" : "badge info") + '">' + esc(r.status) +
        "</span></td><td>" + esc(r.published_at || "-") + "</td><td>" + esc(JSON.stringify(r.params || {})) + "</td></tr>";
    });
    el.innerHTML = html + "</table>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function publishRateCard() {
  var v = document.getElementById("rc-publish-ver").value.trim();
  if (!v) { showMsg("请填版本号"); return; }
  api("/factory/api/rate-cards/" + encodeURIComponent(v) + "/publish", { method: "POST", body: {} })
    .then(function (d) { showMsg("费率卡 " + v + " 已发布（bump 后旧签名失效可复现——D8=A）", "ok"); loadRateCards(); })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== CPQ（四站编排步骤条）==== */
function renderQuoteDetail(elId, q) {
  var el = document.getElementById(elId);
  var html = "<table><tr><th>quote_id</th><th>status</th><th>费率卡</th><th>总价</th><th>零件/数量</th></tr>" +
    "<tr><td>" + esc(q.id) + '</td><td><span class="badge info">' + esc(q.status) + "</span></td><td>" +
    esc(q.rate_card_version) + "</td><td>" + fmtCents(q.total_cents) + "</td><td>" +
    esc(q.part_no) + " ×" + esc(q.qty) + "</td></tr></table>";
  (q.layers || []).forEach(function (l) {
    html += "<div class='citations'>" + esc(l.layer) + " · " + esc(l.name || "") + " = " +
      fmtCents(l.amount_cents) + "（inputs：" + esc(JSON.stringify(l.inputs || {})) + "）</div>";
  });
  el.innerHTML = html;
}

function cpqInquiryCreate() {
  var part = document.getElementById("inq-part").value.trim();
  var qty = parseInt(document.getElementById("inq-qty").value, 10);
  if (!part || !qty || qty <= 0) { showMsg("part_no 与正整数 qty 必填"); return; }
  var body = { part_no: part, qty: qty };
  var req = document.getElementById("inq-req").value.trim();
  if (req) body.requirements = req;
  api("/factory/api/inquiries", { method: "POST", body: body }).then(function (d) {
    document.getElementById("inq-result").innerHTML =
      '<span class="badge resolved">' + esc(d.id) + "（open）</span> — 可用于快估/编排/创建报价（request_id=" + esc(d.request_id) + "）";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqQuickEstimate() {
  var id = document.getElementById("qe-inquiry").value.trim();
  if (!id) { showMsg("请填 inquiry_id"); return; }
  api("/factory/api/inquiries/" + encodeURIComponent(id) + "/quick-estimate", { method: "POST", body: {} })
    .then(function (d) {
      var el = document.getElementById("qe-result");
      if (d.refused) {
        el.innerHTML = '<div class="empty">难档 refused=true（' + esc(d.reason || "quick_estimate_unsupported") +
          '）——快估禁轨，不给假数；请走正式轨（④ 创建报价）。</div>';
        return;
      }
      el.innerHTML = '<span class="badge info">快估合计 ' + fmtCents(d.quick_estimate_cents || d.total_cents || 0) +
        "（五层合计×2.5，默认参数直算；快估不进签发=结构性排除）</span> " + esc(JSON.stringify(d));
    })
    .catch(function (e) {
      var el = document.getElementById("qe-result");
      var t = errText(e); if (t) el.innerHTML = '<div class="empty">' + esc(t) + "</div>";
    });
}

function cpqQuoteRun() {
  var id = document.getElementById("tr-inquiry").value.trim();
  var mode = document.getElementById("tr-mode").value;
  if (!id) { showMsg("请填 inquiry_id"); return; }
  api("/factory/api/team/quote-run", { method: "POST", body: { inquiry_id: id, mode: mode } })
    .then(function (d) {
      var el = document.getElementById("tr-result");
      if (d.status === "refused") {
        // 源码形状：{run_id,status:"refused",stop_stage,stop_reason,...}（apps/factory/team.py _finish）
        el.innerHTML = '<div class="empty">编排终止（refused）run_id=' + esc(d.run_id || "") +
          "：stage=" + esc(d.stop_stage || "") + " reason=" + esc(d.stop_reason || "") +
          " —— 难档/合规 fail 如实，不给假数。</div>";
        return;
      }
      // 四站步骤条（解析员→核算员→合规员→人类审批）；成功=quote_id+draft 终点
      var html = '<span class="badge info">run_id=' + esc(d.run_id || "") + "（mode=" +
        esc(d.mode || mode) + "）</span> 终点：<b>draft+待人类审批</b>" +
        (d.quote_id ? "（quote_id=" + esc(d.quote_id) + "）" : "") +
        "（铁律 7：签发仅 quote:approve，发起与审批分离）";
      html += '<div class="row"><span class="badge">1 解析员</span><span class="badge">2 成本核算员（恒 rule）</span><span class="badge">3 合规审查员</span><span class="badge">4 人类审批（终点待审）</span></div>';
      if (d.model) html += "<div class='citations'>model 轨输出并记（口径标注 track 字段，rule 轨恒权威=铁律 9 分列）：" + esc(JSON.stringify(d.model)) + "</div>";
      html += "<pre>" + esc(JSON.stringify(d, null, 2)) + "</pre>";
      el.innerHTML = html;
      if (d.quote_id) document.getElementById("q-id").value = d.quote_id;
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqQuoteCreate() {
  var id = document.getElementById("qc-inquiry").value.trim();
  if (!id) { showMsg("请填 inquiry_id"); return; }
  api("/factory/api/quotes", { method: "POST", body: { inquiry_id: id } }).then(function (q) {
    renderQuoteDetail("qc-result", q);
    document.getElementById("q-id").value = q.id;  // 创建响应直达详情（无列表端点）
  }).catch(function (e) {
    var el = document.getElementById("qc-result");
    var t = errText(e);
    if (t) el.innerHTML = '<div class="empty">' + esc(t) +
      (e.code === "E_VALIDATION" ? "（process_match_failed=工艺匹配失败拒答，不编造）" : "") + "</div>";
  });
}

function cpqQuoteDetail() {
  var id = document.getElementById("q-id").value.trim();
  if (!id) { showMsg("请填 quote_id（或经④创建响应自动填入）"); return; }
  api("/factory/api/quotes/" + encodeURIComponent(id)).then(function (q) {
    renderQuoteDetail("q-detail", q);
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqVerify() {
  var id = document.getElementById("q-id").value.trim();
  if (!id) { showMsg("请填 quote_id"); return; }
  api("/factory/api/quotes/" + encodeURIComponent(id) + "/verify").then(function (d) {
    var st = d.result || d.status || JSON.stringify(d);
    var cls = st === "valid" || st === "signature_ok" ? "resolved" : "warn";
    document.getElementById("q-verify").innerHTML =
      '<span class="badge ' + cls + '">验签三态：' + esc(st) + "</span> " +
      (st === "rate_card_superseded" ? "费率卡已 bump——旧签名失效可复现（D8=A）" : "") +
      "<pre>" + esc(JSON.stringify(d, null, 2)) + "</pre>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqExplain() {
  var id = document.getElementById("q-id").value.trim();
  if (!id) { showMsg("请填 quote_id"); return; }
  window.open("/factory/api/quotes/" + encodeURIComponent(id) + "/explanation/page", "_blank");
  api("/factory/api/quotes/" + encodeURIComponent(id) + "/explanation").then(function (d) {
    document.getElementById("q-detail").innerHTML = "<pre>" + esc(JSON.stringify(d, null, 2)) + "</pre>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqIssue() {
  var id = document.getElementById("qi-quote").value.trim();
  if (!id) { showMsg("请填 quote_id"); return; }
  api("/factory/api/quotes/" + encodeURIComponent(id) + "/issue", { method: "POST", body: {} })
    .then(function (d) {
      document.getElementById("qi-result").innerHTML =
        '<span class="badge resolved">已签发</span> ' + esc(d.status || "issued") +
        ' <span class="badge info">billable=true（quote_issued 计量，只计量不收费）</span>';
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function cpqOutcome() {
  var id = document.getElementById("qo-quote").value.trim();
  if (!id) { showMsg("请填 quote_id"); return; }
  var body = { won: document.getElementById("qo-won").value === "1" };
  var reason = document.getElementById("qo-reason").value.trim();
  var mins = document.getElementById("qo-minutes").value.trim();
  if (reason) body.reason = reason;
  if (mins) body.actual_minutes = parseInt(mins, 10);
  api("/factory/api/quotes/" + encodeURIComponent(id) + "/outcome", { method: "POST", body: body })
    .then(function (d) {
      document.getElementById("qo-result").innerHTML =
        '<span class="badge resolved">已回流</span> ' + esc(JSON.stringify(d)) + "（UPSERT 不涨行）";
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== 设备工单（MW- 状态机）==== */
var WO_STATE_CLS = { reported: "badge info", diagnosed: "badge warn",
                     fix_confirmed: "badge escalated", closed: "badge resolved" };

function renderWorkorders(rows) {
  var el = document.getElementById("wo-list");
  if (!rows || !rows.length) {
    el.innerHTML = '<div class="empty">无工单（空态）。可现场建单或检查种子。</div>';
    return;
  }
  var html = "<table><tr><th>id</th><th>设备</th><th>故障</th><th>状态</th><th>操作</th></tr>";
  rows.forEach(function (w) {
    html += "<tr><td>" + esc(w.id) + "</td><td>" + esc(w.equipment_id || "") + "</td><td>" +
      esc(w.fault_desc || "") + '</td><td><span class="' + (WO_STATE_CLS[w.status] || "badge") +
      '">' + esc(w.status) + '</span></td><td><button data-action="wo-fill" data-id="' +
      esc(w.id) + '">填入操作区</button></td></tr>';
  });
  el.innerHTML = html + "</table>";
  el.querySelectorAll('[data-action="wo-fill"]').forEach(function (b) {
    b.addEventListener("click", function () {
      document.getElementById("wo-id").value = b.getAttribute("data-id");
      document.getElementById("wo-bf-id").value = b.getAttribute("data-id");
    });
  });
  applyVisibility();
}

function refreshWorkorders() {
  api("/factory/api/workorders").then(function (d) { renderWorkorders(d.workorders); })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function woCreate() {
  var eq = document.getElementById("wo-eq").value.trim();
  var fault = document.getElementById("wo-fault").value.trim();
  if (!eq || !fault) { showMsg("equipment_id 与 fault_desc 必填（缺 fault_desc=422 fail closed）"); return; }
  api("/factory/api/workorders", { method: "POST", body: { equipment_id: eq, fault_desc: fault } })
    .then(function (d) { showMsg("已建单 " + d.id + "（" + d.status + "）", "ok"); refreshWorkorders(); })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function woSuggest() {
  var id = document.getElementById("wo-id").value.trim();
  if (!id) { showMsg("请填 workorder_id"); return; }
  api("/factory/api/workorders/" + encodeURIComponent(id) + "/suggest", { method: "POST", body: {} })
    .then(function (d) {
      var el = document.getElementById("wo-op-result");
      if (d.refused) {
        el.innerHTML = '<div class="empty">refused（' + esc(d.reason || "no_evidence_no_fabrication") +
          "）：零命中拒答+自动建补录工单 " + esc(d.ticket_id) + "（知识管道区可见，retest 闭环）</div>";
      } else {
        el.innerHTML = '<span class="badge info">处置建议（带引用，top1=fix_plan）</span> status=' +
          esc(d.status) + "<div class='citations'>" + (d.citations || []).map(function (c) {
            return esc(c.doc_id + "@" + c.version);
          }).join("；") + "</div>";
      }
      refreshWorkorders();
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function woConfirmFix() {
  var id = document.getElementById("wo-id").value.trim();
  var summary = document.getElementById("wo-fix-summary").value.trim();
  if (!id || !summary) { showMsg("workorder_id 与 fix_summary 必填"); return; }
  api("/factory/api/workorders/" + encodeURIComponent(id) + "/confirm-fix",
      { method: "POST", body: { fix_summary: summary } })
    .then(function (d) { showMsg("处置已确认（" + d.status + "），下一步 close-visit", "ok"); refreshWorkorders(); })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function woClose() {
  var id = document.getElementById("wo-id").value.trim();
  if (!id) { showMsg("请填 workorder_id"); return; }
  api("/factory/api/workorders/" + encodeURIComponent(id) + "/close-visit", { method: "POST", body: {} })
    .then(function (d) { showMsg("已办结（" + d.status + "）——双步办结门通过", "ok"); refreshWorkorders(); })
    .catch(function (e) {
      var el = document.getElementById("wo-op-result");
      if (e.code === "E_VALIDATION") {
        el.innerHTML = '<div class="empty">422 禁用态：未 confirm-fix 不可 close（双步办结门——' + esc(e.message) + "）</div>";
      } else { var t = errText(e); if (t) showMsg(t, "error"); }
    });
}

function woBackfill() {
  var id = document.getElementById("wo-bf-id").value.trim();
  if (!id) { showMsg("请填 workorder_id（仅 closed 态）"); return; }
  api("/factory/api/workorders/" + encodeURIComponent(id) + "/backfill", { method: "POST", body: {} })
    .then(function (d) {
      document.getElementById("wo-bf-result").innerHTML =
        '<span class="badge resolved">已产 draft 文档 ' + esc(d.doc_id) + " v" + esc(d.version) +
        "</span> — 请到知识管道区发布该 doc_id（publish 走既有知识端点=无旁路，数据飞轮闭环）";
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== ROI 看板 ===== */
function loadRoi() {
  var qs = [];
  var since = document.getElementById("roi-since").value.trim();
  var until = document.getElementById("roi-until").value.trim();
  if (since) qs.push("since=" + encodeURIComponent(since));
  if (until) qs.push("until=" + encodeURIComponent(until));
  api("/factory/api/roi" + (qs.length ? "?" + qs.join("&") : "")).then(function (d) {
    var el = document.getElementById("roi-cards");
    var metrics = d.metrics || d;
    var html = "<table><tr><th>指标</th><th>定义</th><th>分母</th><th>窗口</th><th>来源</th><th>现值</th></tr>";
    if (metrics && typeof metrics === "object" && metrics.metrics_doc) {
      (metrics.metrics_doc || []).forEach(function (m) { html += roiRow(m, metrics); });
    } else {
      Object.keys(metrics || {}).forEach(function (k) {
        if (typeof metrics[k] === "object" && metrics[k]) html += roiRow(metrics[k], metrics, k);
      });
    }
    el.innerHTML = html + "</table><p class='hint'>挂起指标（如知识命中率待 G-A60 标注）如实呈现，不填估计值。</p><pre>" +
      esc(JSON.stringify(d, null, 2)) + "</pre>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function roiRow(m, all, key) {
  var cur = m.current !== undefined ? m.current : (key ? all[key] : null);
  var curS = "n/a（挂起/无数据）";
  if (cur && typeof cur === "object") {
    if (cur.median_seconds !== undefined) curS = esc(cur.median_seconds) + "s（n=" + esc(cur.n) + "，截尾单列=" + esc(cur.censored_n !== undefined ? cur.censored_n : "-") + "）";
    else if (cur.value === null || cur.value === undefined) curS = "挂起（" + esc(cur.reason || cur.suspended_reason || "无 estimate") + "）";
    else curS = esc(JSON.stringify(cur));
  } else if (typeof cur === "number") curS = String(cur);
  return "<tr><td>" + esc(m.name || key || "") + "</td><td>" + esc(m.definition || "") +
    "</td><td>" + esc(m.denominator || "") + "</td><td>" + esc(m.window || "") +
    "</td><td>" + esc(m.source || "") + "</td><td>" + curS + "</td></tr>";
}

/* ===== 分区渲染注册 ===== */
window.ZONE_RENDER = {
  chat: renderChatMessages,
  knowledge: function () { if (hasAction("knowledge:manage")) refreshReplenish(); },
  workorder: function () { if (hasAction("workorder:manage")) refreshWorkorders(); },
};

/* ===== 事件接线 ===== */
document.body.addEventListener("click", function (ev) {
  var b = ev.target.closest("[data-action]");
  if (!b || b.disabled) return;
  var act = b.getAttribute("data-action");
  var need = b.getAttribute("data-need");
  if (need && !hasAction(need)) { showMsg("E_FORBIDDEN：当前账号无 " + need + " 权限（仅可见性兜底）", "error"); return; }
  var handlers = {
    "send-message": sendChat,
    "trace-view": function () { loadTrace("trace-panel", document.getElementById("trace-rid").value.trim()); },
    "replenish-open": function () { location.hash = "#/knowledge"; },
    "kb-search": aKbSearch,
    "kb-create": aKbCreate,
    "kb-upload": aKbUpload,
    "kb-publish": function () { aKbTransition("publish"); },
    "kb-deprecate": function () { aKbTransition("deprecate"); },
    "kb-import-batch": aKbImportBatch,
    "replenish-refresh": refreshReplenish,
    "retest": function (el) { retestTicket(el.getAttribute("data-id") || document.getElementById("retest-id").value.trim()); },
    "ratecards-load": loadRateCards,
    "ratecard-publish": publishRateCard,
    "inquiry-create": cpqInquiryCreate,
    "quick-estimate": cpqQuickEstimate,
    "quote-run": cpqQuoteRun,
    "quote-create": cpqQuoteCreate,
    "quote-detail": cpqQuoteDetail,
    "quote-verify": cpqVerify,
    "quote-explain": cpqExplain,
    "quote-issue": cpqIssue,
    "quote-outcome": cpqOutcome,
    "wo-refresh": refreshWorkorders,
    "wo-create": woCreate,
    "wo-suggest": woSuggest,
    "wo-confirm-fix": woConfirmFix,
    "wo-close": woClose,
    "wo-backfill": woBackfill,
    "roi-load": loadRoi,
  };
  if (handlers[act]) handlers[act](b);
});

/* 可见性扩展（data-need 按钮+data-need-block 卡片） */
var _applyVisibilityBase = applyVisibility;
applyVisibility = function () {
  _applyVisibilityBase();
  document.querySelectorAll("[data-need]").forEach(function (el) {
    if (el.tagName !== "A") el.classList.toggle("hidden", !hasAction(el.getAttribute("data-need")));
  });
  document.querySelectorAll("[data-need-block]").forEach(function (el) {
    el.classList.toggle("hidden", !hasAction(el.getAttribute("data-need-block")));
  });
};
