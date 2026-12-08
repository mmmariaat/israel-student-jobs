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


def find_years(text: str) -> str:
    m = YEARS_RE.search(text or "")
    if not m:
        return ""
    out = m.group(1) + (f"-{m.group(3)}" if m.group(3) else "")
    return out + ("+" if (m.group(2) or m.group(4)) else "")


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
    first = job.years.split("-")[0].rstrip("+") if job.years else ""
    if job.student_hint:
        return "Student / Intern" if "student" in (job.requirements + title).lower() else "New Grad / Junior"
    if first.isdigit():
        n = int(first)
        if n <= 1:
            return "New Grad / Junior"      # 0-1 years
        if n >= 3:
            return "Experienced"
        # exactly 2 years: borderline, stays visible as "Unclear - check"
    return "Unclear - check"
