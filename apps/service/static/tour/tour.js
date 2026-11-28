/* 一键演示动线 tour.js（FE1 T04，S8）：幕序数据内联（来源=docs/plan/验收剧本-v0.2）。
   诚实纪律：仅 UI 可演幕提供深链与话术；非 UI 幕=口播指引+外部脚本提示，不冒充 UI 能力
   （铁律 9 同款）。幕 3 明确标注 FR-B11/12/13 未做（诚实矩阵）。 */
"use strict";
var SCENES = [
  { no: "1", title: "开场定位", ui: false,
    talk: "口播：两个独立产品一句话定位+985 统计三张牌（Agent 53.4%/工作流 35.4%/平台化 18.0%）+复用普查结论（48 项中自研 26 项=价值集中在口径层）。引用《方向确认书》《开源复用清单》——文档演示，无 UI。",
    link: "" },
  { no: "2", title: "B 主链路（UI 可演）", ui: true,
    account: "retail_demo_1 侧 widget 或 B 控制台对话台（admin_1/agent_1）",
    talk: "话术：①发「我要退款」→resolved 计量；②「我要投诉」→escalated 转人工不计量；③「我要退这个已拆封的商品」→拦截词命中→escalated 不计费（R11 现场版）；④看板对账；⑤request_id 回溯 trace。",
    link: "../console/index.html#/chat", linkText: "深链：B 控制台对话台" },
  { no: "3", title: "B 增长类（未做——诚实矩阵）", ui: false,
    talk: "口播+引用文档：FR-B11/12/13 未做（诚实矩阵登记），本幕不冒充 UI 能力；引用 PRD-B §15 口径说明增长类为 Demo 扩展范围。",
    link: "" },
  { no: "4", title: "A 知识管道（UI 可演）", ui: true,
    account: "knowledge_engineer_1（factory_demo）",
    talk: "话术：A 控制台知识管道——POC 一键装载 machining 模板或现场发布工艺卡→RAG 问答带 citations→效期/工序白名单→废止零召回；空态提示：published=0 时先发布。",
    link: "../../factory/console/index.html#/knowledge", linkText: "深链：A 控制台知识管道" },
  { no: "5", title: "A 报价小组（UI 可演）", ui: true,
    account: "knowledge_engineer_1 发起 / approver_1 签发（发起审批分离=铁律 7）",
    talk: "话术：询盘→快估（难档 refused 如实）→创建报价五层明细（与合成真值误差 0）→解释链下钻（费率卡版本+工艺卡引用，可发客户解释页）→「帮我签发」被拦截（M04 现场版）→改费率卡令旧签名失效（D8=A）；叙事=中立+轻量+可重算的中小工厂版 Agentforce CPQ。",
    link: "../../factory/console/index.html#/cpq", linkText: "深链：A 控制台 CPQ" },
  { no: "6", title: "A 设备工单（UI 可演）", ui: true,
    account: "knowledge_engineer_1（workorder:manage）",
    talk: "话术：故障报修建单→suggest 处置带引用→双步办结（confirm-fix→close-visit）→backfill 回填产 draft→知识管道发布=经验资产化（老师傅经验沉淀进本体，不卖替代人）。",
    link: "../../factory/console/index.html#/workorder", linkText: "深链：A 控制台设备工单" },
  { no: "7", title: "F-13 现场加包", ui: false,
    talk: "口播+外部脚本：当场新增未预置场景包走 scripts/accept_scenepack（控制面代码哈希前后不变=机器判据）；本页不内嵌该操作。",
    link: "" },
  { no: "8", title: "私有化断网部署", ui: false,
    talk: "口播+外部脚本：deploy/install.sh 离线四步（wheelhouse 75 件）；断网环境规则替身跑通；本页不内嵌 Docker 操作。",
    link: "" },
  { no: "9", title: "评测与审计", ui: false,
    talk: "口播+终端：bash scripts/gate.sh（31 项）与 .venv/bin/python scripts/accept_final.py（一条命令验收）；黄金集三态报告带 n/分母；口径=规则替身（非模型判定）不冒充真模型效果（铁律 9）。",
    link: "" },
  { no: "9.5", title: "影子模式高潮（UI 可演）", ui: true,
    account: "admin_1（shadow:promote）",
    talk: "话术：exports/ 现成 9 份影子报告（合成演示数据）→B 控制台影子区 promote→未达标 hold 如实 422→达标+管理员确认切换=「达标才切正式」数字闸门。",
    link: "../console/index.html#/shadow", linkText: "深链：B 控制台影子模式" },
  { no: "9.6", title: "数据飞轮双现场（UI 可演）", ui: true,
    account: "knowledge_engineer_1（A 飞轮）",
    talk: "话术：A 飞轮=问答拒答→补录工单→补录发布后同题 retest 绿（A 控制台知识管道区）；B 飞轮=badcase→知识缺口→补词→回归绿（口播 run_eval）。",
    link: "../../factory/console/index.html#/knowledge", linkText: "深链：A 控制台补录工单" },
  { no: "10", title: "收尾+TCO", ui: false,
    talk: "口播+引用文档：诚实矩阵复核→底座 v1.4.0 语义化承诺→TCO 三档对比（按办结计费 vs 按件+平台费 vs 坐席制；合成参数强制标注）→「已验证解决」话术→一套底座两个独立产品。",
    link: "" },
];
var KEY = "fe1_tour_progress";
function loadProgress() {
  try { return JSON.parse(localStorage.getItem(KEY) || "{}"); } catch (e) { return {}; }
}
function saveProgress(p) { localStorage.setItem(KEY, JSON.stringify(p)); }
function render() {
  var prog = loadProgress();
  var active = 0;
  for (var i = 0; i < SCENES.length; i++) if (prog[SCENES[i].no]) active = i + 1;
  var el = document.getElementById("scenes");
  el.innerHTML = "";
  SCENES.forEach(function (s, i) {
    var d = document.createElement("div");
    d.className = "scene" + (prog[s.no] ? " done" : "") + (i === Math.min(active, SCENES.length - 1) ? " active" : "");
    var html = "<h3><label><input type='checkbox' data-no='" + s.no + "' " + (prog[s.no] ? "checked" : "") +
      "> 幕 " + s.no + "：" + s.title + "</label> " +
      (s.ui ? '<span class="badge ok">UI 可演</span>' : '<span class="badge warn">口播指引</span>') + "</h3>" +
      "<p>" + s.talk + "</p>";
    if (s.account) html += "<p class='hint'>演示账号：" + s.account + "</p>";
    if (s.link) html += "<p><a href='" + s.link + "' target='_blank'>" + s.linkText + " ↗</a></p>";
    d.innerHTML = html;
    el.appendChild(d);
  });
  el.querySelectorAll("input[type=checkbox]").forEach(function (cb) {
    cb.addEventListener("change", function () {
      var p = loadProgress();
      if (cb.checked) p[cb.getAttribute("data-no")] = 1; else delete p[cb.getAttribute("data-no")];
      saveProgress(p); render();
    });
  });
}
document.getElementById("prev").addEventListener("click", function () { window.scrollBy(0, -400); });
document.getElementById("next").addEventListener("click", function () {
  var p = loadProgress();
  for (var i = 0; i < SCENES.length; i++) if (!p[SCENES[i].no]) { p[SCENES[i].no] = 1; break; }
  saveProgress(p); render();
});
document.getElementById("reset").addEventListener("click", function () { saveProgress({}); render(); });
render();
