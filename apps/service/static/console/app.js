/* ServiceAgent 控制台 app.js（FE1 T01 骨架基座；T02 五功能区扩展）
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
  admin_1: { password: "Admin-Demo-2026", service: false },
  agent_1: { password: "Agent-Demo-2026", service: false },
  viewer_1: { password: "Viewer-Demo-2026", service: false },
  admin_2: { password: "Admin-Demo-2026", service: false },
  agent_2: { password: "Agent-Demo-2026", service: false },
  viewer_2: { password: "Viewer-Demo-2026", service: false },
  svc_after_sales_1: { password: "Svc-Demo-2026", service: true },
  svc_after_sales_2: { password: "Svc-Demo-2026", service: true },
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
  var acct = DEMO_ACCOUNTS[username];
  var body = acct && acct.service
    ? { type: "service", client_id: username, client_secret: password }
    : { username: username, password: password };
  fetch("/api/auth/login", { method: "POST", headers: { "Content-Type": "application/json" },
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
    fetch("/api/auth/logout", { method: "POST", headers: { "Authorization": "Bearer " + state.token } });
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
var ZONES = ["chat", "knowledge", "aftersales", "shadow", "dashboard", "controlplane"];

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

/* ================= FE1 T02：B 侧五功能区+控制面页 ================= */

/* 文本响应读取（账单 text/csv） */
function apiRaw(path) {
  var headers = {};
  if (state.token) headers["Authorization"] = "Bearer " + state.token;
  return fetch(path, { headers: headers }).then(function (res) {
    if (res.status === 401) { clearSession(); showLogin("登录已失效，请重新登录"); throw { handled: true }; }
    return res.text().then(function (t) { return { status: res.status, text: t }; });
  });
}

