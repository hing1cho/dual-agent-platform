// 演示 widget（原生 JS，零构建）。session_id 内存保持；合成演示数据，非模型判定。
let sessionId = null;

function append(el) { document.getElementById("msgs").appendChild(el); }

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

async function send() {
  const text = document.getElementById("text").value.trim();
  if (!text) return;
  document.getElementById("text").value = "";
  addUser(text);
  const body = { tenant_id: document.getElementById("tenant").value,
                 session_id: sessionId, text: text };
  const resp = await fetch("/api/chat", { method: "POST",
    headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!resp.ok) {
    const err = await resp.json();
    addBot({ status: "unresolved", answer: "错误 " + resp.status + ": " +
             (err.error || "未知错误") + "（合成演示数据，规则替身）",
             request_id: "-" });
    return;
  }
  const r = await resp.json();
  sessionId = r.session_id;
  addBot(r);
}

document.getElementById("text").addEventListener("keydown", e => {
  if (e.key === "Enter") send();
});
