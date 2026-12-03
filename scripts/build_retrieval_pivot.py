#!/usr/bin/env python3
"""按来源 × 命中状态对 4787 条只读检索明细做筛选透视。

产物：
- exports/general_chat_retrieval_pivot.csv  静态交叉汇总（可直接用表格打开）
- docs/data/未归类口语检索筛选透视.html      交互式透视页面（交叉表下钻 + 筛选 + 分页 + 导出）

口径（不混算）：
- strict_hit：AND 精确命中，唯一有效命中
- loose_only：仅 OR 兜底命中（"的/了/吗"虚词噪声），不作数
- no_hit：零命中
"""
from __future__ import annotations

import collections
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "exports" / "general_chat_retrieval_4787.csv"
OUT_CSV = ROOT / "exports" / "general_chat_retrieval_pivot.csv"
OUT_HTML = ROOT / "docs" / "data" / "未归类口语检索筛选透视.html"

STATES = ["strict_hit", "loose_only", "no_hit"]
STATE_ZH = {"strict_hit": "严格命中(有效)", "loose_only": "仅宽松命中(噪声)", "no_hit": "未命中"}
KEEP = ["seq", "source", "case_id", "question", "question_sha256", "status",
        "strict_hit_count", "strict_hit_doc_ids", "loose_hit_count", "loose_hit_doc_ids",
        "fallback", "latency_ms", "error"]


def hit_state(r: dict) -> str:
    if int(r["strict_hit_count"]) > 0:
        return "strict_hit"
    if int(r["loose_hit_count"]) > 0:
        return "loose_only"
    return "no_hit"


