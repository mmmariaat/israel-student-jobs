"""Companies whose job board has a public JSON feed: Greenhouse, Lever (EU), Ashby, Amazon."""
from __future__ import annotations

from ..classify import process_description
from ..common import (Job, SourceResult, clean, date_from_epoch, date_from_text, get_json, is_israel,
                      lines_from_html)


# ------------------------------------------------------------------ Greenhouse
def greenhouse(company: str, cfg: dict) -> SourceResult:
    data = get_json("GET", f"https://boards-api.greenhouse.io/v1/boards/{cfg['board']}/jobs?content=true")
    raw = data.get("jobs", [])
    res = SourceResult(company, expected=None)
    for p in raw:
        offices = " ".join(o.get("location") or o.get("name") or "" for o in p.get("offices", []))
        loc = (p.get("location") or {}).get("name", "")
        if not is_israel(loc, offices):
            continue
        j = Job(company, str(p["id"]), p.get("title", ""), loc or offices, p.get("absolute_url", ""),
                department=", ".join(d.get("name", "") for d in p.get("departments", [])),
                posted=date_from_text(p.get("first_published") or p.get("updated_at") or ""))
        process_description(j, p.get("content", ""))
        res.jobs.append(j)
    res.notes.append(f"{len(raw)} jobs on the whole board, {len(res.jobs)} in Israel")
    return res


# ------------------------------------------------------------------ Lever (EU region)
def lever(company: str, cfg: dict) -> SourceResult:
    host = cfg.get("host", "api.eu.lever.co")
    raw = get_json("GET", f"https://{host}/v0/postings/{cfg['slug']}?mode=json")
    res = SourceResult(company)
    for p in raw:
        cats = p.get("categories") or {}
        locs = cats.get("allLocations") or [cats.get("location", "")]
        loc_text = " / ".join(x for x in locs if x)
        if not is_israel(loc_text, cats.get("location", "")):
            continue
        j = Job(company, p["id"], p.get("text", ""), loc_text, p.get("hostedUrl", ""),
                department=clean(f"{cats.get('department', '')} {cats.get('team', '')}"),
                posted=date_from_epoch(p.get("createdAt")))
        # Lever keeps the description as HTML plus titled lists ("Requirements" etc.): rebuild one HTML document
        full = (p.get("description", "") or p.get("descriptionPlain", "") or "") + "".join(
            f"<h3>{blk.get('text', '')}</h3><ul>{blk.get('content', '')}</ul>" for blk in p.get("lists", [])
        ) + (p.get("additional", "") or "")
        process_description(j, full)
        res.jobs.append(j)
    res.notes.append(f"{len(raw)} jobs on the whole board, {len(res.jobs)} in Israel")
    return res


# ------------------------------------------------------------------ Ashby
def ashby(company: str, cfg: dict) -> SourceResult:
    data = get_json("GET", f"https://api.ashbyhq.com/posting-api/job-board/{cfg['board']}")
    raw = data.get("jobs", [])
    res = SourceResult(company)
    for p in raw:
        if p.get("isListed") is False:
            continue
        sec = " ".join(s.get("location", "") if isinstance(s, dict) else str(s) for s in p.get("secondaryLocations", []))
        country = ((p.get("address") or {}).get("postalAddress") or {}).get("addressCountry", "")
        if not (is_israel(p.get("location", ""), sec) or country.lower() in ("israel", "il")):
            continue
        j = Job(company, p["id"], p.get("title", ""), clean(p.get("location", "") + (" / " + sec if sec else "")),
                p.get("jobUrl", ""), department=p.get("department") or p.get("team") or "",
                posted=date_from_text(p.get("publishedAt", "")))
        process_description(j, p.get("descriptionHtml") or p.get("descriptionPlain", ""),
                            is_html=bool(p.get("descriptionHtml")))
        res.jobs.append(j)
    res.notes.append(f"{len(raw)} jobs on the whole board, {len(res.jobs)} in Israel")
    return res


# ------------------------------------------------------------------ Amazon
def amazon(company: str, cfg: dict) -> SourceResult:
    res, offset, hits = SourceResult(company), 0, None
    while True:
        data = get_json("GET", "https://www.amazon.jobs/en/search.json",
                        params={"loc_query": "Israel", "country": "ISR", "result_limit": 100, "offset": offset,
                                "sort": "recent"})
        hits = data.get("hits", 0) if hits is None else hits
        posts = data.get("jobs", [])
        if not posts:
            break
        for p in posts:
            j = Job(company, str(p.get("id_icims") or p.get("id")), p.get("title", ""),
                    p.get("normalized_location") or p.get("location", ""),
                    "https://www.amazon.jobs" + p.get("job_path", ""),
                    department=p.get("job_category", ""), posted=date_from_text(clean(p.get("posted_date", ""))))
            basic, pref = p.get("basic_qualifications", ""), p.get("preferred_qualifications", "")
            req = " ".join(lines_from_html(basic))[:1300]
            if pref:
                req += " | Preferred: " + " ".join(lines_from_html(pref))[:600]
            process_description(j, (p.get("description", "") or "") + (basic or "") + (pref or ""), req_override=req)
            res.jobs.append(j)
        offset += 100
        if offset >= hits:
            break
    res.expected = hits
    return res
