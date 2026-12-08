"""The list of companies. To add one: add a line here (or a small adapter in hub/sources/)."""
from __future__ import annotations

from .sources.api_boards import amazon, ashby, greenhouse, lever
from .sources.wix import wix, wix_enrich
from .sources.workday import eightfold, eightfold_enrich, workday, workday_enrich

# name -> (fetch function, config, optional enrich function that reads the full job page)
COMPANIES = {
    "Anthropic": (greenhouse, {"board": "anthropic"}, None),
    "Wix": (wix, {}, wix_enrich),
    "Monday.com": (ashby, {"board": "monday.com"}, None),
    "Amazon": (amazon, {}, None),
    "Mobileye": (lever, {"slug": "mobileye", "host": "api.eu.lever.co"}, None),
    "Marvell": (workday, {"host": "marvell.wd1.myworkdayjobs.com", "tenant": "marvell", "site": "MarvellCareers"},
                workday_enrich),
    "Medtronic": (workday, {"host": "medtronic.wd1.myworkdayjobs.com", "tenant": "medtronic", "site": "MedtronicCareers"},
                  workday_enrich),
    "Applied Materials": (eightfold, {"base": "https://careers.appliedmaterials.com", "domain": "appliedmaterials.com"},
                          eightfold_enrich),
    "Intel": (workday, {"host": "intel.wd1.myworkdayjobs.com", "tenant": "intel", "site": "External"}, workday_enrich),
    "NVIDIA": (eightfold, {"base": "https://jobs.nvidia.com", "domain": "nvidia.com"}, eightfold_enrich),
}
