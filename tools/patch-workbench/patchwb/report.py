"""差分报告：单个 HTML（离线可开）、任务 CSV 和完整 JSON。"""
from __future__ import annotations

import csv
import io
import json

from .tasks import LISTS

TEXT_ROWS = 4000


def tasks_csv(tasks):
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(['清单', '编号', '把握', '领域', '标题', '要做的事', '理由', '涉及数量', '涉及编号', '本地文件', '线上', '首次出现', '已忽略'])
    for t in tasks:
        e = t['evidence']
        local = [*e.get('成图', []), *e.get('处理稿', []), *e.get('原片', []), *e.get('文件', [])]
        writer.writerow([guard(v) for v in (
            t['list'], t['id'], '确定' if t['certain'] else '待确认', '、'.join(t['domains']), t['title'], t['action'],
            '；'.join(t['reasons']), len(t['entities']), ' '.join(x['key'] for x in t['entities']), ' | '.join(local),
            ' | '.join([*e.get('线上', []), *e.get('线上图片', [])]), t.get('firstSeen', ''), t.get('ignored') or '')])
    return buffer.getvalue()


def guard(value):
    """名字以等号等开头时，表格软件会当公式执行，前面加撇号。"""
    text = str(value)
    return "'" + text if text[:1] in ('=', '+', '-', '@', '\t', '\r') else text


def slim(diffs):
    out = []
    for d in diffs.values():
        rows = d['entities'][:TEXT_ROWS]
        out.append({**d, 'total': len(d['entities']), 'entities': [
            [e['key'], e['kind'], e['category'], e['name'], '、'.join(e['aspects']),
             [[f['name'], f['old'], f['new']] for f in e['fields'][:6]]] for e in rows]})
    return out


def html(summary, tasks, result, diffs, overview, checks):
    data = dict(summary=summary, lists=LISTS, tasks=tasks, diffs=slim(diffs), sheets=overview, checks=checks,
                closed=[[r['domain'], r['key'], r['name'], '；'.join(r['reasons'])] for r in result['closed']][:TEXT_ROWS],
                outside=[[r['domain'], r['key'], r['name'], r['reason']] for r in result['outside']][:TEXT_ROWS],
                totals=dict(closed=len(result['closed']), outside=len(result['outside'])))
    text = json.dumps(data, ensure_ascii=False, separators=(',', ':'), default=str)
    text = text.replace('<', '\\u003c').replace('\u2028', '\\u2028').replace('\u2029', '\\u2029')
    return PAGE.replace('/*DATA*/', text)


