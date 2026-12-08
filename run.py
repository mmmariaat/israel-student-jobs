#!/usr/bin/env python3
"""Collect Israel jobs from all companies and rebuild docs/.

    python run.py                      # everything
    python run.py --only Marvell Wix   # just some companies
    python run.py --render-only        # rebuild the page from data/jobs.json
"""
import argparse
import json
import sys

from hub.pipeline import STORE, load_store, reclassify, run
from hub.render import render


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="company names to run")
    ap.add_argument("--render-only", action="store_true")
    args = ap.parse_args()

    if args.render_only:
        store = load_store()
        reclassify(store)
        coverage = json.loads(STORE.read_text(encoding="utf-8")).get("coverage", [])
    else:
        store, coverage = run(args.only)
    render(store, coverage)

    print("\n=== Coverage ===")
    for c in coverage:
        site = f", site reports {c['site_reports']}" if c["site_reports"] is not None else ""
        print(f"{c['status']:<16} {c['company']:<18} {c['israel_jobs']:>4} Israel jobs (scanned {c['scanned']}{site})"
              + (f"\n    {c['message']}" if c["message"] else ""))
    open_n = sum(1 for j in store.values() if j["status"] == "open")
    print(f"\n{open_n} open jobs in total -> docs/index.html, docs/jobs.csv, docs/new_this_week.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