def main() -> None:
    rows = list(csv.DictReader(SRC.open(encoding="utf-8")))
    assert len(rows) == 4787, f"期望 4787 行，实际 {len(rows)}"

    sources = sorted({r["source"] for r in rows})
    pivot = {s: collections.Counter() for s in sources}
    status_by_source = {s: collections.Counter() for s in sources}
    lat_by_source = {s: [] for s in sources}
    for r in rows:
        s = r["source"]
        pivot[s][hit_state(r)] += 1
        status_by_source[s][r["status"]] += 1
        lat_by_source[s].append(float(r["latency_ms"]))

    # ---- 静态交叉汇总 CSV ----
    with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source", "严格命中", "仅宽松命中", "未命中", "合计",
                    "严格命中率", "宽松命中率", "status_ok", "status_not_found", "平均耗时ms"])
        for s in sources:
            n = sum(pivot[s][st] for st in STATES)
            w.writerow([s, pivot[s]["strict_hit"], pivot[s]["loose_only"], pivot[s]["no_hit"], n,
                        f"{pivot[s]['strict_hit']/n:.4f}" if n else "0",
                        f"{pivot[s]['loose_only']/n:.4f}" if n else "0",
                        status_by_source[s]["ok"], status_by_source[s]["not_found"],
                        f"{sum(lat_by_source[s])/len(lat_by_source[s]):.2f}" if lat_by_source[s] else "0"])
        totals = collections.Counter()
        for s in sources:
            totals.update(pivot[s])
        n = len(rows)
        w.writerow(["合计", totals["strict_hit"], totals["loose_only"], totals["no_hit"], n,
                    f"{totals['strict_hit']/n:.4f}", f"{totals['loose_only']/n:.4f}",
                    sum(status_by_source[s]["ok"] for s in sources),
                    sum(status_by_source[s]["not_found"] for s in sources),
                    f"{sum(sum(v) for v in lat_by_source.values())/n:.2f}"])

    # ---- 交互 HTML ----
    slim = [{k: r[k] for k in KEEP} for r in rows]
    for r in slim:
        r["hit_state"] = hit_state(r)
    data = json.dumps(slim, ensure_ascii=False, separators=(",", ":"))
    data = data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")

    html = HTML_TEMPLATE
    html = html.replace("__DATA__", data)
    html = html.replace("__SOURCES__", json.dumps(sources, ensure_ascii=False))
    html = html.replace("__STATES__", json.dumps(STATES))
    html = html.replace("__STATE_ZH__", json.dumps(STATE_ZH, ensure_ascii=False))
    OUT_HTML.write_text(html, encoding="utf-8")

    print(f"CSV  : {OUT_CSV.relative_to(ROOT)}")
    print(f"HTML : {OUT_HTML.relative_to(ROOT)}")
    print(f"rows={len(rows)} sources={len(sources)} strict={totals['strict_hit']} "
          f"loose={totals['loose_only']} nohit={totals['no_hit']}")


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>未归类口语检索 · 来源 × 命中状态透视</title>
<style>
  :root{
    --bg:#f7f8fa; --panel:#fff; --text:#1f2329; --muted:#8a9099; --line:#e6e8eb;
    --accent:#2563eb; --accent-soft:#eff4ff; --green:#0f9d58; --amber:#d97706; --red:#dc2626;
    --shadow:0 1px 3px rgba(16,24,40,.06),0 1px 2px rgba(16,24,40,.04);
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
       font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;
       font-size:14px;line-height:1.55}
  .wrap{max-width:1240px;margin:0 auto;padding:28px 20px 60px}
  h1{font-size:22px;margin:0 0 6px;font-weight:650}
  .sub{color:var(--muted);font-size:13px;margin-bottom:22px}
  .cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:18px}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:14px 16px;box-shadow:var(--shadow)}
  .card .k{font-size:12px;color:var(--muted)}
  .card .v{font-size:24px;font-weight:650;margin-top:4px}
  .card .v small{font-size:13px;font-weight:400;color:var(--muted);margin-left:4px}
  .panel{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:18px 20px;
         box-shadow:var(--shadow);margin-bottom:18px}
  .panel h2{font-size:15px;margin:0 0 12px;font-weight:620}
  table{border-collapse:collapse;width:100%}
  th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
  th:first-child,td:first-child{text-align:left}
  thead th{color:var(--muted);font-weight:500;font-size:12px;background:#fafbfc}
  tbody tr:hover{background:#f8faff}
  .cell{cursor:pointer;border-radius:5px;padding:5px 7px;transition:background .15s}
  .cell:hover{background:var(--accent-soft)}
  .cell.sel{background:var(--accent);color:#fff}
  .strict{color:var(--green);font-weight:600}
  .loose{color:var(--amber)}
  .nohit{color:var(--muted)}
  .bar{display:flex;flex-wrap:wrap;gap:10px;align-items:flex-end}
  .fld{display:flex;flex-direction:column;gap:4px}
  .fld label{font-size:12px;color:var(--muted)}
  select,input,button{font:inherit;border:1px solid var(--line);border-radius:7px;padding:7px 10px;background:#fff;color:var(--text)}
  select{min-width:180px}
  input{min-width:240px}
  button{cursor:pointer;background:var(--accent);color:#fff;border-color:var(--accent);font-weight:500}
  button.ghost{background:#fff;color:var(--text);border-color:var(--line)}
  button:hover{opacity:.9}
  .hint{font-size:12px;color:var(--muted);margin-top:10px}
  .tblwrap{overflow:auto;max-height:640px;border:1px solid var(--line);border-radius:8px}
  .detail th{position:sticky;top:0;background:#fafbfc;z-index:1}
  .q{max-width:420px;white-space:normal;word-break:break-word;text-align:left}
  .doc{color:var(--muted);font-size:12px;max-width:180px;overflow:hidden;text-overflow:ellipsis}
  .pager{display:flex;justify-content:space-between;align-items:center;margin-top:12px;font-size:13px;color:var(--muted)}
  .tag{display:inline-block;padding:1px 7px;border-radius:10px;font-size:11px}
  .tag.strict{background:#e7f6ed}.tag.loose{background:#fdf3e2}.tag.nohit{background:#f0f1f2}
  .note{font-size:12px;color:var(--muted);background:#fafbfc;border-left:3px solid var(--accent);
        padding:10px 12px;border-radius:0 6px 6px 0;margin-top:12px}
</style>
</head>
<body>
<div class="wrap">
  <h1>未归类口语检索 · 来源 × 命中状态透视</h1>
  <div class="sub">4787 条有效未归类口语，逐条真实调用只读检索 search_kb。数据快照：exports/general_chat_retrieval_4787.csv</div>

  <div class="cards">
    <div class="card"><div class="k">样本总数</div><div class="v" id="c-total">–</div></div>
    <div class="card"><div class="k">严格命中（有效）</div><div class="v strict" id="c-strict">–</div></div>
    <div class="card"><div class="k">仅宽松命中（噪声）</div><div class="v loose" id="c-loose">–</div></div>
    <div class="card"><div class="k">未命中</div><div class="v" id="c-nohit">–</div></div>
  </div>

  <div class="panel">
    <h2>交叉透视表（点击单元格下钻筛选明细）</h2>
    <table id="pivot"><thead></thead><tbody></tbody></table>
    <div class="note">口径：<b>严格命中</b> = AND 精确匹配，唯一算有效命中；<b>仅宽松命中</b> = OR 兜底靠“的/了/吗”等虚词命中，属噪声，不作数；<b>未命中</b> = 零结果。三者互斥，不混算。</div>
  </div>

  <div class="panel">
    <h2>筛选</h2>
    <div class="bar">
      <div class="fld"><label>来源</label><select id="f-source"><option value="">全部来源</option></select></div>
      <div class="fld"><label>命中状态</label><select id="f-state"><option value="">全部状态</option></select></div>
      <div class="fld"><label>工具状态</label><select id="f-status"><option value="">全部</option><option>ok</option><option>not_found</option></select></div>
      <div class="fld"><label>关键词（匹配问句）</label><input id="f-q" placeholder="输入词，如 优惠 / 核桃"></div>
      <button id="btn-reset" class="ghost">重置</button>
      <button id="btn-export">导出当前筛选 CSV</button>
    </div>
    <div class="hint" id="filter-hint"></div>
  </div>

  <div class="panel">
    <h2>明细（<span id="detail-count">0</span> 条）</h2>
    <div class="tblwrap">
      <table class="detail"><thead><tr>
        <th>#</th><th>来源</th><th>命中状态</th><th>问句</th><th>严格命中文档</th><th>宽松命中文档</th><th>状态</th><th>耗时ms</th>
      </tr></thead><tbody id="detail-body"></tbody></table>
    </div>
    <div class="pager">
      <span id="page-info"></span>
      <span><button id="prev" class="ghost">上一页</button> <button id="next" class="ghost">下一页</button></span>
    </div>
  </div>
</div>

<script>
const DATA = __DATA__;
const SOURCES = __SOURCES__;
const STATES = __STATES__;
const STATE_ZH = __STATE_ZH__;
const STATE_CLASS = {strict_hit:'strict', loose_only:'loose', no_hit:'nohit'};
const PAGE = 50;
const $ = id => document.getElementById(id);
let filters = {source:'', state:'', status:'', q:''};
let page = 1;

function init(){
  $('c-total').textContent = DATA.length.toLocaleString();
  const c = {strict_hit:0,loose_only:0,no_hit:0};
  DATA.forEach(r=>c[r.hit_state]++);
  $('c-strict').innerHTML = c.strict_hit.toLocaleString()+' <small>'+(100*c.strict_hit/DATA.length).toFixed(1)+'%</small>';
  $('c-loose').innerHTML = c.loose_only.toLocaleString()+' <small>'+(100*c.loose_only/DATA.length).toFixed(1)+'%</small>';
  $('c-nohit').innerHTML = c.no_hit.toLocaleString()+' <small>'+(100*c.no_hit/DATA.length).toFixed(1)+'%</small>';
  SOURCES.forEach(s=>$('f-source').add(new Option(s,s)));
  STATES.forEach(s=>$('f-state').add(new Option(STATE_ZH[s],s)));
  buildPivot();
  bind();
  render();
}
function buildPivot(){
  const t=$('pivot');
  const head='<tr><th>来源</th>'+STATES.map(s=>`<th>${STATE_ZH[s]}</th>`).join('')+'<th>合计</th><th>严格命中率</th></tr>';
  t.querySelector('thead').innerHTML=head;
  const cnt={}; SOURCES.forEach(s=>cnt[s]={strict_hit:0,loose_only:0,no_hit:0});
  DATA.forEach(r=>cnt[r.source][r.hit_state]++);
  const tot={strict_hit:0,loose_only:0,no_hit:0};
  let html='';
  SOURCES.forEach(s=>{
    const n=STATES.reduce((a,k)=>a+cnt[s][k],0);
    STATES.forEach(k=>tot[k]+=cnt[s][k]);
    html+=`<tr><td>${s}</td>`+STATES.map(k=>`<td><span class="cell" data-source="${s}" data-state="${k}">${cnt[s][k].toLocaleString()}</span></td>`).join('')+
      `<td>${n.toLocaleString()}</td><td class="strict">${(100*cnt[s].strict_hit/n).toFixed(1)}%</td></tr>`;
  });
  const n=DATA.length;
  html+=`<tr><td><b>合计</b></td>`+STATES.map(k=>`<td><b>${tot[k].toLocaleString()}</b></td>`).join('')+
    `<td><b>${n.toLocaleString()}</b></td><td class="strict"><b>${(100*tot.strict_hit/n).toFixed(1)}%</b></td></tr>`;
  t.querySelector('tbody').innerHTML=html;
  t.querySelectorAll('.cell').forEach(el=>el.addEventListener('click',()=>{
    const s=el.dataset.source, st=el.dataset.state;
    const active=el.classList.contains('sel');
    document.querySelectorAll('.cell.sel').forEach(x=>x.classList.remove('sel'));
    filters.source=active?'':s; filters.state=active?'':st;
    $('f-source').value=filters.source; $('f-state').value=filters.state;
    if(!active) el.classList.add('sel');
    page=1; render();
  }));
}
function bind(){
  $('f-source').onchange=e=>{filters.source=e.target.value;page=1;render()};
  $('f-state').onchange=e=>{filters.state=e.target.value;page=1;render()};
  $('f-status').onchange=e=>{filters.status=e.target.value;page=1;render()};
  let timer; $('f-q').oninput=e=>{clearTimeout(timer);timer=setTimeout(()=>{filters.q=e.target.value.trim().toLowerCase();page=1;render()},200)};
  $('btn-reset').onclick=()=>{
    filters={source:'',state:'',status:'',q:''}; page=1;
    $('f-source').value='';$('f-state').value='';$('f-status').value='';$('f-q').value='';
    document.querySelectorAll('.cell.sel').forEach(x=>x.classList.remove('sel'));render();
  };
  $('prev').onclick=()=>{if(page>1){page--;render()}};
  $('next').onclick=()=>{page++;render()};
  $('btn-export').onclick=exportCsv;
}
function filtered(){
  return DATA.filter(r=>
    (!filters.source||r.source===filters.source)&&
    (!filters.state||r.hit_state===filters.state)&&
    (!filters.status||r.status===filters.status)&&
    (!filters.q||r.question.toLowerCase().includes(filters.q)));
}
function render(){
  const rows=filtered();
  $('detail-count').textContent=rows.length.toLocaleString();
  const parts=[];
  if(filters.source)parts.push('来源='+filters.source);
  if(filters.state)parts.push('状态='+STATE_ZH[filters.state]);
  if(filters.status)parts.push('工具状态='+filters.status);
  if(filters.q)parts.push('关键词="'+filters.q+'"');
  $('filter-hint').textContent=parts.length?('当前筛选：'+parts.join('  ·  ')):'当前未筛选，显示全部';
  const pages=Math.max(1,Math.ceil(rows.length/PAGE));
  page=Math.min(page,pages);
  const slice=rows.slice((page-1)*PAGE,page*PAGE);
  $('detail-body').innerHTML=slice.map((r,i)=>`<tr>
    <td>${(page-1)*PAGE+i+1}</td><td>${r.source}</td>
    <td><span class="tag ${STATE_CLASS[r.hit_state]}">${STATE_ZH[r.hit_state]}</span></td>
    <td class="q" title="${r.question_sha256}">${escapeHtml(r.question)}</td>
    <td class="doc" title="${r.strict_hit_doc_ids}">${r.strict_hit_doc_ids||'–'}</td>
    <td class="doc" title="${r.loose_hit_doc_ids}">${r.loose_hit_doc_ids||'–'}</td>
    <td>${r.status}</td><td>${r.latency_ms}</td></tr>`).join('');
  $('page-info').textContent=`第 ${page} / ${pages} 页 · 每页 ${PAGE} 条`;
  $('prev').disabled=page<=1; $('next').disabled=page>=pages;
}
function escapeHtml(s){return String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]))}
function exportCsv(){
  const rows=filtered();
  const cols=['seq','source','case_id','question','question_sha256','status','strict_hit_count','strict_hit_doc_ids','loose_hit_count','loose_hit_doc_ids','fallback','latency_ms','error'];
  const esc=v=>'"'+String(v==null?'':v).replace(/"/g,'""')+'"';
  const csv='\ufeff'+[cols.join(',')].concat(rows.map(r=>cols.map(c=>esc(r[c])).join(','))).join('\r\n');
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));
  a.download='general_chat_filtered_'+rows.length+'.csv'; a.click(); URL.revokeObjectURL(a.href);
}
init();
</script>
</body>
</html>"""


if __name__ == "__main__":
    main()
