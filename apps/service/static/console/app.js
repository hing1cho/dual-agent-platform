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
  if (name === "controlplane" && !hasAction("admin:users")) name = "chat"; // 不可见导航直达兜底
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
