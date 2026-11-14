// 演示 widget（原生 JS，零构建）。token 与 session_id 仅存 JS 内存（不落 localStorage）。
// 合成演示数据，非模型判定。租户身份=登录 token，前端不传 tenant_id（切片 2 契约）。
let token = null;
let username = null;
let sessionId = null;

function append(el) { document.getElementById("msgs").appendChild(el); }

function showLogin(msg) {
  token = null;
  sessionId = null;
  document.getElementById("chat-area").style.display = "none";
  document.getElementById("login-area").style.display = "block";
  document.getElementById("login-err").textContent = msg || "";
}

function showChat() {
  document.getElementById("login-area").style.display = "none";
  document.getElementById("chat-area").style.display = "block";
  document.getElementById("who").textContent = "已登录：" + username + "（合成演示数据 · 非模型判定）";
  document.getElementById("msgs").innerHTML = "";
  document.getElementById("chat-err").textContent = "";
}

function addUser(text) {
  const d = document.createElement("div");
  d.className = "msg user";
  d.textContent = text;
  append(d);
}

function addBot(r) {
  const d = document.createElement("div");
  d.className = "msg bot";
  const badge = document.createElement("span");
  badge.className = "badge b-" + r.status;
  badge.textContent = r.status;
  const tag = document.createElement("span");
  tag.className = "tag";
  tag.textContent = " 非模型判定 · request_id=" + r.request_id;
  d.appendChild(badge);
  d.appendChild(document.createElement("br"));
  d.appendChild(document.createTextNode(r.answer));
  d.appendChild(document.createElement("br"));
  d.appendChild(tag.cloneNode(true));
  append(d);
}

async function doLogin() {
  username = document.getElementById("username").value.trim();
  const password = document.getElementById("password").value;
  if (!username || !password) {
    document.getElementById("login-err").textContent = "请输入用户名与密码";
    return;
  }
  const resp = await fetch("/api/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username: username, password: password }),
  });
  const body = await resp.json();
  if (!resp.ok) {
    // 统一包络：{"error":{code,message,request_id}}
    showLogin("登录失败 " + resp.status + " " + (body.error ? body.error.message : "未知错误"));
    return;
  }
  token = body.token;
  showChat();
}

async function doLogout() {
  if (token) {
    await fetch("/api/auth/logout", {
      method: "POST",
      headers: { "Authorization": "Bearer " + token },
    });
  }
  showLogin("已登出");
}

async function send() {
  const text = document.getElementById("text").value.trim();
  if (!text) return;
  document.getElementById("text").value = "";
  addUser(text);
  const resp = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json",
               "Authorization": "Bearer " + token },
    body: JSON.stringify({ session_id: sessionId, text: text }),
  });
  const body = await resp.json();
  if (!resp.ok) {
    const message = body.error ? body.error.message : "未知错误";
    document.getElementById("chat-err").textContent =
      "错误 " + resp.status + " " + body.error.code + "：" + message + "（合成演示数据，规则替身）";
    if (resp.status === 401) {
      showLogin("登录已失效，请重新登录（401 " + message + "）");
    }
    return;
  }
  document.getElementById("chat-err").textContent = "";
  sessionId = body.session_id;
  addBot(body);
}

document.getElementById("text").addEventListener("keydown", e => {
  if (e.key === "Enter") send();
});
document.getElementById("password").addEventListener("keydown", e => {
  if (e.key === "Enter") doLogin();
});
