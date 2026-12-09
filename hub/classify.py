"""Reads a job description -> requirements text, years of experience, student hint, category."""
from __future__ import annotations

import re

from .common import Job, clean, lines_from_html, lines_from_text

REQ_HEAD = re.compile(
    r"^(basic qualifications|minimum qualifications|required qualifications|qualifications|requirements|"
    r"job requirements|key requirements|what you('|’)ll need|what you will need|what we('|’)re looking for|"
    r"what you bring|who you are|you have|your profile|skills and experience|skills & experience|"
    r"education and experience|must have|preferred qualifications|nice to have|the ideal candidate|"
    r"the requirements|about you|your background|ideal candidate|position requirements)\b",
    re.I,
)
STOP_HEAD = re.compile(
    r"^(responsibilities|key responsibilities|what you('|’)ll do|what you will do|your role|about (us|the team|the role|"
    r"the job|the company)|benefits|what we offer|why join|our values|equal opportunity|compensation|salary|"
    r"job description|how to apply|additional information|the role|overview|the team)\b",
    re.I,
)
FALLBACK_LINE = re.compile(r"\b(years?|degree|b\.?sc|m\.?sc|bachelor|master|ph\.?d|experience|proficien|knowledge)\b", re.I)

# Signals in the description that a role is meant for students / graduates
STUDENT_DESC = re.compile(
    r"(currently (a |an )?(enrolled|studying)|final[- ]year|(b\.?sc|m\.?sc|bachelor'?s?|master'?s?)\s+student|"
    r"\bstudent (position|role|program|job)|\bpursuing (a |an )?(b\.?sc|m\.?sc|bachelor|master|degree)|"
    r"working student|new grads?|recent graduates?|סטודנט|בוגר)",
    re.I,
)

SENIOR_TITLE = re.compile(
    r"\b(senior|sr\.?|staff|principal|lead|manager|head of|director|vp|vice president|chief|architect|"
    r"distinguished|fellow|expert|experienced|team leader)(?=\W|$)|\b(III|IV)\b",
    re.I,
)
STUDENT_TITLE = re.compile(r"\b(intern|interns|internship|student|students|working student|co-?op|apprentice(ship)?)\b|סטודנט", re.I)
GRAD_TITLE = re.compile(r"\b(new[- ]?grad|graduate|early career|entry[- ]level|university grad|campus)\b", re.I)
JUNIOR_TITLE = re.compile(r"\b(junior|jr\.?)(?=\W|$)|\bentry\b(?! (clerk|specialist))|ג'ונייר", re.I)

YEARS_RE = re.compile(r"\b(\d{1,2})\s*(\+)?(?:\s*(?:-|–|to)\s*(\d{1,2}))?\s*(\+)?\s*(?:years?|yrs?)\b", re.I)
WORD_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "ten": 10}
WORD_YEARS_RE = re.compile(r"\b(one|two|three|four|five|six|seven|eight|ten)\s*(\+)?\s*(?:years?|yrs?)\b", re.I)
# "3+ Proven experience as ..." (the word "years" was dropped by the poster)
BARE_YEARS_RE = re.compile(r"(?:^|[\s(])(\d{1,2})\s*\+\s*(?:proven|relevant|professional|hands-on|solid|strong)?\s*experience\b", re.I)


def find_years(text: str) -> str:
    text = text or ""
    m = YEARS_RE.search(text)
    if m:
        out = m.group(1) + (f"-{m.group(3)}" if m.group(3) else "")
        return out + ("+" if (m.group(2) or m.group(4)) else "")
    m = WORD_YEARS_RE.search(text)
    if m:
        return str(WORD_NUM[m.group(1).lower()]) + ("+" if m.group(2) else "")
    m = BARE_YEARS_RE.search(text)
    return f"{m.group(1)}+" if m else ""


# ---- Layer 2: read the requirements text when title + years do not settle it ----
OPTIONAL_SPLIT = re.compile(r"\b(preferred|nice to have|bonus|an advantage|advantage)\b", re.I)
REQ_STUDENT = re.compile(
    r"(currently\s+(a\s+|an\s+)?(enrolled|studying)|(b\.?sc|m\.?sc|bachelor'?s?|master'?s?|degree)\s+student|"
    r"\bstudent\s+(in|of|at)\b|final[- ]year|last year of (your|the) (degree|studies)|undergraduate student|סטודנט)", re.I)
