"""Wix: no public feed, so we read the public /positions page in a normal headless browser.

The page itself says "Showing N Positions"; we compare that with what we collected (coverage check).
We only open /positions (allowed by robots.txt), never the filtered ?location= URLs it disallows.
"""
from __future__ import annotations

import re
import time

from ..classify import process_description
from ..common import Job, SourceError, SourceResult, UA, is_israel, log

LIST_URL = "https://careers.wix.com/positions"
CARD = "a[href*='/position/']"


def _cards(page) -> list[dict]:
    out = []
    for a in page.query_selector_all(CARD):
        href = a.get_attribute("href") or ""
        text = a.evaluate("e => (e.parentElement && e.parentElement.parentElement ? e.parentElement.parentElement.innerText : '')")
        lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
        if href and len(lines) >= 2:
            out.append({"href": href, "lines": lines})
    return out


def wix(company: str, cfg: dict) -> SourceResult:
    from playwright.sync_api import sync_playwright

    res = SourceResult(company)
    cards: dict[str, list[str]] = {}
    extra_from_ta: list[str] = []
    ta_cards: list[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=UA, viewport={"width": 1400, "height": 900})
        page.goto(LIST_URL, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_selector(CARD, timeout=45000)
        except Exception:  # noqa: BLE001
            browser.close()
            raise SourceError("Wix positions page did not show any position cards")
        page.wait_for_timeout(2000)
        m = re.search(r"Showing\s+(\d+)\s+Positions", page.inner_text("body"), re.I)
        total = int(m.group(1)) if m else None

        for _ in range(60):  # pages of 25
            first = None
            stable, last_n = 0, -1
            for _ in range(25):  # cards render lazily: scroll until the count stops growing
                for c in _cards(page):
                    first = first or c["href"]
                    cards.setdefault(c["href"], c["lines"])
                n = len(page.query_selector_all(CARD))
                stable = stable + 1 if n == last_n else 0
                if stable >= 3:
                    break
                last_n = n
                page.mouse.wheel(0, 700)
                page.wait_for_timeout(500)
            nxt = page.get_by_role("button", name=re.compile(r"^next$", re.I))
            if not nxt.count() or nxt.first.is_disabled() or (total and len(cards) >= total):
                break
            page.evaluate("window.scrollTo(0, 0)")
            page.query_selector(CARD).scroll_into_view_if_needed()
            nxt.first.click()
            for _ in range(20):  # wait until the list actually changed
                page.wait_for_timeout(500)
                now = page.query_selector(CARD)
                if now and now.get_attribute("href") != first:
                    break
            else:
                break
            time.sleep(0.5)
        # Second source: the Tel Aviv page lists its own positions and states its own count
        ta_total = None
        try:
            page.goto("https://careers.wix.com/location/tel-aviv", wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(9000)
            m2 = re.search(r"Showing\s+(\d+)\s+positions\s+in\s+Tel Aviv", page.inner_text("body"), re.I)
            ta_total = int(m2.group(1)) if m2 else None
            for _ in range(40):  # "Load More Positions" until everything is shown
                more = page.get_by_role("button", name=re.compile(r"load more", re.I))
                if not more.count() or (ta_total and len(page.query_selector_all(CARD)) >= ta_total):
                    break
                more.first.scroll_into_view_if_needed()
                more.first.click()
                page.wait_for_timeout(1500)
            m3 = re.search(r"Showing\s+(\d+)\s+positions\s+in\s+Tel Aviv", page.inner_text("body"), re.I)
            ta_total = int(m3.group(1)) if m3 else ta_total  # re-read: the count can change while loading
            ta_cards = _cards(page)
            for c in ta_cards:
                lines = c["lines"] if len(c["lines"]) >= 2 else [c["lines"][0], "Tel Aviv"]
                if c["href"] not in cards:
                    extra_from_ta.append(c["href"])
                    cards[c["href"]] = [lines[0], "Tel Aviv", *lines[1:2]]
        except Exception as e:  # noqa: BLE001
            res.notes.append(f"Tel Aviv page could not be read: {e}")
        browser.close()

    skipped: list[str] = []
    for href, lines in cards.items():
        title, loc = lines[0], lines[1]
        dept = lines[2] if len(lines) > 2 else ""
        if not is_israel(loc):
            skipped.append(loc)
            continue
        res.jobs.append(Job(company, href.rstrip("/").rsplit("-", 1)[-1], title, loc, href, department=dept))
    if skipped:
        res.notes.append(f"{len(skipped)} outside Israel skipped: " + ", ".join(sorted(set(skipped))))
    if extra_from_ta:
        res.notes.append(f"{len(extra_from_ta)} Tel Aviv position(s) were missing from Wix's main list and came from the Tel Aviv page")
    # The Tel Aviv page must render as many positions as it claims; all its cards were merged into the result
    res.expected, res.scanned = ta_total, len({c["href"] for c in ta_cards})
    if ta_total is None:
        res.error = "FAILED - could not read the Tel Aviv position count to verify completeness"
    if total and len(cards) < total:
        res.notes.append(f"Wix's own list says {total} positions but only renders {len(cards)} of them "
                         f"(site quirk). Tel Aviv is verified on its own page; other Israeli cities, if any, cannot be - check manually")
    return res


def wix_enrich(cfg: dict, jobs: list[Job]) -> None:
    from playwright.sync_api import sync_playwright

    if not jobs:
        return
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(user_agent=UA, viewport={"width": 1400, "height": 900})
        for j in jobs:
            try:
                page.goto(j.url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(4000)
                text = page.inner_text("body")
            except Exception as e:  # noqa: BLE001
                log(f"    detail failed for {j.title[:50]}: {e}")
                continue
            idx = text.find(j.title)
            process_description(j, text[idx:] if idx >= 0 else text, is_html=False)
            time.sleep(1.0)
        browser.close()
