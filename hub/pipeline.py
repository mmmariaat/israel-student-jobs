"""Run every source, check coverage, merge into the stored history."""
from __future__ import annotations

import json
import re
import time
from dataclasses import asdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from .classify import classify
from .common import Blocked, Job, RateLimited, SourceResult, log
from .companies import COMPANIES

DATA = Path(__file__).resolve().parent.parent / "data"
STORE = DATA / "jobs.json"
MAX_DETAILS_PER_COMPANY = 60    # job pages read per company per run; the rest are read on the next run
MAX_AGE_DAYS = 90               # only keep jobs posted within the last ~3 months (jobs with no known date are kept)
DROP_GUARD = 0.5                # if a company suddenly loses more than half its jobs, don't close them

STORED_FIELDS = ["company", "source_id", "title", "location", "url", "department", "posted", "requirements", "years",
                 "student_hint", "detail_done", "category", "first_seen", "last_seen", "status", "closed_on"]


def load_store() -> dict[str, dict]:
    if STORE.exists():
        return json.loads(STORE.read_text(encoding="utf-8")).get("jobs", {})
    return {}


def save_store(jobs: dict[str, dict], coverage: list[dict]) -> None:
    DATA.mkdir(exist_ok=True)
    payload = {"updated": datetime.now(ZoneInfo("Asia/Jerusalem")).strftime("%Y-%m-%d %H:%M"), "coverage": coverage, "jobs": jobs}
    STORE.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def reclassify(store: dict[str, dict]) -> None:
    """Apply the current classification rules to every stored job (so rule changes take effect everywhere)."""
    for rec in store.values():
        j = Job(rec["company"], rec["source_id"], rec["title"], rec["location"], rec["url"], years=rec["years"],
                requirements=rec["requirements"], student_hint=rec["student_hint"])
        rec["category"] = classify(j)
        if not rec["years"] and j.years:      # years found by reading the requirements text
            rec["years"] = j.years