PAGE = '''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>版本更新待办</title>
<style>
:root{color-scheme:light dark;--bg:#f6f5f2;--card:#fff;--ink:#23262b;--soft:#6a6f78;--line:#dfdcd5;--accent:#1f6f78;--tint:#e4f0f0;--warn:#9a5b12;--bad:#a63a32}
@media(prefers-color-scheme:dark){:root{--bg:#17191c;--card:#202327;--ink:#e7e5e0;--soft:#9ba1aa;--line:#34383e;--accent:#7cc4cb;--tint:#23383b;--warn:#e0a860;--bad:#ec8f86}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.6 "Microsoft YaHei UI","PingFang SC","Noto Sans CJK SC",sans-serif}
main{max-width:1240px;margin:auto;padding:28px 20px 64px}
h1{font-size:24px;margin:0 0 4px;font-weight:600}.meta{color:var(--soft);font-size:13px;overflow-wrap:anywhere}
.alert{margin:14px 0 0;padding:10px 14px;border-radius:8px;background:var(--card);border:1px solid var(--bad);color:var(--bad);font-size:14px}
nav{display:flex;flex-wrap:wrap;gap:6px;margin:20px 0 14px}
nav button{font:inherit;color:var(--ink);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:7px 14px;cursor:pointer}
nav button b{margin-left:6px;font-variant-numeric:tabular-nums;color:var(--accent)}nav button[aria-selected=true]{background:var(--tint);border-color:var(--accent)}
nav i{width:1px;background:var(--line);margin:4px 6px}
button:focus-visible,input:focus-visible,summary:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
input,select{font:inherit;color:inherit;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:7px 12px}
.tools{display:flex;gap:8px;margin-bottom:12px}.tools input{flex:1;min-width:0}
article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 18px;margin-bottom:10px}
article header{display:flex;flex-wrap:wrap;gap:4px 10px;align-items:baseline}article h2{font-size:16px;margin:0;font-weight:600;overflow-wrap:anywhere}
.tag{font-size:12px;color:var(--soft);white-space:nowrap}.tag.warn{color:var(--warn)}article p{margin:4px 0 0}.do{color:var(--accent)}
details{margin-top:8px;font-size:13px}summary{cursor:pointer;color:var(--soft)}dl{display:grid;grid-template-columns:max-content 1fr;gap:2px 14px;margin:8px 0 0}
dt{color:var(--soft)}dd{margin:0;overflow-wrap:anywhere}code{font:12.5px/1.5 Consolas,"Microsoft YaHei UI",monospace}
.scroll{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:10px;margin-bottom:18px}
table{border-collapse:collapse;width:100%;font-size:13.5px}th,td{text-align:left;vertical-align:top;padding:7px 12px;border-bottom:1px solid var(--line)}
th{color:var(--soft);font-weight:500;white-space:nowrap}tr:last-child td{border-bottom:0}td.n{font-variant-numeric:tabular-nums;white-space:nowrap}td.wide{min-width:260px;overflow-wrap:anywhere;white-space:pre-line}
del{color:var(--bad);text-decoration-thickness:1px}ins{color:var(--accent);text-decoration:none}h3{font-size:16px;margin:22px 0 8px}.none{color:var(--soft);padding:26px 0;text-align:center}
</style></head><body><main><h1 id="title"></h1><div class="meta" id="meta"></div><div id="alert"></div>
<nav id="tabs" role="tablist"></nav><div class="tools"><input id="find" type="search" placeholder="筛选" aria-label="筛选"><select id="domain" aria-label="领域"></select></div><section id="view"></section></main>
<script type="application/json" id="data">/*DATA*/</script>
<script>
const D=JSON.parse(document.getElementById('data').textContent),$=id=>document.getElementById(id);
const el=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text!=null)n.textContent=text;return n};
const S=D.summary;$('title').textContent=S.old.label+' → '+S.new.label;
$('meta').textContent=[S.old.build+' → '+S.new.build,'线上盘点 '+(S.liveAsOf||'无').slice(0,16).replace('T',' ')+' UTC','生成于 '+S.at.slice(0,16).replace('T',' ')].join('　');
for(const text of S.problems)$('alert').append(el('div','alert',text));
const open=t=>!t.ignored,tabs=[...D.lists.map(n=>[n,D.tasks.filter(t=>t.list===n&&open(t)).length]),null,['差分',D.diffs.reduce((n,d)=>n+d.total,0)],['已闭环',D.totals.closed],['范围外',D.totals.outside],['互核',D.checks.length]];
let tab=(tabs.find(t=>t&&t[1]&&D.lists.includes(t[0]))||['差分'])[0];
for(const d of ['全部领域',...D.diffs.map(d=>d.domain)]){const o=el('option','',d);o.value=d==='全部领域'?'':d;$('domain').append(o)}
for(const t of tabs){if(!t){$('tabs').append(el('i'));continue}const b=el('button','',t[0]);b.type='button';b.role='tab';b.append(el('b','',t[1].toLocaleString()));b.onclick=()=>{tab=t[0];draw()};b.dataset.tab=t[0];$('tabs').append(b)}
const hit=(value,q)=>!q||JSON.stringify(value).toLowerCase().includes(q);
function table(head,rows){const box=el('div','scroll'),t=el('table'),h=el('tr');head.forEach(x=>h.append(el('th','',x)));t.append(h);for(const r of rows){const tr=el('tr');r.forEach(c=>{const td=el('td',typeof c==='number'?'n':'');c instanceof Node?(td.className='wide',td.append(c)):td.textContent=c??'';tr.append(td)});t.append(tr)}box.append(t);return box}
function change(fields){const box=el('div');fields.forEach(([name,a,b],i)=>{if(i)box.append('\\n');box.append(name+'：');if(a!=null&&a!=='')box.append(el('del','',a),' ');if(b!=null&&b!=='')box.append(el('ins','',b))});return box}
function card(t){const a=el('article'),h=el('header');h.append(el('h2','',t.title),el('span','tag',t.domains.join('、')));if(!t.certain)h.append(el('span','tag warn','待确认'));if(t.fresh)h.append(el('span','tag','新出现'));if(t.ignored)h.append(el('span','tag','已忽略：'+t.ignored));h.append(el('span','tag',t.id));a.append(h);
a.append(el('p','',t.reasons.slice(0,4).join('；')+(t.reasons.length>4?' 等 '+t.reasons.length+' 条':'')),el('p','do',t.action));
const d=el('details'),dl=el('dl');d.append(el('summary','',[...new Set(t.entities.map(e=>e.name))].slice(0,3).map(n=>n.slice(0,40)).join('、')+(t.entities.length>3?' 等 '+t.entities.length+' 项':'')));const put=(k,v)=>{dl.append(el('dt','',k));const dd=el('dd');dd.append(el('code','',v));dl.append(dd)};
for(const e of t.entities.slice(0,200))put(e.kind,e.name+'　'+e.key);if(t.entities.length>200)put('其余',(t.entities.length-200)+' 项见 tasks.json');for(const [k,v] of Object.entries(t.evidence))for(const x of v)put(k,x);d.append(dl);a.append(d);return a}
function draw(){const v=$('view'),q=$('find').value.trim().toLowerCase(),dom=$('domain').value;v.textContent='';document.querySelectorAll('nav button').forEach(b=>b.setAttribute('aria-selected',b.dataset.tab===tab));
if(D.lists.includes(tab)){const rows=D.tasks.filter(t=>t.list===tab&&(!dom||t.domains.includes(dom))&&hit(t,q));rows.sort((a,b)=>open(b)-open(a));rows.forEach(t=>v.append(card(t)));if(!rows.length)v.append(el('p','none','没有任务'))}
else if(tab==='差分'){v.append(table(['领域','新增','删除','变更','说明'],D.diffs.map(d=>[d.domain,...(d.comparable?['新增','删除','变更'].map(k=>d.counts[k]):['—','—','—']),[d.comparable?'':'不可比：'+d.reason,...d.notes].filter(Boolean).join('；')])));
for(const d of D.diffs){if(dom&&d.domain!==dom||!d.total)continue;const rows=d.entities.filter(e=>hit(e,q));if(!rows.length)continue;v.append(el('h3','',d.domain+'　'+rows.length+(rows.length>500?'（显示前 500）':'')+(d.total>d.entities.length?'，报告只收录前 '+d.entities.length+' / '+d.total:'')));v.append(table(['变化','分类','名称','方面','内容','编号'],rows.slice(0,500).map(e=>[e[1],e[2],e[3].slice(0,80),e[4],change(e[5]),e[0]])))}
if(!dom){v.append(el('h3','','变化的表　'+D.sheets.changed.length));v.append(table(['表','新增行','删除行','变更行','说明'],D.sheets.changed.filter(s=>hit(s,q)).map(s=>[s.sheet,s.added??'—',s.removed??'—',s.changed??'—',s.reason||''])))}}
else if(tab==='互核')v.append(table(['核对项','结果','说明'],D.checks.map(c=>[c.name,c.result,c.detail])));
else{const key=tab==='已闭环'?'closed':'outside',rows=D[key].filter(r=>(!dom||r[0]===dom)&&hit(r,q));v.append(table(['领域','名称','依据','编号'],rows.slice(0,1000).map(r=>[r[0],r[2].slice(0,80),r[3],r[1]])));if(rows.length>1000||D.totals[key]>D[key].length)v.append(el('p','none','只显示前 '+Math.min(rows.length,1000)+' 条，完整内容在 result.json'))}}
$('find').oninput=draw;$('domain').onchange=draw;draw();
</script></body></html>
'''
