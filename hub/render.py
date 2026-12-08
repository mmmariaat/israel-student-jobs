"""Writes docs/index.html (searchable page), docs/jobs.csv and docs/new_this_week.md."""
from __future__ import annotations

import csv
import json
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

DOCS = Path(__file__).resolve().parent.parent / "docs"
CATEGORY_ORDER = {"Student / Intern": 0, "New Grad / Junior": 1, "Unclear - check": 2, "Experienced": 3}
NEW_DAYS = 7


def _sorted(jobs: dict[str, dict]) -> list[dict]:
    rows = list(jobs.values())
    rows.sort(key=lambda r: (r["status"] != "open", CATEGORY_ORDER.get(r["category"], 9),
                             -int((r["first_seen"] or "0").replace("-", "") or 0), r["company"]))
    return rows


def write_csv(rows: list[dict]) -> None:
    cols = ["first_seen", "posted", "company", "title", "category", "location", "years", "requirements", "url", "status"]
    with open(DOCS / "jobs.csv", "w", newline="", encoding="utf-8-sig") as f:  # BOM so Excel reads Hebrew/UTF-8
        w = csv.writer(f)
        w.writerow(["Date found", "Date published", "Company", "Title", "Category", "Location", "Years of experience",
                    "Requirements", "Link", "Status"])
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])


LABEL = {"Student / Intern": "🎓 Student / Intern", "New Grad / Junior": "🌱 Entry level",
         "Unclear - check": "❓ Check requirements"}


