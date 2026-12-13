"""SAP SuccessFactors career sites (Stratasys, Novocure, ICL).

Uses the site's own public search page with its location filter set to Israel, then reads each job page.
The search page prints "Results 1 to 25 of N", so completeness can be checked against the site's own total.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..classify import process_description
from ..common import (Blocked, Job, RateLimited, SourceResult, clean, date_from_text, log, request)

MAX_PAGES = 40
_POSTED_FMT = re.compile(r"^\w{3} (\w{3}) (\d{1,2}) [\d:]+ \w+ (\d{4})$")


def _posted(raw: str) -> str:
    """'Sun Nov 15 00:00:00 UTC 2026' (Java date) -> ISO date; '' when unknown."""
    m = _POSTED_FMT.match(clean(raw))
    return date_from_text(f"{m.group(1)} {m.group(2)}, {m.group(3)}") if m else date_from_text(raw)


def successfactors(company: str, cfg: dict) -> SourceResult:
    base = cfg["base"].rstrip("/")
    res, seen, start, total = SourceResult(company), set(), 0, None
    for _ in range(MAX_PAGES):
        html = request("GET", f"{base}/search/", params={"q": "", "locationsearch": cfg.get("location", "Israel"),
                                                         "startrow": start}).text
        soup = BeautifulSoup(html, "html.parser")
        if total is None:
            m = re.search(r"of\s+(\d[\d,]*)", clean((soup.select_one(".paginationLabel") or soup).get_text()))
            total = int(m.group(1).replace(",", "")) if m else None
        rows = soup.select("tr.data-row")
        if not rows:
            break
        for row in rows:
            a = row.select_one("a.jobTitle-link")
            if not a or not a.get("href"):
                continue
            path = a["href"]
            sid = path.rstrip("/").rsplit("/", 1)[-1]
            if sid in seen:
                continue
            seen.add(sid)
            loc = clean((row.select_one(".jobLocation") or row).get_text()) if row.select_one(".jobLocation") else ""
            dept = clean(row.select_one(".jobDepartment").get_text()) if row.select_one(".jobDepartment") else ""
            res.jobs.append(Job(company, sid, clean(a.get_text()), loc, urljoin(base + "/", path), department=dept))
        start += len(rows)
        if total is not None and start >= total:
            break
    res.expected = total
    return res


def successfactors_enrich(cfg: dict, jobs: list[Job]) -> None:
    for j in jobs:
        try:
            soup = BeautifulSoup(request("GET", j.url).text, "html.parser")
        except (Blocked, RateLimited):
            raise
        except Exception as e:  # noqa: BLE001 - one bad page must not lose the job
            log(f"    detail failed for {j.title[:50]}: {e}")
            continue
        d = soup.select_one('[itemprop="datePosted"]')
        if d is not None:
            j.posted = _posted(d.get("content") or d.get_text())
        body = soup.select_one(".jobdescription") or soup.select_one('[itemprop="description"]')
        process_description(j, str(body) if body is not None else "")
