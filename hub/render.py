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
:root{--bg:#f7f6f2;--surface:#fffefa;--fg:#30372f;--mut:#6d7268;--line:#dedfd6;--head:#f2f3ed;--acc:#4c6244;--acc-soft:#e9ede3;--r:10px}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}a{color:inherit;text-decoration:none}button,input,select{font:inherit}.wrap{max-width:1280px;margin:auto;padding:0 40px}
.top{padding:32px 0 24px}.intro{display:flex;flex-direction:column;align-items:center;gap:10px;text-align:center}.top h1{font-family:"Avenir Next","Segoe UI",sans-serif;font-size:36px;font-weight:700;line-height:1.3;letter-spacing:-.7px;margin:0 0 8px}.top p{color:var(--mut);margin:0;font-size:15px}.upd{color:var(--mut);font-size:13px;white-space:nowrap}
.stats{display:grid;grid-template-columns:repeat(6,1fr);gap:10px;margin:0 0 22px}.stat{padding:15px 14px;background:var(--surface);border:1px solid var(--line);border-radius:8px;text-align:left;color:var(--mut);cursor:pointer}.stat b{display:block;font-size:25px;font-weight:500;line-height:1.2;margin-bottom:6px}.stat span{display:block;font-size:14px}.stat small{display:block;font-size:12px;margin-top:3px}.stat.on{color:var(--fg);background:var(--acc-soft);border-color:#a5b29b}.stat:hover{border-color:var(--acc)}
.section-heading{display:flex;align-items:center;justify-content:flex-end;gap:24px;margin:26px 0 18px}.section-heading h2{font-size:17px;font-weight:500;margin:0 0 4px}.section-heading p{margin:0;color:var(--mut);font-size:14px}.actions{display:flex;align-items:center;gap:12px;flex-wrap:wrap}.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;padding:11px 17px;border:1px solid var(--line);border-radius:6px;background:transparent;color:var(--fg);font-size:14px;cursor:pointer;transition:background .15s}.btn:hover{background:var(--acc-soft)}.btn.primary{background:var(--acc);border-color:var(--acc);color:white}.btn.primary:hover{background:#3d5136}.btn:disabled{opacity:.45;cursor:default}.btn svg{width:16px;height:16px}.secondary-actions{display:flex;gap:18px;align-items:center}.text-action{border:0;background:none;padding:0;color:var(--mut);font-size:13px;cursor:pointer}.text-action:hover{color:var(--fg);text-decoration:underline}
.bar{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px;margin:0 0 14px}input[type=search],select{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:6px;background:var(--surface);color:var(--fg);font-size:15px}input::placeholder{color:var(--mut)}.toggles{display:flex;flex-wrap:wrap;gap:10px 24px;color:var(--mut);font-size:14px}.toggles label{display:flex;align-items:center;gap:7px;cursor:pointer}.toggles input{accent-color:var(--acc);width:14px;height:14px}.count{display:flex;align-items:center;justify-content:space-between;margin:22px 0 10px;color:var(--mut);font-size:14px}.count button{border:0;background:none;color:var(--mut);font:inherit;cursor:pointer}.count button:hover{text-decoration:underline}
.tablebox{border:1px solid var(--line);border-radius:8px;overflow:auto;background:var(--surface)}table{border-collapse:collapse;width:100%;table-layout:fixed;min-width:1000px}th{background:var(--head);padding:12px 16px;text-align:left;font-size:12px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--mut);white-space:nowrap;border-bottom:1px solid var(--line)}th.s{cursor:pointer}th .ar{color:var(--acc)}td{padding:14px 16px;border-top:1px solid #eaeae3;vertical-align:top;overflow-wrap:anywhere;font-size:14px}.c{text-align:center}.nw{white-space:nowrap;color:var(--mut);font-size:13px}tr.r:hover td{background:#f7f8f2}tr.closed td{opacity:.5}.lvl{display:inline-block;font-size:13px;font-weight:600;line-height:1.6;padding:3px 8px;border:1px solid var(--line);border-radius:4px;max-width:100%;color:var(--mut);background:transparent}.k2{border-style:dashed;border-color:#a5ad9f}.k0,.k1{background:var(--head);border-color:var(--head);color:var(--acc)}.t a{font-weight:600;font-size:15px;line-height:1.65}.t a:hover,.go:hover{text-decoration:underline}.t small{display:block;color:var(--mut);font-size:12px;margin-top:4px}.co{padding:0;border:0;background:none;color:var(--fg);font:inherit;text-align:left;cursor:pointer}.co:hover{text-decoration:underline}.new{display:inline-block;color:#36512e;background:#e3eddc;font-size:11px;font-weight:700;line-height:1.6;padding:2px 7px;border-radius:4px;letter-spacing:.04em;margin-left:7px;white-space:nowrap;vertical-align:1px}.tg{background:none;border:0;padding:0;margin-top:7px;color:var(--mut);font-size:12px;cursor:pointer}.go{color:var(--acc);font-size:13px;white-space:nowrap}tr.d td{background:var(--head);color:var(--mut);font-size:14px;padding:18px 24px;line-height:1.8;border:0}.more{display:block;margin:22px auto;border:1px solid var(--line);border-radius:6px;padding:10px 25px;background:transparent;color:var(--fg);cursor:pointer}.more[hidden]{display:none}.empty{text-align:center;padding:50px;color:var(--mut)}
.banner{margin:24px 0 0;padding:14px 0;border-top:1px solid var(--line);color:var(--mut);font-size:13px}.banner summary{cursor:pointer}.cov{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:10px;margin-top:15px}.chip{border:1px solid var(--line);border-radius:6px;padding:12px}.chip b{font-weight:500}.chip small{display:block;margin-top:5px}.chip.BLOCKED,.chip.FAILED,.chip.INCOMPLETE,.chip.SUSPICIOUS{border-style:dashed}footer{display:flex;justify-content:space-between;gap:30px;margin:24px 0 30px;color:var(--mut);font-size:12px}footer span:first-child{max-width:650px}.notice{font-size:14px;color:var(--acc);margin:8px 0 0}.notice:empty{display:none}button:focus-visible,a:focus-visible,input:focus-visible,select:focus-visible,summary:focus-visible{outline:2px solid var(--acc);outline-offset:4px}
@media(max-width:1000px){.wrap{padding:0 24px}.intro{display:block}.upd{display:block;margin-top:12px}.section-heading{align-items:flex-start}.actions{justify-content:flex-end}.stats{grid-template-columns:repeat(3,1fr)}}
@media(max-width:600px){.wrap{padding:0 18px}.top{padding:24px 0 20px}.top h1{font-size:30px}.top p{font-size:14px}.stats{grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:20px}.stat{padding:12px}.stat b{font-size:24px}.section-heading{display:block;margin-top:20px}.actions{justify-content:flex-start;margin-top:14px}.btn.primary{width:100%;padding:12px}.secondary-actions{width:100%;justify-content:center;margin:2px 0 6px}.bar{grid-template-columns:1fr 1fr}.bar .q{grid-column:1/-1}.toggles{font-size:13px;gap:9px 14px}.tablebox{margin-right:-18px;border-radius:6px 0 0 6px}table{min-width:740px}.hm{display:none}footer{display:block}footer span{display:block;margin-bottom:10px}}
</style></head><body>
<header class="top"><div class="wrap">
 <div class="intro"><div><h1>Student &amp; entry-level jobs in Israel</h1>
 </div>
 <span class="upd">Last updated <span id="upd"></span> · Israel time</span></div>
</div></header>
<div class="wrap">
 <div class="stats" id="stats"></div>
 <div class="section-heading">
 <div class="actions"><button class="btn primary" id="cpList"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true"><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M15 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h3"/></svg><span>Copy list for WhatsApp</span></button>
 <div class="secondary-actions"><button class="text-action" id="cpNew">Copy new this week</button><a class="text-action" href="jobs.csv" download>Download CSV ↗</a></div></div></div>
 <p class="notice" id="copyStatus" role="status" aria-live="polite"></p>
 <div class="bar"><input class="q" type="search" id="q" placeholder="Search role or company (e.g. software intern)..." aria-label="Search">
  <select id="company" aria-label="Filter by company"><option value="">All companies</option></select>
  <select id="city" aria-label="Location"><option value="">All locations</option></select></div>
 <div class="toggles"><label><input type="checkbox" id="onlynew"> New in the last <span id="nd"></span> days</label>
  <label><input type="checkbox" id="exp"> Include 4+ years roles</label><label><input type="checkbox" id="closed"> Include closed roles</label></div>
 <div class="count"><span id="count"></span><button id="reset">Reset filters</button></div>
 <div class="tablebox"><table><colgroup><col style="width:190px"><col><col style="width:128px"><col class="hm" style="width:160px"><col class="hm" style="width:72px"><col style="width:108px"><col style="width:84px"></colgroup><thead><tr>
  <th class="s" data-k="cat">Level<span class="ar"></span></th><th class="s" data-k="title">Role<span class="ar"></span></th>
  <th class="s" data-k="company">Company<span class="ar"></span></th><th class="s hm" data-k="city">Location<span class="ar"></span></th>
  <th class="s hm c" data-k="years">Years<span class="ar"></span></th><th class="s" data-k="date">Found<span class="ar"></span></th><th></th></tr></thead>
  <tbody id="rows"></tbody></table></div>
 <div class="empty" id="empty" hidden>No roles match these filters.</div><button class="more" id="more" hidden></button>
 <details class="banner" id="banner"><summary id="bsum"></summary><div class="cov" id="cov"></div></details>
 <footer><span>Data comes straight from each company's careers site - always confirm details on the company's page before applying.</span></footer>
</div>
<script>
const D=__DATA__;
const LV=[{id:"student",label:"Student / Intern",sub:"students & interns",emo:"🎓",k:"k0"},
 {id:"entry",label:"Entry level",sub:"new grads · 0-1 yrs",emo:"🌱",k:"k1"},
 {id:"mid",label:"2-3 years",sub:"early career",emo:"📈",k:"k4"},
 {id:"exp",label:"4+ years",sub:"experienced",emo:"💼",k:"k3"},
 {id:"check",label:"Check requirements",sub:"not stated clearly",emo:"❓",k:"k2"}];
const LVM=Object.fromEntries(LV.map(l=>[l.id,l]));
const SEN=/\b(senior|sr\.?|staff|principal|lead|manager|head of|director|vp|chief|architect|expert|fellow|team leader)(?=\W|$)/i;
function level(j){const n=parseInt(j.years),c=j.category;
 if(c==="Student / Intern")return"student";if(c==="New Grad / Junior")return"entry";
 if(c==="Experienced")return(n>=2&&n<=3&&!SEN.test(j.title))?"mid":"exp";
 if(n===2||n===3)return"mid";if(n>=4)return"exp";return"check"}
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
D.jobs.forEach(j=>{j.city=city(j.location);j.lv=level(j);j.hay=(j.title+" "+j.company+" "+j.department+" "+j.city).toLowerCase()});
$("upd").textContent=D.updated;$("nd").textContent=D.newDays;
const uniq=a=>[...new Set(a)].sort();
const openN={};D.jobs.forEach(j=>{if(j.status==="open")openN[j.company]=(openN[j.company]||0)+1});
uniq(D.jobs.map(j=>j.company)).forEach(c=>$("company").insertAdjacentHTML("beforeend",`<option value="${esc(c)}">${esc(c)} (${openN[c]||0})</option>`));
uniq(D.jobs.map(j=>j.city)).forEach(c=>$("city").insertAdjacentHTML("beforeend",`<option>${esc(c)}</option>`));
const bad=D.coverage.filter(c=>c.status!=="OK");
$("banner").className="banner "+(bad.length?"bad":"ok");
$("bsum").textContent=bad.length?`⚠ ${bad.map(b=>b.company).join(", ")} could not be fully read - jobs there may be missing. Details`:`✓ All ${D.coverage.length} company sources were read completely. Details`;
D.coverage.slice().sort((a,b)=>(a.status==="OK")-(b.status==="OK")||a.company.localeCompare(b.company)).forEach(c=>{
 const st=c.status.split(" ")[0],cnt=c.site_reports!=null?`site reports ${c.site_reports}, we read ${c.scanned}`:`${c.israel_jobs} Israel jobs`;
 $("cov").insertAdjacentHTML("beforeend",`<div class="chip ${st}"><b>${esc(c.company)}</b> · ${esc(c.status)}<small>${esc(cnt)}</small>${c.message?`<small>${esc(c.message)}</small>`:""}</div>`)});
const DEF=["student","entry","mid","check"];
const S={cats:new Set(DEF),shown:80,key:"date",dir:-1};
function load(){const p=new URLSearchParams(location.hash.slice(1));
 $("q").value=p.get("q")||"";$("company").value=p.get("co")||"";$("city").value=p.get("city")||"";
 $("onlynew").checked=p.get("new")==="1";$("closed").checked=p.get("closed")==="1";
 S.cats=new Set(p.get("lv")?p.get("lv").split("|").filter(Boolean):DEF);$("exp").checked=S.cats.has("exp");
 if(p.get("sort")){S.key=p.get("sort");S.dir=p.get("dir")==="1"?1:-1}}
function save(){const p=new URLSearchParams();
 if($("q").value)p.set("q",$("q").value);if($("company").value)p.set("co",$("company").value);if($("city").value)p.set("city",$("city").value);
 if($("onlynew").checked)p.set("new","1");if($("closed").checked)p.set("closed","1");
 if([...S.cats].sort().join()!==[...DEF].sort().join())p.set("lv",[...S.cats].join("|"));
 if(S.key!=="date"||S.dir!==-1){p.set("sort",S.key);if(S.dir===1)p.set("dir","1")}
 history.replaceState(null,"",p.toString()?"#"+p:location.pathname+location.search)}
function filtered(){
 const q=$("q").value.toLowerCase().trim(),co=$("company").value,ci=$("city").value,nw=$("onlynew").checked,cl=$("closed").checked;
 const tk=q.split(/\s+/).filter(Boolean);
 const r=D.jobs.filter(j=>(cl||j.status==="open")&&S.cats.has(j.lv)&&(!co||j.company===co)&&(!ci||j.city===ci)&&(!nw||isNew(j))&&
  tk.every(t=>j.hay.includes(t)));
 const val={date:dateOf,cat:j=>LV.findIndex(l=>l.id===j.lv),title:j=>j.title.toLowerCase(),company:j=>j.company.toLowerCase(),city:j=>j.city.toLowerCase(),
  years:j=>parseInt(j.years)||(j.years?0:99)}[S.key];
 r.sort((a,b)=>{const x=val(a),y=val(b);return (x<y?-1:x>y?1:0)*S.dir||dateOf(b).localeCompare(dateOf(a))});
 return r}
function stats(){const open=D.jobs.filter(j=>j.status==="open"),n=id=>open.filter(j=>j.lv===id).length;
 const fresh=open.filter(j=>isNew(j)&&j.lv!=="exp").length;
 $("stats").innerHTML=LV.map(l=>`<button class="stat ${S.cats.has(l.id)?"on":""}" aria-pressed="${S.cats.has(l.id)}" data-cat="${l.id}"><b>${n(l.id)}</b><span>${esc(l.label)}</span><small>${esc(l.sub)}</small></button>`).join("")+
  `<button class="stat ${$("onlynew").checked?"on":""}" id="newtile" aria-pressed="${$("onlynew").checked}"><b>${fresh}</b><span>New this week</span><small>last ${D.newDays} days</small></button>`}
function render(){save();stats();const r=filtered(),slice=r.slice(0,S.shown);
 $("cpList").disabled=!r.length;$("cpList").querySelector("span").textContent=`Copy ${r.length} role${r.length===1?"":"s"} for WhatsApp`;
 $("count").innerHTML=`<span>${r.length} role${r.length===1?"":"s"}</span>`;
 document.querySelectorAll("th.s").forEach(th=>th.querySelector(".ar").textContent=th.dataset.k===S.key?(S.dir===1?" ▲":" ▼"):"");
 $("rows").innerHTML=slice.map((j,i)=>`<tr class="r ${j.status==="closed"?"closed":""}"><td><span class="lvl ${LVM[j.lv].k}" title="${esc(LVM[j.lv].label)}"><span aria-hidden="true">${LVM[j.lv].emo}</span> ${esc(LVM[j.lv].label)}</span></td>
  <td class="t"><a href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">${esc(j.title)}</a>${isNew(j)?'<span class="new">New</span>':""}${j.status==="closed"?' <span class="lvl k3">Closed</span>':""}
   <small>${esc(j.department)}</small><button class="tg" data-i="${i}">${j.requirements?"Requirements ▾":""}</button></td>
  <td><button class="co" data-co="${esc(j.company)}" title="Show only ${esc(j.company)}">${esc(j.company)}</button></td><td class="hm">${esc(j.city==="Not stated"?"Israel":j.location)}</td><td class="hm c">${esc(j.years)||"-"}</td><td class="nw">${esc(dateOf(j))||"-"}</td>
  <td><a class="go" href="${esc(safeUrl(j.url))}" target="_blank" rel="noopener">Apply →</a></td></tr>
  <tr class="d" id="d${i}" hidden><td colspan="7">${esc(j.requirements)}</td></tr>`).join("");
 $("more").hidden=r.length<=S.shown;$("more").textContent=`Show more (${r.length-S.shown} left)`;$("empty").hidden=r.length>0}
const again=()=>{S.shown=80;render()};
document.addEventListener("click",e=>{
 const cb=e.target.closest(".co");if(cb){$("company").value=cb.dataset.co;scrollTo({top:0,behavior:"smooth"});return again()}
 const t=e.target.closest(".stat");
 if(t){if(t.id==="newtile")$("onlynew").checked=!$("onlynew").checked;else{const c=t.dataset.cat;S.cats.has(c)?S.cats.delete(c):S.cats.add(c);$("exp").checked=S.cats.has("exp")}return again()}
 const g=e.target.closest(".tg");if(g){const d=$("d"+g.dataset.i);d.hidden=!d.hidden;return}
 const h=e.target.closest("th.s");if(h){const k=h.dataset.k;S.dir=S.key===k?-S.dir:(k==="date"?-1:1);S.key=k;again()}});
let tm;$("q").addEventListener("input",()=>{clearTimeout(tm);tm=setTimeout(again,120)});
["company","city","onlynew","closed"].forEach(id=>$(id).addEventListener("input",again));
$("exp").addEventListener("input",()=>{$("exp").checked?S.cats.add("exp"):S.cats.delete("exp");again()});
$("more").onclick=()=>{S.shown+=80;render()};
$("reset").onclick=()=>{history.replaceState(null,"",location.pathname);S.key="date";S.dir=-1;load();again()};
// ---- WhatsApp text: newest first inside each level, bold headings, one block per role
function wa(list,title){
 const shown=list;
 let out=`*${title}*\n_${D.updated.slice(0,10)} · ${list.length} role${list.length===1?"":"s"}_\n`;
 for(const l of LV){const g=shown.filter(j=>j.lv===l.id);if(!g.length)continue;
  out+=`\n*${l.emo} ${l.label}* (${g.length})\n`;
  g.forEach(j=>{out+=`\n• *${j.company}* – ${j.title}${isNew(j)?" 🆕":""}\n   📍 ${j.city}${j.years?` · 🎓 ${j.years} yrs`:""}${dateOf(j)?` · 📅 ${dateOf(j)}`:""}\n   🔗 ${j.url}\n`})}

 return out}
async function copy(btn,text){
 try{await navigator.clipboard.writeText(text);$("copyStatus").textContent="Copied. Open WhatsApp and paste your list into a chat."}
 catch{$("copyStatus").textContent="Select and copy the text in the dialog, then paste it into WhatsApp.";prompt("Copy this text for WhatsApp:",text)}
}
const byNewest=a=>a.slice().sort((x,y)=>dateOf(y).localeCompare(dateOf(x)));
$("cpNew").onclick=()=>{const r=byNewest(D.jobs.filter(j=>j.status==="open"&&isNew(j)&&j.lv!=="exp"));
 copy($("cpNew"),r.length?wa(r,"🆕 New student & entry-level roles in Israel"):"No new student / entry-level roles this week.")};
$("cpList").onclick=()=>copy($("cpList"),wa(filtered(),"Opportunities in Israeli tech"));
load();render();
</script></body></html>
"""
