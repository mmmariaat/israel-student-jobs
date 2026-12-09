"""Workday (Marvell, Intel, Medtronic) and Eightfold (NVIDIA, Applied Materials).

Both are queried through the same public JSON endpoints the career sites' own pages use, filtered to
Israel with the site's *own location facet* (not a hand-written city list), so no Israeli city is missed.
If a site answers 403 / a bot challenge we stop and report it as BLOCKED - we never try to bypass it.
"""
from __future__ import annotations

import re
import time

from ..classify import process_description
from ..common import (Blocked, Job, RateLimited, SourceResult, SourceError, date_from_epoch, date_from_posted_text, get_json, log)

PAGE = 20
MAX_PAGES = 100  # safety cap (2000 jobs)


# ------------------------------------------------------------------ Workday
def _israel_facets(facets: list) -> dict[str, list[str]]:
    """Find the facet values that mean 'Israel', whatever the tenant calls its location facet."""
    hits: list[tuple[str, str, str]] = []

    def walk(node, param=None):
        if isinstance(node, dict):
            param = node.get("facetParameter", param)
            if param and "id" in node and re.search(r"israel", node.get("descriptor", ""), re.I):
                hits.append((param, node["descriptor"], node["id"]))
            for v in node.values():
                walk(v, param)
        elif isinstance(node, list):
            for v in node:
                walk(v, param)

    walk(facets)
    exact = [h for h in hits if h[1].strip().lower() == "israel"]  # a country-level facet is the cleanest
    chosen = exact or hits
    out: dict[str, list[str]] = {}
    for param, _, fid in chosen:
        out.setdefault(param, []).append(fid)
    return out


def _wd_base(cfg: dict) -> tuple[str, str]:
    host = cfg["host"]
    return f"https://{host}", f"https://{host}/wday/cxs/{cfg['tenant']}/{cfg['site']}"


def workday(company: str, cfg: dict) -> SourceResult:
    origin, api = _wd_base(cfg)
    hdr = {"Content-Type": "application/json", "Origin": origin, "Referer": f"{origin}/en-US/{cfg['site']}"}
    probe = get_json("POST", f"{api}/jobs", headers=hdr,
                     json={"appliedFacets": {}, "limit": 1, "offset": 0, "searchText": ""})
    facets = _israel_facets(probe.get("facets", []))
    if not facets:
        raise SourceError("could not find an Israel location filter on this Workday site")

    res, seen, total = SourceResult(company), set(), None
    for page in range(MAX_PAGES):
        data = get_json("POST", f"{api}/jobs", headers=hdr,
                        json={"appliedFacets": facets, "limit": PAGE, "offset": page * PAGE, "searchText": ""})
        if total is None:
            total = data.get("total", 0)  # Workday only reports the total on the first page
        posts = data.get("jobPostings", [])
        if not posts:
            break
        for p in posts:
            path = p.get("externalPath", "")
            if not path or path in seen:
                continue
            seen.add(path)
            j = Job(company, path.rsplit("_", 1)[-1] if "_" in path else path, p.get("title", ""),
                    p.get("locationsText", ""), f"{origin}/en-US/{cfg['site']}{path}",
                    posted=date_from_posted_text(p.get("postedOn", "")))
            j.description = path  # remembered for enrich()
            res.jobs.append(j)
        if (page + 1) * PAGE >= total:
            break
        time.sleep(0.5)
    res.expected = total
    res.notes.append(f"filter used: {', '.join(facets)}")
    return res


def workday_enrich(cfg: dict, jobs: list[Job], delay: float = 1.5) -> None:
    _, api = _wd_base(cfg)
    for j in jobs:
        try:
            info = get_json("GET", f"{api}{j.description}").get("jobPostingInfo", {})
        except (Blocked, RateLimited):
            raise                      # refused / rate-limited: stop reading pages for this company
        except Exception as e:  # noqa: BLE001 - one bad page must not lose the job
            log(f"    detail failed for {j.title[:50]}: {e}")
            continue
        j.posted = info.get("startDate") or j.posted
        if info.get("location") and re.match(r"^\d+\s+locations?", j.location, re.I):
            extra = [x for x in info.get("additionalLocations", []) if x]
            j.location = "; ".join([info["location"], *extra])  # replace the useless "3 Locations"
        process_description(j, info.get("jobDescription", ""))
        time.sleep(delay)


# ------------------------------------------------------------------ Eightfold
def eightfold(company: str, cfg: dict) -> SourceResult:
    base, domain = cfg["base"], cfg["domain"]
    res, start, count = SourceResult(company), 0, None
    seen: set[str] = set()
    while start < 3000:
        data = get_json("GET", f"{base}/api/apply/v2/jobs", headers={"Referer": f"{base}/careers"},
                        params={"domain": domain, "start": start, "num": 50, "location": "Israel"})
        count = data.get("count", 0) if count is None else count
        positions = data.get("positions", [])
        if not positions:
            break
        for p in positions:
            pid = str(p.get("id", ""))
            if not pid or pid in seen:
                continue
            seen.add(pid)
            j = Job(company, pid, p.get("name", ""), p.get("location", "") or "; ".join(p.get("locations", [])),
                    p.get("canonicalPositionUrl") or f"{base}/careers/job/{pid}",
                    department=p.get("department", ""), posted=date_from_epoch(p.get("t_create") or p.get("t_update")))
            res.jobs.append(j)
        start += 50
        if start >= count:
            break
        time.sleep(0.5)
    res.expected = count
    return res


def eightfold_enrich(cfg: dict, jobs: list[Job], delay: float = 1.5) -> None:
    for j in jobs:
        try:
            data = get_json("GET", f"{cfg['base']}/api/apply/v2/jobs/{j.source_id}", params={"domain": cfg["domain"]})
        except (Blocked, RateLimited):
            raise                      # refused / rate-limited: stop reading pages for this company
        except Exception as e:  # noqa: BLE001
            log(f"    detail failed for {j.title[:50]}: {e}")
            continue
        process_description(j, data.get("job_description", ""))
        time.sleep(delay)