def write_digest(rows: list[dict]) -> None:
    """WhatsApp-ready text of this week's new roles, newest first inside each level."""
    since = (date.today() - timedelta(days=NEW_DAYS)).isoformat()
    fresh = [r for r in rows if r["status"] == "open" and r["first_seen"] >= since and r["category"] in LABEL]
    fresh.sort(key=lambda r: r["first_seen"], reverse=True)
    lines = [f"*🆕 New student & entry-level roles in Israel*", f"_{date.today().isoformat()} · {len(fresh)} roles_"]
    for cat, label in LABEL.items():
        group = [r for r in fresh if r["category"] == cat]
        if group:
            lines += ["", f"*{label}* ({len(group)})"]
            for r in group:
                years = f" · 🎓 {r['years']} yrs" if r.get("years") else ""
                lines += ["", f"• *{r['company']}* – {r['title']}", f"   📍 {r['location']}{years} · 📅 {r['first_seen']}",
                          f"   🔗 {r['url']}"]
    if not fresh:
        lines += ["", "No new student / entry-level roles this week."]
    (DOCS / "new_this_week.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_html(rows: list[dict], coverage: list[dict], updated: str) -> None:
    slim = [{k: r.get(k, "") for k in ("company", "title", "location", "url", "department", "posted", "requirements",
                                       "years", "category", "first_seen", "status")} for r in rows]
    data = json.dumps({"jobs": slim, "coverage": coverage, "updated": updated, "newDays": NEW_DAYS},
                      ensure_ascii=False).replace("</", "<\\/")
    (DOCS / "index.html").write_text(HTML.replace("__DATA__", data), encoding="utf-8")


def render(store_jobs: dict[str, dict], coverage: list[dict]) -> None:
    DOCS.mkdir(exist_ok=True)
    rows = _sorted(store_jobs)
    write_csv(rows)
    write_digest(rows)
    write_html(rows, coverage, datetime.now(ZoneInfo("Asia/Jerusalem")).strftime("%Y-%m-%d %H:%M"))


HTML = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Student &amp; Entry-Level Jobs in Israel</title>
<meta name="description" content="Daily-updated table of student, intern and entry-level roles at top tech companies in Israel.">
<style>
:root{--bg:#f6f7fb;--surface:#fff;--fg:#141a2a;--mut:#667085;--line:#e6e9f0;--head:#f0f2f8;--acc:#4f46e5;--acc-soft:#eef0ff;
--ok:#12805c;--ok-soft:#e6f6ef;--warn:#9a5b00;--warn-soft:#fff4de;--bad:#b42318;--shadow:0 1px 2px rgba(16,24,40,.06),0 1px 3px rgba(16,24,40,.08);--r:14px}
@media(prefers-color-scheme:dark){:root{--bg:#0d111a;--surface:#161b27;--fg:#e8ebf3;--mut:#9aa4b8;--line:#262d3d;--head:#1d2333;--acc:#8b93ff;--acc-soft:#212654;
--ok:#4fd1a1;--ok-soft:#112a22;--warn:#f2b45c;--warn-soft:#2e2411;--bad:#ff8f84;--shadow:none}}
*{box-sizing:border-box}body{margin:0;font:14.5px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Inter,system-ui,sans-serif;background:var(--bg);color:var(--fg)}
a{color:inherit;text-decoration:none}.wrap{max-width:1180px;margin:0 auto;padding:0 18px}
.top{background:linear-gradient(135deg,#4338ca,#7c3aed 60%,#db2777);color:#fff;padding:28px 0 56px}
.top h1{margin:0 0 4px;font-size:clamp(1.5rem,4vw,2.1rem);letter-spacing:-.02em;line-height:1.15}.top p{margin:0;opacity:.9}
.row{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px;align-items:center}
.btn{display:inline-flex;gap:6px;align-items:center;padding:9px 15px;border-radius:10px;border:1px solid rgba(255,255,255,.4);background:rgba(255,255,255,.15);color:#fff;font:inherit;font-weight:700;font-size:.88rem;cursor:pointer}
.btn:hover{background:rgba(255,255,255,.28)}.btn.wa{background:#25d366;border-color:#25d366;color:#052e16}.btn.wa:hover{background:#3ae077}
.upd{font-size:.82rem;opacity:.85}
.stats{display:flex;flex-wrap:wrap;gap:10px;margin-top:-34px}
.stat{flex:1 1 130px;background:var(--surface);border:2px solid transparent;border-radius:var(--r);box-shadow:var(--shadow);padding:11px 15px;cursor:pointer;text-align:left;font:inherit;color:inherit}
.stat b{display:block;font-size:1.55rem;line-height:1.1}.stat span{color:var(--mut);font-size:.82rem}.stat.on{border-color:var(--acc);background:var(--acc-soft)}
button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible{outline:3px solid var(--acc);outline-offset:2px}
.banner{margin:14px 0;border-radius:var(--r);padding:10px 16px;background:var(--surface);box-shadow:var(--shadow)}
.banner.ok{background:var(--ok-soft);color:var(--ok)}.banner.bad{background:var(--warn-soft);color:var(--warn)}
.banner summary{cursor:pointer;font-weight:600;list-style:none}.banner summary::-webkit-details-marker{display:none}
.cov{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:8px;margin-top:10px;color:var(--fg)}
.chip{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--ok);border-radius:10px;padding:7px 11px;font-size:.83rem}
.chip.INCOMPLETE,.chip.SUSPICIOUS{border-left-color:var(--warn)}.chip.BLOCKED,.chip.FAILED{border-left-color:var(--bad)}.chip small{display:block;color:var(--mut)}
.bar{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px;margin:14px 0 6px}
@media(max-width:700px){.bar{grid-template-columns:1fr 1fr}.bar .q{grid-column:1/-1}}
input[type=search],select{width:100%;padding:10px 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--fg);font:inherit}
.toggles{display:flex;flex-wrap:wrap;gap:6px 18px;margin:6px 2px;color:var(--mut);font-size:.88rem}
.toggles label{display:flex;gap:6px;align-items:center;cursor:pointer}.toggles input{accent-color:var(--acc);width:15px;height:15px}
.count{margin:10px 2px;color:var(--mut);display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}.count button{background:none;border:0;color:var(--acc);font:inherit;cursor:pointer;padding:0}
.tablebox{background:var(--surface);border-radius:var(--r);box-shadow:var(--shadow);overflow:auto;border:1px solid var(--line)}
table{width:100%;border-collapse:collapse;min-width:760px}
th{position:sticky;top:0;background:var(--head);text-align:left;font-size:.74rem;text-transform:uppercase;letter-spacing:.05em;color:var(--mut);padding:10px 12px;white-space:nowrap;user-select:none}
th.s{cursor:pointer}th.s:hover{color:var(--fg)}th .ar{opacity:.9;color:var(--acc)}
td{padding:10px 12px;border-top:1px solid var(--line);vertical-align:top}tr.r:hover td{background:var(--acc-soft)}tr.closed td{opacity:.5}
.lvl{display:inline-block;padding:2px 10px;border-radius:99px;font-size:.74rem;font-weight:700;white-space:nowrap}
.k0{background:var(--ok-soft);color:var(--ok)}.k1{background:var(--acc-soft);color:var(--acc)}.k2{background:var(--warn-soft);color:var(--warn)}.k3{background:var(--head);color:var(--mut)}
.new{font-size:.66rem;font-weight:800;letter-spacing:.05em;text-transform:uppercase;color:#fff;background:#e11d74;border-radius:6px;padding:1px 6px;margin-left:6px;vertical-align:1px}
.t a{font-weight:650}.t a:hover{color:var(--acc);text-decoration:underline}.t small{display:block;color:var(--mut)}
.tg{background:none;border:0;color:var(--acc);font:inherit;font-size:.82rem;font-weight:600;cursor:pointer;padding:0;margin-top:2px}
tr.d td{background:var(--head);color:var(--mut);font-size:.86rem;padding:10px 16px;border-top:0}
.go{font-weight:700;color:var(--acc);white-space:nowrap}
.more{display:block;margin:18px auto;padding:10px 24px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--fg);font:inherit;font-weight:600;cursor:pointer}
.empty{text-align:center;padding:50px 10px;color:var(--mut)}footer{margin:30px 0;color:var(--mut);font-size:.8rem;text-align:center}
@media(max-width:760px){.hm{display:none}}
</style></head><body>
<div class="top"><div class="wrap">
 <h1>Student &amp; Entry-Level Jobs in Israel</h1>
 <p>Internships, student roles and entry-level positions at leading tech companies, refreshed every day.</p>
 <div class="row"><button class="btn wa" id="cpNew">💬 Copy NEW this week for WhatsApp</button>
  <button class="btn wa" id="cpList">💬 Copy current list for WhatsApp</button>
  <a class="btn" href="jobs.csv" download>⬇ Excel / CSV</a><span class="upd">Updated <span id="upd"></span> (Israel time)</span></div>
</div></div>
<div class="wrap">
 <div class="stats" id="stats"></div>
 <details class="banner" id="banner"><summary id="bsum"></summary><div class="cov" id="cov"></div></details>
 <div class="bar"><input class="q" type="search" id="q" placeholder="Search role, company, skill..." aria-label="Search">
  <select id="company" aria-label="Company"><option value="">All companies</option></select>
  <select id="city" aria-label="Location"><option value="">All locations</option></select></div>
 <div class="toggles"><label><input type="checkbox" id="onlynew"> New in the last <span id="nd"></span> days</label>
  <label><input type="checkbox" id="exp"> Include experienced roles</label><label><input type="checkbox" id="closed"> Include closed roles</label></div>
 <div class="count"><span id="count"></span><button id="reset">Reset filters</button></div>
 <div class="tablebox"><table><thead><tr>
  <th class="s" data-k="cat">Level<span class="ar"></span></th><th class="s" data-k="title">Role<span class="ar"></span></th>
  <th class="s" data-k="company">Company<span class="ar"></span></th><th class="s hm" data-k="city">Location<span class="ar"></span></th>
  <th class="s hm" data-k="years">Years<span class="ar"></span></th><th class="s" data-k="date">Found<span class="ar"></span></th><th></th></tr></thead>
  <tbody id="rows"></tbody></table></div>
 <div class="empty" id="empty" hidden>No roles match these filters.</div><button class="more" id="more" hidden></button>
 <footer>Data comes straight from each company's careers site - always confirm details on the company's page before applying.</footer>
</div>
<script>
const D=__DATA__;
const CATS=["Student / Intern","New Grad / Junior","Unclear - check","Experienced"];
const K={"Student / Intern":"k0","New Grad / Junior":"k1","Unclear - check":"k2","Experienced":"k3"};
const LABEL={"Student / Intern":"Student / Intern","New Grad / Junior":"Entry level","Unclear - check":"Check requirements","Experienced":"Experienced"};
const EMO={"Student / Intern":"🎓","New Grad / Junior":"🌱","Unclear - check":"❓","Experienced":"💼"};
const $=id=>document.getElementById(id);
const esc=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const safeUrl=u=>/^https?:\/\//i.test(u)?u:"#";
const since=new Date(Date.now()-D.newDays*864e5).toISOString().slice(0,10);
const dateOf=j=>j.first_seen||j.posted||"";
const isNew=j=>j.first_seen>=since;
function city(l){l=(l||"").trim();if(!l)return"Not stated";
 if(/tel[ -]?aviv/i.test(l))return"Tel Aviv";if(/pet[ae]h/i.test(l))return"Petah Tikva";if(/yok?neam|yoqneam/i.test(l))return"Yokneam";
 if(/kiryat[ -]?gat/i.test(l))return"Kiryat Gat";if(/jerusalem/i.test(l))return"Jerusalem";if(/haifa/i.test(l))return"Haifa";
 if(/ramat[ -]?gan/i.test(l))return"Ramat Gan";if(/herzliya/i.test(l))return"Herzliya";if(/rehovot/i.test(l))return"Rehovot";
 if(/^\d+\s+locations?/i.test(l))return"Multiple locations";return l.split(/[,;\/]/)[0].trim()||l}
D.jobs.forEach(j=>j.city=city(j.location));
$("upd").textContent=D.updated;$("nd").textContent=D.newDays;
const uniq=a=>[...new Set(a)].sort();
uniq(D.jobs.map(j=>j.company)).forEach(c=>$("company").insertAdjacentHTML("beforeend",`<option>${esc(c)}</option>`));
uniq(D.jobs.map(j=>j.city)).forEach(c=>$("city").insertAdjacentHTML("beforeend",`<option>${esc(c)}</option>`));
const bad=D.coverage.filter(c=>c.status!=="OK");
$("banner").className="banner "+(bad.length?"bad":"ok");
$("bsum").textContent=bad.length?`⚠ ${bad.map(b=>b.company).join(", ")} could not be fully read - jobs there may be missing. Details`:`✓ All ${D.coverage.length} company sources were read completely. Details`;
D.coverage.slice().sort((a,b)=>(a.status==="OK")-(b.status==="OK")||a.company.localeCompare(b.company)).forEach(c=>{
 const st=c.status.split(" ")[0],cnt=c.site_reports!=null?`site reports ${c.site_reports}, we read ${c.scanned}`:`${c.israel_jobs} Israel jobs`;
 $("cov").insertAdjacentHTML("beforeend",`<div class="chip ${st}"><b>${esc(c.company)}</b> · ${esc(c.status)}<small>${esc(cnt)}</small>${c.message?`<small>${esc(c.message)}</small>`:""}</div>`)});
const DEF=["Student / Intern","New Grad / Junior","Unclear - check"];
const S={cats:new Set(DEF),shown:80,key:"date",dir:-1};
function load(){const p=new URLSearchParams(location.hash.slice(1));
 $("q").value=p.get("q")||"";$("company").value=p.get("co")||"";$("city").value=p.get("city")||"";
 $("onlynew").checked=p.get("new")==="1";$("closed").checked=p.get("closed")==="1";
 S.cats=new Set(p.get("cat")?p.get("cat").split("|").filter(Boolean):DEF);$("exp").checked=S.cats.has("Experienced");
 if(p.get("sort")){S.key=p.get("sort");S.dir=p.get("dir")==="1"?1:-1}}
function save(){const p=new URLSearchParams();
 if($("q").value)p.set("q",$("q").value);if($("company").value)p.set("co",$("company").value);if($("city").value)p.set("city",$("city").value);
 if($("onlynew").checked)p.set("new","1");if($("closed").checked)p.set("closed","1");
 if([...S.cats].sort().join()!==[...DEF].sort().join())p.set("cat",[...S.cats].join("|"));
 if(S.key!=="date"||S.dir!==-1){p.set("sort",S.key);if(S.dir===1)p.set("dir","1")}
 history.replaceState(null,"",p.toString()?"#"+p:location.pathname+location.search)}
function filtered(){
 const q=$("q").value.toLowerCase().trim(),co=$("company").value,ci=$("city").value,nw=$("onlynew").checked,cl=$("closed").checked;
 const r=D.jobs.filter(j=>(cl||j.status==="open")&&S.cats.has(j.category)&&(!co||j.company===co)&&(!ci||j.city===ci)&&(!nw||isNew(j))&&
  (!q||(j.title+" "+j.company+" "+j.location+" "+j.requirements+" "+j.department).toLowerCase().includes(q)));
 const val={date:dateOf,cat:j=>CATS.indexOf(j.category),title:j=>j.title.toLowerCase(),company:j=>j.company.toLowerCase(),city:j=>j.city.toLowerCase(),
  years:j=>parseInt(j.years)||(j.years?0:99)}[S.key];
 r.sort((a,b)=>{const x=val(a),y=val(b);return (x<y?-1:x>y?1:0)*S.dir||dateOf(b).localeCompare(dateOf(a))});
 return r}
function stats(){const open=D.jobs.filter(j=>j.status==="open"),n=c=>open.filter(j=>j.category===c).length;
 const fresh=open.filter(j=>isNew(j)&&j.category!=="Experienced").length;
 $("stats").innerHTML=CATS.map(c=>`<button class="stat ${S.cats.has(c)?"on":""}" data-cat="${esc(c)}"><b>${n(c)}</b><span>${EMO[c]} ${esc(LABEL[c])}</span></button>`).join("")+
  `<button class="stat ${$("onlynew").checked?"on":""}" id="newtile"><b>${fresh}</b><span>🆕 New this week</span></button>`}
function render(){save();stats();const r=filtered(),slice=r.slice(0,S.shown);
 $("count").innerHTML=`<span>${r.length} role${r.length===1?"":"s"}</span>`;
 document.querySelectorAll("th.s").forEach(th=>th.querySelector(".ar").textContent=th.dataset.k===S.key?(S.dir===1?" ▲":" ▼"):"");
 $("rows").innerHTML=slice.map((j,i)=>`<tr class="r ${j.status==="closed"?"closed":""}"><td><span class="lvl ${K[j.category]}">${EMO[j.category]} ${esc(LABEL[j.category])}</span></td>
  <td class="t"><a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">${esc(j.title)}</a>${isNew(j)?'<span class="new">New</span>':""}${j.status==="closed"?' <span class="lvl k3">Closed</span>':""}
   <small>${esc(j.department)}</small><button class="tg" data-i="${i}">${j.requirements?"Requirements ▾":""}</button></td>
  <td>${esc(j.company)}</td><td class="hm">${esc(j.location||"Israel")}</td><td class="hm">${esc(j.years)||"-"}</td><td>${esc(dateOf(j))||"-"}</td>
  <td><a class="go" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">Apply →</a></td></tr>
  <tr class="d" id="d${i}" hidden><td colspan="7">${esc(j.requirements)}</td></tr>`).join("");
 $("more").hidden=r.length<=S.shown;$("more").textContent=`Show more (${r.length-S.shown} left)`;$("empty").hidden=r.length>0}
const again=()=>{S.shown=80;render()};
document.addEventListener("click",e=>{
 const t=e.target.closest(".stat");
 if(t){if(t.id==="newtile")$("onlynew").checked=!$("onlynew").checked;else{const c=t.dataset.cat;S.cats.has(c)?S.cats.delete(c):S.cats.add(c);$("exp").checked=S.cats.has("Experienced")}return again()}
 const g=e.target.closest(".tg");if(g){const d=$("d"+g.dataset.i);d.hidden=!d.hidden;return}
 const h=e.target.closest("th.s");if(h){const k=h.dataset.k;S.dir=S.key===k?-S.dir:(k==="date"?-1:1);S.key=k;again()}});
["q","company","city","onlynew","closed"].forEach(id=>$(id).addEventListener("input",again));
$("exp").addEventListener("input",()=>{$("exp").checked?S.cats.add("Experienced"):S.cats.delete("Experienced");again()});
$("more").onclick=()=>{S.shown+=80;render()};
$("reset").onclick=()=>{history.replaceState(null,"",location.pathname);S.key="date";S.dir=-1;load();again()};
// ---- WhatsApp text: newest first inside each level, bold headings, one block per role
function wa(list,title){
 const LIM=45,shown=list.slice(0,LIM);
 let out=`*${title}*\n_${D.updated.slice(0,10)} · ${list.length} role${list.length===1?"":"s"}_\n`;
 for(const c of CATS){const g=shown.filter(j=>j.category===c);if(!g.length)continue;
  out+=`\n*${EMO[c]} ${LABEL[c]}* (${g.length})\n`;
  g.forEach(j=>{out+=`\n• *${j.company}* – ${j.title}${isNew(j)?" 🆕":""}\n   📍 ${j.city}${j.years?` · 🎓 ${j.years} yrs`:""}${dateOf(j)?` · 📅 ${dateOf(j)}`:""}\n   🔗 ${j.url}\n`})}
 if(list.length>LIM)out+=`\n…and ${list.length-LIM} more: ${location.href.split("#")[0]}\n`;
 return out}
async function copy(btn,text){const old=btn.textContent;
 try{await navigator.clipboard.writeText(text);btn.textContent="✓ Copied - paste in WhatsApp"}catch{prompt("Copy this text:",text)}
 setTimeout(()=>btn.textContent=old,2200)}
const byNewest=a=>a.slice().sort((x,y)=>dateOf(y).localeCompare(dateOf(x)));
$("cpNew").onclick=()=>{const r=byNewest(D.jobs.filter(j=>j.status==="open"&&isNew(j)&&j.category!=="Experienced"));
 copy($("cpNew"),r.length?wa(r,"🆕 New student & entry-level roles in Israel"):"No new student / entry-level roles this week.")};
$("cpList").onclick=()=>copy($("cpList"),wa(byNewest(filtered()),"Student & entry-level roles in Israel"));
load();render();
</script></body></html>
"""
