# Student & New-Grad Jobs Hub (Israel)

Collects every **Israel** job from a list of companies, reads the requirements, tags each job
(`Student / Intern`, `New Grad / Junior`, `Unclear - check`, `Experienced`) and publishes:

- `docs/index.html` - searchable page with filters + a **coverage panel** (is anything missing?)
- `docs/jobs.csv` - Excel-friendly export
- `docs/new_this_week.md` - ready-to-paste digest for WhatsApp / Telegram / Discord
- `data/jobs.json` - full history (first seen, closed jobs are kept and marked)

## Run locally
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/playwright install chromium        # only needed for Wix
.venv/bin/python run.py                      # all companies (~5 min on the first run)
.venv/bin/python run.py --only Marvell Wix   # some companies
open docs/index.html
```

## Publish for the community (GitHub)
1. Push this folder to a GitHub repo. 2. Settings -> Pages -> deploy from branch `main`, folder `/docs`.
3. `.github/workflows/daily.yml` refreshes everything daily and commits the result. Each run's coverage table is
   shown in the Actions run summary.

## How completeness is checked
| Company | Source | Check |
|---|---|---|
| Amazon, Marvell, Intel, Medtronic | official job APIs, filtered by the site's own Israel location filter | site's total == jobs read |
| Mobileye (Lever), Monday.com (Ashby), Anthropic (Greenhouse) | public board feeds, full list | whole board read, Israel filtered by location text |
| Stratasys, Novocure, ICL | SAP SuccessFactors career site, searched with its Israel location filter | site's "Results 1 to N of N" == jobs read |
| Wix | public page rendered in a browser | Tel Aviv page's own count == cards rendered |
| NVIDIA, Applied Materials | Eightfold API | **BLOCKED (HTTP 403)** - see below |

Any company that fails, is blocked, reads fewer jobs than the site reports, or suddenly loses >50% of its jobs is
shown in red on the page and in the Actions summary. Jobs are never silently dropped; unclear ones stay visible.

## Known gaps
- **NVIDIA and Applied Materials** refuse automated access (403). This tool does not bypass bot protection. Options:
  ask the companies for a feed / RSS, use their official email job alerts, or add the open positions by hand.
- **Tower Semiconductor, SolarEdge and Nova** career sites sit behind a Cloudflare challenge ("Just a moment..."), and we
  found no public job feed for them. Not bypassed; needs an official feed or manual entries.
- **KLA and Broadcom** (Workday) were added but could not be tested from the dev network (HTTP 429); check their
  coverage row after the first Actions run.
- **Wix** renders fewer positions than its own header claims (94 vs 79). Tel Aviv is verified separately; other
  Israeli Wix cities, if any, cannot be verified.
- **Medtronic** sits behind Cloudflare and may block some runs (e.g. from cloud IPs) - it then shows as BLOCKED.
- Category is a best guess from title + requirements: titles with Student/Intern/Junior/Graduate win; otherwise
  years of experience (0-1 junior, 2 unclear, 3+ experienced); Senior/Lead/Manager titles are "Experienced".

## Add a company
Add one line to `hub/companies.py` (Greenhouse, Lever, Ashby, Workday and Eightfold adapters already exist).