function esc(s) {
  return String(s === null || s === undefined ? "" : s)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

/* ===== Trace 时间线（竖直 spans；denied 单 span 红标）==== */
function renderTrace(panelId, row) {
  var panel = document.getElementById(panelId);
  if (!row || !row.spans || !row.spans.length) {
    panel.innerHTML = '<div class="empty">未找到该 request_id 的 trace（或无 spans）</div>';
    return;
  }
  var html = "<table><tr><th>#</th><th>step</th><th>name</th><th>status</th></tr>";
  row.spans.forEach(function (sp, i) {
    var st = sp.status || "";
    var cls = st === "denied" ? 'badge denied' : (st === "error" ? "badge denied" : "badge info");
    html += "<tr><td>" + (i + 1) + "</td><td>" + esc(sp.step || "") + "</td><td>" +
      esc(sp.name || "") + "</td><td><span class='" + cls + "'>" + esc(st) + "</span></td></tr>";
  });
  html += "</table>";
  panel.innerHTML = html;
}

function loadTrace(panelId, rid) {
  if (!rid) { showMsg("请输入 request_id"); return; }
  api("/api/trace/" + encodeURIComponent(rid)).then(function (row) {
    renderTrace(panelId, row);
  }).catch(function (e) {
    var t = errText(e); if (t) document.getElementById(panelId).innerHTML =
      '<div class="empty">' + esc(t) + "</div>";
  });
}

/* ===== 对话台 ===== */
var chatTurns = [];

function renderChatMessages() {
  var el = document.getElementById("chat-messages");
  if (!chatTurns.length) {
    el.innerHTML = '<div class="empty">暂无会话。先在上方输入消息发送（空态：账单/看板需先产生对话，可跑 run_eval 回放）。</div>';
    return;
  }
  var html = "";
  chatTurns.forEach(function (t) {
    html += '<div class="card"><b>客户：</b>' + esc(t.text) + "<br>" +
      '<b>客服：</b>' + esc(t.answer || "") +
      ' <span class="badge ' + esc(t.status) + '">' + esc(t.status) + "</span>" +
      (t.shadow ? ' <span class="badge warn">shadow（影子流量，不计费）</span>' : "") +
      (t.billable ? ' <span class="badge info">billable</span>' : "") +
      ' <span class="badge info">mode=' + esc(t.mode || "-") + "</span>" +
      (t.segment ? ' <span class="badge">segment=' + esc(t.segment) + "</span>" : "") +
      '<div class="citations">request_id=' + esc(t.request_id) +
      ' <a href="#/chat" class="trace-link" data-rid="' + esc(t.request_id) + '">查看 trace</a>' +
      (t.citations && t.citations.length ? "<br>引用：" + t.citations.map(esc).join("；") : "") +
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
  if (!text) { showMsg("请输入消息"); return; }
  var body = { text: text };
  var sid = document.getElementById("chat-session").value.trim();
  if (sid) body.session_id = sid;
  api("/api/chat", { method: "POST", body: body }).then(function (resp) {
    document.getElementById("chat-session").value = resp.session_id || sid;
    chatTurns.push({
      text: text, answer: resp.answer, status: resp.status, mode: resp.mode,
      segment: resp.segment, citations: resp.citations, billable: resp.billable,
      synthetic: resp.synthetic, shadow: resp.shadow, request_id: resp.request_id,
    });
    renderChatMessages();
    // 标注条动态切换（S2）：依据端点返回 mode，不前端硬编
    document.getElementById("notice-mode").textContent =
      resp.mode === "model" ? "真模型判定" : "规则替身（非模型判定）";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== 知识工作台 ===== */
function renderKbList(docs) {
  var el = document.getElementById("kb-list");
  if (!docs.length) {
    el.innerHTML = '<div class="empty">暂无文档（空态）。先"新建"或 CSV 导入。</div>';
    return;
  }
  var html = "<table><tr><th>id</th><th>类型</th><th>标题</th><th>状态</th><th>版本</th><th>操作</th></tr>";
  docs.forEach(function (d) {
    html += "<tr><td>" + esc(d.id) + "</td><td>" + esc(d.doc_type) + "</td><td>" +
      esc(d.title) + '</td><td><span class="badge info">' + esc(d.status) + "</span></td><td>" +
      esc(d.version) + "</td><td>" +
      '<button data-action="kb-edit-fill" data-id="' + esc(d.id) + '"' +
      (hasAction("knowledge:manage") ? "" : " disabled") + ">编辑</button> " +
      '<button data-action="kb-publish-id" data-id="' + esc(d.id) + '" data-need="knowledge:manage">发布</button> ' +
      '<button data-action="kb-deprecate-id" data-id="' + esc(d.id) + '" data-need="knowledge:manage">下线</button>' +
      "</td></tr>";
  });
  el.innerHTML = html + "</table>";
  wireKbRowButtons();
  applyVisibility();  // 动态行按钮的 data-need 也要过矩阵（S4）
}

function wireKbRowButtons() {
  document.querySelectorAll('[data-action="kb-edit-fill"]').forEach(function (b) {
    b.addEventListener("click", function () {
      document.getElementById("kb-edit-id").value = b.getAttribute("data-id");
    });
  });
  document.querySelectorAll('[data-action="kb-publish-id"]').forEach(function (b) {
    b.addEventListener("click", function () { kbTransition(b.getAttribute("data-id"), "publish"); });
  });
  document.querySelectorAll('[data-action="kb-deprecate-id"]').forEach(function (b) {
    b.addEventListener("click", function () { kbTransition(b.getAttribute("data-id"), "deprecate"); });
  });
}

function refreshKb() {
  api("/api/knowledge/documents").then(function (d) {
    renderKbList(d.documents || []);
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function kbTransition(docId, op) {
  if (!docId) { showMsg("请先填入或点选 doc_id"); return; }
  api("/api/knowledge/documents/" + encodeURIComponent(docId) + "/" + op,
      { method: "POST", body: {} }).then(function (d) {
    showMsg("已" + (op === "publish" ? "发布" : "下线") + " " + d.id +
            " → " + d.status + " v" + d.version + "（request_id=" + d.request_id + "）", "ok");
    refreshKb();
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function kbSearch() {
  var q = document.getElementById("kb-search-q").value.trim();
  if (!q) { showMsg("查询不能为空"); return; }
  api("/api/knowledge/search?q=" + encodeURIComponent(q)).then(function (d) {
    var el = document.getElementById("kb-search-results");
    if (!d.results || !d.results.length) {
      el.innerHTML = '<div class="empty">无命中（空态：可先发布更多文档，或检查检索词）</div>';
      return;
    }
    var html = "<table><tr><th>doc_id</th><th>标题</th><th>版本</th><th>片段</th><th>score</th></tr>";
    d.results.forEach(function (r) {
      html += "<tr><td>" + esc(r.doc_id) + "</td><td>" + esc(r.doc_title) +
        "</td><td>" + esc(r.version) + "</td><td>" + esc(r.text) + "</td><td>" +
        esc(r.score) + (r.injection_flag ? ' <span class="badge denied">injection</span>' : "") +
        (r.pii_flag ? ' <span class="badge warn">pii</span>' : "") + "</td></tr>";
    });
    el.innerHTML = html + "</table>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function kbImportCsv() {
  var content = document.getElementById("kb-csv").value;
  var docType = document.getElementById("kb-csv-type").value;
  var body = { content: content };
  if (docType) body.doc_type = docType;
  api("/api/knowledge/import-csv", { method: "POST", body: body }).then(function (d) {
    var html = "<table><tr><th>行</th><th>结果</th></tr>";
    (d.results || []).forEach(function (r) {
      html += "<tr><td>" + r.row + "</td><td>" +
        (r.ok ? '<span class="badge resolved">ok doc_id=' + esc(r.doc_id) + "</span>"
              : '<span class="badge denied">fail：' + esc(r.error) + "</span>") + "</td></tr>";
    });
    document.getElementById("kb-csv-report").innerHTML = html + "</table>";
    refreshKb();
  }).catch(function (e) {
    var el = document.getElementById("kb-csv-report");
    if (e.code === "E_VALIDATION" && e.message) {
      // 422 全脏行：message 内嵌逐行明细 JSON，友好展开
      try {
        var rows = JSON.parse(e.message);
        var html = "<table><tr><th>行</th><th>错误</th></tr>";
        rows.forEach(function (r) {
          html += "<tr><td>" + r.row + '</td><td><span class="badge denied">' + esc(r.error) + "</span></td></tr>";
        });
        el.innerHTML = html + "</table>";
        return;
      } catch (_) { /* 非 JSON 明细则走通用 */ }
    }
    var t = errText(e); if (t) el.innerHTML = '<div class="empty">' + esc(t) + "</div>";
  });
}

/* ===== 售后与退款 ===== */
function reopenAfterSales() {
  var id = document.getElementById("as-id").value.trim();
  if (!id) { showMsg("请输入 after_sales_id"); return; }
  var body = {};
  var reason = document.getElementById("as-reason").value.trim();
  if (reason) body.reopen_reason = reason;
  api("/api/after_sales/" + encodeURIComponent(id) + "/reopen", { method: "POST", body: body })
    .then(function (d) {
      document.getElementById("as-result").innerHTML =
        '<span class="badge escalated">' + esc(d.state) + "</span> rolled_back=" +
        (d.rolled_back ? "是（计量已回滚）" : "否") + "（request_id=" + esc(d.request_id) + "）";
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function approveRefund() {
  var rid = document.getElementById("rf-request").value.trim();
  if (!rid) { showMsg("请输入退款 request_id"); return; }
  var body = {};
  var res = document.getElementById("rf-resolution").value.trim();
  if (res) body.resolution = res;
  api("/api/refunds/" + encodeURIComponent(rid) + "/approve", { method: "POST", body: body })
    .then(function (d) {
      document.getElementById("rf-result").innerHTML =
        '<span class="badge resolved">' + esc(d.state || d.status || "approved") + "</span> " +
        esc(JSON.stringify(d)) ;
    })
    .catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

function writeLabel() {
  var label = document.getElementById("lb-label").value.trim();
  if (!label) { showMsg("label 必备（非空）"); return; }
  var body = { source: document.getElementById("lb-source").value, label: label };
  var rid = document.getElementById("lb-rid").value.trim();
  if (rid) body.request_id = rid;
  api("/api/labels", { method: "POST", body: body }).then(function (d) {
    document.getElementById("lb-result").innerHTML =
      '<span class="badge resolved">已写入</span> ' + esc(JSON.stringify(d));
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== 影子模式 ===== */
function shadowPromote() {
  var report = document.getElementById("sh-report").value.trim();
  if (!report) { showMsg("请输入 exports/ 影子报告文件名"); return; }
  if (!window.confirm("确认切正式？该操作将真实翻转影子模式（tenant_config.shadow_mode=0）并写旁路审计。"))
    return;
  api("/api/shadow/promote", { method: "POST", body: { report: report } }).then(function (d) {
    document.getElementById("sh-result").innerHTML =
      '<span class="badge resolved">已切正式</span> threshold=' + esc(d.threshold) +
      " · report=" + esc(d.report) + "（request_id=" + esc(d.request_id) + "）";
  }).catch(function (e) {
    var el = document.getElementById("sh-result");
    if (e.code === "E_VALIDATION") {
      el.innerHTML = '<div class="empty">未切正式（422）：' + esc(e.message) + "</div>";
    } else { var t = errText(e); if (t) showMsg(t, "error"); }
  });
}

/* ===== 看板 ===== */
function loadMetrics() {
  api("/api/dashboard/metrics").then(function (d) {
    var el = document.getElementById("dash-metrics");
    if (!d.metrics || !d.metrics.length) { el.innerHTML = '<div class="empty">无指标（空态）</div>'; return; }
    var html = "<table><tr><th>指标</th><th>定义</th><th>分母</th><th>窗口</th><th>来源</th><th>现值</th></tr>";
    d.metrics.forEach(function (m) {
      var cur = m.current;
      // 现值形状按 recompute 真值：rate=dict{value,num,den}；session_volume=纯数；
      // first_response_median=dict{median_s,n}；reasons=四类 dict；CSAT=null
      var curS = "n/a（挂起/无数据——不填假数）";
      if (typeof cur === "number") curS = String(cur);
      else if (cur && typeof cur === "object") {
        if (cur.value === null || cur.value === undefined) curS = "n/a（0/0，先产生对话）";
        else if (typeof cur.value === "number") {
          curS = cur.median_s !== undefined
            ? cur.median_s + "s（n=" + cur.n + "）"
            : cur.value + "（" + (cur.num !== undefined ? cur.num + "/" + cur.den : "") + "）";
        } else curS = esc(JSON.stringify(cur));
      }
      html += "<tr><td>" + esc(m.name || m.key) + "</td><td>" + esc(m.definition || "") +
        "</td><td>" + esc(m.denominator || "") + "</td><td>" + esc(m.window || "") +
        "</td><td>" + esc(m.source || "") + "</td><td>" + esc(curS) + "</td></tr>";
    });
    el.innerHTML = html + "</table><p class='hint'>" + esc(d.synthetic_notice || "") + "</p>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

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

function renderCsvSeg(el, seg, title) {
  var html = "<h4>" + esc(title) + "</h4>";
  if (!seg.header.length) { el.innerHTML += '<div class="empty">' + esc(title) + "：无数据（空态：先发几轮对话/跑 run_eval 回放）</div>"; return; }
  html += "<table><tr>" + seg.header.map(function (h) { return "<th>" + esc(h) + "</th>"; }).join("") + "</tr>";
  seg.rows.forEach(function (r) { html += "<tr>" + r.map(function (c) { return "<td>" + esc(c) + "</td>"; }).join("") + "</tr>"; });
  el.innerHTML += html + "</table>";
}

function loadStatement() {
  var month = document.getElementById("bill-month").value.trim();
  if (!/^\d{4}-\d{2}$/.test(month)) { showMsg("month 必须为 YYYY-MM"); return; }
  apiRaw("/api/billing/statement?month=" + encodeURIComponent(month)).then(function (res) {
    var el = document.getElementById("bill-table");
    if (res.status !== 200) {
      var data = {};
      try { data = JSON.parse(res.text); } catch (_) {}
      el.innerHTML = '<div class="empty">' + esc((data.error && data.error.code) || res.status) +
        "：" + esc((data.error && data.error.message) || "") + "</div>";
      return;
    }
    var parsed = parseStatementCsv(res.text);
    el.innerHTML = "";
    renderCsvSeg(el, parsed.rows, "明细 rows");
    renderCsvSeg(el, parsed.summary, "汇总 summary（阶梯计价，只计量不收费）");
    renderCsvSeg(el, parsed.disputes, "争议 disputes");
  });
}

/* ===== 控制面页（admin:users；响应=本租户 users[id,username,role]，S7 字段以源码为准）==== */
function loadControlplane() {
  api("/api/tenant/users").then(function (d) {
    var el = document.getElementById("cp-table");
    var html = "<p class='hint'>租户 " + esc(d.tenant_id) + " · 只读注册表元数据（不含 hash）；服务账号/席位元数据不在该端点响应中（字段以 routers 源码为准，EXECUTION-NOTES 已登记）。</p>";
    html += "<table><tr><th>id</th><th>username</th><th>role</th></tr>";
    (d.users || []).forEach(function (u) {
      html += "<tr><td>" + esc(u.id) + "</td><td>" + esc(u.username) + "</td><td>" + esc(u.role) + "</td></tr>";
    });
    el.innerHTML = html + "</table>";
  }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
}

/* ===== 分区渲染注册（route() 调用）==== */
window.ZONE_RENDER = {
  chat: renderChatMessages,
  knowledge: function () { if (hasAction("knowledge:search")) refreshKb(); },
  dashboard: function () { if (hasAction("dashboard:view")) loadMetrics(); },
  controlplane: function () { loadControlplane(); },
};

/* ===== 事件接线（data-action 委托+data-need 可见性扩展）==== */
document.body.addEventListener("click", function (ev) {
  var b = ev.target.closest("[data-action]");
  if (!b || b.disabled) return;
  var act = b.getAttribute("data-action");
  var need = b.getAttribute("data-need");
  if (need && !hasAction(need)) { showMsg("E_FORBIDDEN：当前账号无 " + need + " 权限（仅可见性兜底）", "error"); return; }
  var handlers = {
    "send-message": sendChat,
    "trace-view": function () {
      var src = document.getElementById("trace-rid");
      var src2 = document.getElementById("dash-trace-rid");
      var rid = (src && src.value.trim()) || (src2 && src2.value.trim()) || "";
      loadTrace(document.getElementById("zone-chat").classList.contains("hidden")
        ? "dash-trace-panel" : "trace-panel", rid);
    },
    "kb-refresh": refreshKb,
    "kb-create": function () {
      var body = { doc_type: document.getElementById("kb-new-type").value,
                   title: document.getElementById("kb-new-title").value.trim(),
                   content: document.getElementById("kb-new-content").value };
      api("/api/knowledge/documents", { method: "POST", body: body }).then(function (d) {
        showMsg("已创建 " + d.id + "（draft v" + d.version + "），发布后可检索（request_id=" + d.request_id + "）", "ok");
        refreshKb();
      }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
    },
    "kb-update": function () {
      var id = document.getElementById("kb-edit-id").value.trim();
      var content = document.getElementById("kb-edit-content").value;
      var note = document.getElementById("kb-edit-note").value.trim();
      if (!id || !content.trim()) { showMsg("doc_id 与新内容必备"); return; }
      api("/api/knowledge/documents/" + encodeURIComponent(id), { method: "PUT",
        body: { content: content, change_note: note } }).then(function (d) {
        showMsg("已保存新版本 v" + d.version + "（" + d.status + "，request_id=" + d.request_id + "）", "ok");
        refreshKb();
      }).catch(function (e) { var t = errText(e); if (t) showMsg(t, "error"); });
    },
    "kb-publish": function () { kbTransition(document.getElementById("kb-edit-id").value.trim(), "publish"); },
    "kb-deprecate": function () { kbTransition(document.getElementById("kb-edit-id").value.trim(), "deprecate"); },
    "kb-search": kbSearch,
    "kb-import-csv": kbImportCsv,
    "reopen": reopenAfterSales,
    "refund-approve": approveRefund,
    "labels-write": writeLabel,
    "shadow-promote": shadowPromote,
    "load-metrics": loadMetrics,
    "load-statement": loadStatement,
    "controlplane-load": loadControlplane,
  };
  if (handlers[act]) handlers[act]();
});

/* 可见性扩展：除导航外，所有 data-need 按钮+data-need-block 卡片按矩阵渲染 */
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