def too_old(posted: str, today: date | None = None) -> bool:
    """True when `posted` is a real ISO date older than MAX_AGE_DAYS ('30+ days ago' / blank = unknown = keep)."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", posted or ""):
        return False
    today = today or datetime.now(ZoneInfo("Asia/Jerusalem")).date()
    return date.fromisoformat(posted) < today - timedelta(days=MAX_AGE_DAYS)


def coverage_entry(res: SourceResult, open_count: int) -> dict:
    scanned = res.scanned if res.scanned is not None else len(res.jobs)
    if res.error:
        status = ("BLOCKED" if res.error.startswith("BLOCKED") else
                  "RATE LIMITED" if res.error.startswith("RATE LIMITED") else "FAILED")
    elif res.expected is not None and scanned < res.expected:
        status = "INCOMPLETE"
    else:
        status = "OK"
    return {"company": res.company, "status": status, "israel_jobs": len(res.jobs), "scanned": scanned,
            "site_reports": res.expected, "message": res.error, "notes": res.notes, "open_total": open_count}


def run_source(name: str, store: dict[str, dict]) -> SourceResult:
    fetch, cfg, enrich = COMPANIES[name]
    try:
        res = fetch(name, cfg)
    except Blocked as e:
        return SourceResult(name, error=f"BLOCKED - {e}. Not bypassed; needs an official feed or a manual check.")
    except RateLimited as e:
        return SourceResult(name, error=f"RATE LIMITED - {e}. Temporary; will be tried again.")
    except Exception as e:  # noqa: BLE001 - one company failing must not stop the others
        return SourceResult(name, error=f"FAILED - {type(e).__name__}: {e}")

    # Ignore jobs posted more than ~3 months ago: never open their pages, never store them
    old_n = len(res.jobs)
    res.jobs = [j for j in res.jobs if not too_old(j.posted)]
    if old_n != len(res.jobs):
        res.notes.append(f"{old_n - len(res.jobs)} jobs skipped: posted more than {MAX_AGE_DAYS} days ago")

    # Reuse what we already read for known jobs; only open pages of NEW jobs
    todo: list[Job] = []
    for j in res.jobs:
        old = store.get(j.id)
        if not j.detail_done and old and old.get("detail_done"):
            j.requirements, j.years = old["requirements"], old["years"]
            j.student_hint, j.detail_done = old["student_hint"], True
            j.posted = old.get("posted") or j.posted
        elif not j.detail_done:
            todo.append(j)
    if enrich and todo:
        batch = todo[:MAX_DETAILS_PER_COMPANY]
        log(f"    reading {len(batch)} new job pages ({len(todo) - len(batch)} left for next run) ...")
        try:
            enrich(cfg, batch)
        except (Blocked, RateLimited) as e:
            res.notes.append(f"stopped reading job pages - {e}. The rest will be read on a later run.")
        except Exception as e:  # noqa: BLE001
            res.notes.append(f"could not read some job pages: {e}")
        if len(todo) > len(batch):
            res.notes.append(f"{len(todo) - len(batch)} job pages not read yet (will be read next run)")
    for j in res.jobs:
        j.category = classify(j)
    return res


def merge(store: dict[str, dict], results: list[SourceResult]) -> tuple[dict[str, dict], list[dict]]:
    today = datetime.now(ZoneInfo("Asia/Jerusalem")).date().isoformat()
    coverage = []
    for res in results:
        if not res.error:   # drop stored jobs that aged out of the window (not "closed" - just forgotten)
            for k in [k for k, v in store.items() if v["company"] == res.company and
                      (too_old(v.get("posted", "")) or (v["status"] == "closed" and too_old(v.get("closed_on", ""))))]:
                del store[k]
        prev_open = [k for k, v in store.items() if v["company"] == res.company and v["status"] == "open"]
        if res.error:
            coverage.append(coverage_entry(res, len(prev_open)))
            continue
        found_ids = set()
        baseline = not any(v["company"] == res.company for v in store.values())  # company's very first run
        for j in res.jobs:
            found_ids.add(j.id)
            old = store.get(j.id, {})
            rec = {k: getattr(j, k, "") for k in STORED_FIELDS if hasattr(j, k)}
            # First run for a company: we cannot know when a job really appeared, so use its posted date when the
            # site gives one, otherwise leave it blank (never shown as "new").
            posted_ok = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", j.posted or ""))
            first = old.get("first_seen") or ((j.posted if posted_ok else "") if baseline else today)
            rec.update(first_seen=first, last_seen=today, status="open", closed_on="")
            store[j.id] = rec
        gone = [k for k in prev_open if k not in found_ids]
        entry = coverage_entry(res, len(res.jobs))
        if len(prev_open) >= 5 and len(res.jobs) < len(prev_open) * DROP_GUARD:
            entry["status"] = "SUSPICIOUS DROP"
            entry["notes"].append(f"{len(prev_open)} -> {len(res.jobs)} jobs; kept the missing ones open until verified")
        else:
            for k in gone:
                store[k]["status"], store[k]["closed_on"] = "closed", today
        coverage.append(entry)
    return store, coverage


def run(only: list[str] | None = None) -> tuple[dict[str, dict], list[dict]]:
    store = load_store()
    results = []
    for name in COMPANIES:
        if only and name not in only:
            continue
        log(f"Checking {name} ...")
        t0 = time.time()
        res = run_source(name, store)
        log(f"    {name}: {len(res.jobs)} Israel jobs {('- ' + res.error) if res.error else ''} ({time.time() - t0:.0f}s)")
        results.append(res)
        time.sleep(2)
    # Second pass: sites that rate-limited us (429) or failed get one more try after a longer pause. Blocked ones are not retried.
    retry = [i for i, r in enumerate(results) if r.error and not r.error.startswith("BLOCKED")]
    if retry:
        log(f"Retrying {len(retry)} source(s) after a pause ...")
        time.sleep(180)
        for i in retry:
            name = results[i].company
            res = run_source(name, store)
            log(f"    {name} (retry): {len(res.jobs)} Israel jobs {('- ' + res.error) if res.error else ''}")
            if not res.error:
                results[i] = res
    store, coverage = merge(store, results)
    reclassify(store)
    # keep coverage of companies not run this time (when --only is used)
    if only:
        old_cov = json.loads(STORE.read_text(encoding="utf-8")).get("coverage", []) if STORE.exists() else []
        coverage += [c for c in old_cov if c["company"] not in {r.company for r in results}]
    save_store(store, coverage)
    return store, coverage