REQ_ENTRY = re.compile(
    r"(no\s+(prior\s+|previous\s+|relevant\s+)?(work\s+|professional\s+)?experience\s+(is\s+)?(required|needed|necessary)|"
    r"experience\s+is\s+not\s+(required|necessary)|\b0\s*[-–]\s*[12]\s*years|up to (1|one|2|two) years?|"
    r"(fresh|recent)\s+(graduates?|grads?)|new\s+grads?|about to graduate|"
    r"\bgraduate\b(?!\s+(degree|studies|school|program))|grade\s*sheet|academic transcript|entry[- ]level)", re.I)
REQ_DEGREE = re.compile(r"\b(b\.?sc|bachelor'?s?|b\.?a\.?|b\.?eng|degree|engineering student)\b", re.I)
REQ_ANY_EXP = re.compile(r"\b(experience|experienced|years?|proven|track record|expertise|expert|background in)\b", re.I)
REQ_SENIOR = re.compile(
    r"\b(extensive|substantial|significant|proven track record|track record|deep expertise|strong background|seasoned|"
    r"experienced\s+\w+(\s+\w+)?\s+(engineer|developer|designer|manager)|mentor(ing)?|lead(ing)?\s+(a\s+|the\s+)?(team|projects?|initiatives?))\b",
    re.I)


def infer_from_requirements(job: Job) -> str | None:
    """Best guess from the requirements text alone. None = nothing obvious (stays 'Check requirements')."""
    req = OPTIONAL_SPLIT.split(job.requirements or "", maxsplit=1)[0]
    req = req.replace("(no requirements heading)", "").strip()
    if len(req) < 25:
        return None
    if REQ_STUDENT.search(req):
        return "Student / Intern"
    if REQ_SENIOR.search(req):
        return "Experienced"
    if REQ_ENTRY.search(req):
        return "New Grad / Junior"
    if REQ_DEGREE.search(req) and not REQ_ANY_EXP.search(req):
        return "New Grad / Junior"      # only asks for a degree + skills, no experience at all
    return None


def extract_requirements(lines: list[str], max_chars: int = 1800) -> str:
    out, capturing, size = [], False, 0
    for line in lines:
        head = line.rstrip(": ")
        short = len(head) < 80
        if short and REQ_HEAD.match(head):
            capturing = True
            continue
        if capturing and short and STOP_HEAD.match(head):
            break
        if capturing:
            out.append(line)
            size += len(line)
            if size >= max_chars:
                break
    if out:
        return " ".join(out)[:max_chars]
    # No heading: keep the lines that talk about experience / degree
    picked = [ln for ln in lines if FALLBACK_LINE.search(ln) and len(ln) < 300][:8]
    return ("(no requirements heading) " + " ".join(picked))[:max_chars] if picked else ""


def process_description(job: Job, html_or_text: str, is_html: bool = True, req_override: str = "") -> None:
    """Fill requirements / years / student_hint from a raw description."""
    lines = lines_from_html(html_or_text) if is_html else lines_from_text(html_or_text)
    job.requirements = clean(req_override) or extract_requirements(lines)
    job.years = find_years(job.requirements) or find_years(" ".join(lines))
    job.student_hint = bool(STUDENT_DESC.search(" ".join(lines)))
    job.detail_done = bool(lines)


def classify(job: Job) -> str:
    """Category shown to students. Never drops a job: uncertain ones become 'Unclear - check'."""
    title = job.title
    if STUDENT_TITLE.search(title):
        return "Student / Intern"
    if GRAD_TITLE.search(title) or JUNIOR_TITLE.search(title):
        return "New Grad / Junior"
    if SENIOR_TITLE.search(title):
        return "Experienced"
    if not job.years:
        job.years = find_years(OPTIONAL_SPLIT.split(job.requirements or "", maxsplit=1)[0])
    first = job.years.split("-")[0].rstrip("+") if job.years else ""
    if job.student_hint:
        return "Student / Intern" if "student" in (job.requirements + title).lower() else "New Grad / Junior"
    if first.isdigit():
        n = int(first)
        if n <= 1:
            return "New Grad / Junior"      # 0-1 years
        if n >= 3:
            return "Experienced"
        return "Unclear - check"        # exactly 2 years: borderline, shown in the 2-3 years level
    return infer_from_requirements(job) or "Unclear - check"
