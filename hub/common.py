"""Shared helpers: polite HTTP, Israel location test, HTML -> text, dates."""
from __future__ import annotations

import html as htmllib
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

import requests
from bs4 import BeautifulSoup

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept": "application/json, text/html;q=0.9, */*;q=0.8"})


class SourceError(Exception):
    """A source could not be read; the message is shown in the coverage report."""


class Blocked(SourceError):
    """The site refused automated access (403 / bot challenge). We do NOT try to get around it."""


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def request(method: str, url: str, retries: int = 5, **kw) -> requests.Response:
    """HTTP with polite backoff on 429/503. Raises Blocked on 401/403/bot-challenge pages."""
    kw.setdefault("timeout", 30)
    for attempt in range(retries + 1):
        r = SESSION.request(method, url, **kw)
        if r.status_code in (429, 503) and attempt < retries:
            try:
                wait = int(r.headers.get("Retry-After", ""))
            except ValueError:
                wait = 15 * (attempt + 1)
            time.sleep(min(wait, 90))
            continue
        if r.status_code in (401, 403) or "cf_chl_opt" in r.text[:20000]:
            raise Blocked(f"HTTP {r.status_code}: site blocks automated access")
        r.raise_for_status()
        return r
    raise SourceError("too many retries")


def get_json(method: str, url: str, **kw):
    r = request(method, url, **kw)
    try:
        return r.json()
    except ValueError:
        raise Blocked("site answered with a non-JSON page (probably a bot challenge)")


# ---------------------------------------------------------------- location
# Used only for sources that cannot filter by country server-side.
ISRAEL_RE = re.compile(
    r"\b(israel|tel[ -]?aviv|jerusalem|haifa|yok?neam|yoqneam|pet[ae]h[ -]?tik|ra'?anana|herzliya|ramat[ -]?gan|"
    r"rehovot|rishon|be'?er[ -]?sheva|kfar[ -]?sab[ae]|hod[ -]?ha-?sharon|netanya|kiryat|caesarea|holon|"
    r"bnei[ -]?brak|givatayim|ness[ -]?ziona|modi'?in|ashdod|ashkelon|nazareth|migdal|airport[ -]?city|"
    r"or[ -]?yehuda|rosh[ -]?ha'?ayin|yavne|hadera|afula|eilat|misgav|tirat[ -]?carmel)\b",
    re.I,
)


def is_israel(*texts: str) -> bool:
    return any(t and ISRAEL_RE.search(t) for t in texts)


# ---------------------------------------------------------------- text / html
def clean(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def lines_from_html(html_text: str) -> list[str]:
    html_text = html_text or ""
    if "&lt;" in html_text:  # Greenhouse sends escaped HTML
        html_text = htmllib.unescape(html_text)
    soup = BeautifulSoup(html_text, "html.parser")
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(["p", "div", "li", "ul", "ol", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.insert_before("\n• " if tag.name == "li" else "\n")
        tag.insert_after("\n")
    lines = [clean(ln) for ln in soup.get_text().splitlines()]
    return [ln for ln in lines if ln and ln != "•"]


def lines_from_text(text: str) -> list[str]:
    return [clean(ln) for ln in (text or "").splitlines() if clean(ln)]


# ---------------------------------------------------------------- dates
def date_from_epoch(value) -> str:
    try:
        v = float(value)
        if v > 1e11:
            v /= 1000
        return datetime.fromtimestamp(v).date().isoformat()
    except (TypeError, ValueError, OSError):
        return ""


def date_from_text(text: str) -> str:
    text = clean(text)
    if re.match(r"\d{4}-\d{2}-\d{2}", text):
        return text[:10]
    for fmt in ("%B %d, %Y", "%b %d, %Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    return ""


def date_from_posted_text(text: str) -> str:
    """Workday 'Posted 3 Days Ago' -> ISO date ('' if unknown, '30+ days ago' kept as text)."""
    t = (text or "").lower()
    if "today" in t:
        return date.today().isoformat()
    if "yesterday" in t:
        return (date.today() - timedelta(days=1)).isoformat()
    m = re.search(r"(\d+)(\+?)\s*days?", t)
    if m:
        return f"{m.group(1)}+ days ago" if m.group(2) else (date.today() - timedelta(days=int(m.group(1)))).isoformat()
    return ""


# ---------------------------------------------------------------- model
@dataclass
class Job:
    company: str
    source_id: str            # id inside the company's system
    title: str
    location: str
    url: str
    department: str = ""
    posted: str = ""          # ISO date when known
    # filled from the description
    requirements: str = ""
    years: str = ""
    student_hint: bool = False
    detail_done: bool = False  # True once the description was read
    description: str = ""     # transient: raw text/html for processing, not stored
    description_is_html: bool = True
    # filled by classify / store
    category: str = ""
    first_seen: str = ""
    last_seen: str = ""
    status: str = "open"

    @property
    def id(self) -> str:
        return f"{self.company}:{self.source_id}"


@dataclass
class SourceResult:
    company: str
    jobs: list[Job] = field(default_factory=list)
    expected: int | None = None   # total the site itself reports (None = unknown)
    scanned: int | None = None    # how many items that total should be compared with (default: len(jobs))
    error: str = ""               # non-empty = the source failed
    notes: list[str] = field(default_factory=list)
