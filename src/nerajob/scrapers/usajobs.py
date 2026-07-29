"""USAJOBS official API adapter with offline fallback.

USAJOBS is the US federal government's official job portal.
API docs: https://developer.usajobs.gov/
"""

from __future__ import annotations

import hashlib
import os

import httpx

from nerajob.config import http_timeout, user_agent
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

_OFFLINE = [
    (
        "IT Specialist (INFOSEC)",
        "Department of Homeland Security",
        "Washington, DC / Remote",
        ["cybersecurity", "infosec", "it"],
        "https://www.usajobs.gov/job/1234567",
    ),
    (
        "Data Scientist",
        "National Institutes of Health",
        "Bethesda, MD",
        ["data science", "python", "machine learning"],
        "https://www.usajobs.gov/job/1234568",
    ),
    (
        "Software Developer",
        "General Services Administration",
        "Remote, US",
        ["software", "python", "cloud"],
        "https://www.usajobs.gov/job/1234569",
    ),
    (
        "Program Analyst",
        "Department of Veterans Affairs",
        "Washington, DC",
        ["analyst", "program", "government"],
        "https://www.usajobs.gov/job/1234570",
    ),
    (
        "Civil Engineer",
        "US Army Corps of Engineers",
        "Multiple Locations",
        ["engineering", "civil", "infrastructure"],
        "https://www.usajobs.gov/job/1234571",
    ),
]


class USAJobsScraper(BaseScraper):
    """https://developer.usajobs.gov/

    Requires:
      - USAJOBS_API_KEY (env) — your API key from developer.usajobs.gov
      - USAJOBS_USER_AGENT (env) — your email address (required by USAJOBS ToS)

    Without credentials, falls back to offline sample postings.
    """

    name = "usajobs"
    API_URL = "https://data.usajobs.gov/api/search"

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        api_key = os.getenv("USAJOBS_API_KEY", "").strip()
        ua = os.getenv("USAJOBS_USER_AGENT", "").strip()

        if not api_key or not ua:
            return self._offline(query, limit)

        if os.getenv("NERAJOB_USAJOBS_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, limit)

        headers = {
            "Host": "data.usajobs.gov",
            "User-Agent": ua,
            "Authorization-Key": api_key,
            "Accept": "application/json",
        }
        params = {
            "Keyword": query,
            "Page": 1,
            "ResultsPerPage": min(limit, 200),
        }
        if location:
            params["LocationName"] = location

        try:
            with httpx.Client(timeout=http_timeout(), headers=headers, follow_redirects=True) as client:
                response = client.get(self.API_URL, params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return self._offline(query, limit)

        results = payload.get("SearchResult", {}).get("SearchResultItems", [])
        if not isinstance(results, list):
            return self._offline(query, limit)

        q = query.strip().lower()
        jobs: list[JobPosting] = []
        for item in results:
            mat = item.get("MatchedObjectDescriptor", {})
            if not isinstance(mat, dict):
                continue

            title = str(mat.get("PositionTitle", "")).strip()
            if not title:
                continue

            # Organization / department
            org = ""
            orgs = mat.get("OrganizationName", "")
            if isinstance(orgs, str):
                org = orgs
            elif isinstance(orgs, list):
                org = "; ".join(str(o) for o in orgs if o)

            # Department
            dept = ""
            depts = mat.get("DepartmentName", "")
            if isinstance(depts, str):
                dept = depts
            elif isinstance(depts, list):
                dept = "; ".join(str(d) for d in depts if d)

            company = dept or org or "US Federal Government"

            # Locations
            locs = mat.get("PositionLocation", [])
            if isinstance(locs, list):
                place = "; ".join(
                    str(loc.get("LocationName", ""))
                    for loc in locs
                    if isinstance(loc, dict)
                )
            else:
                place = ""

            # URL
            url = str(mat.get("PositionURI", "") or "")

            # Salary
            salary = ""
            salaries = mat.get("PositionRemuneration", [])
            if isinstance(salaries, list):
                parts = []
                for s in salaries:
                    if isinstance(s, dict):
                        low = s.get("MinimumRange", "")
                        high = s.get("MaximumRange", "")
                        rate = s.get("RateIntervalCode", "")
                        if low:
                            parts.append(f"${low}-${high} ({rate})")
                salary = " ".join(parts)

            # Description
            desc = str(mat.get("UserArea", {}).get("Details", {}).get("JobSummary", "") or "")

            # Tags from job categories
            tags = []
            cats = mat.get("JobCategory", [])
            if isinstance(cats, list):
                for c in cats:
                    name = str(c.get("Name", "")) if isinstance(c, dict) else ""
                    if name:
                        tags.append(name.lower())

            hay = f"{title} {company} {place} {' '.join(tags)} {desc}".lower()
            if q and q not in hay:
                continue

            raw_id = str(mat.get("PositionID", "") or title)
            digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]

            jobs.append(
                JobPosting(
                    id=f"usajobs-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place or "Remote",
                    url=url,
                    description=desc[:4000],
                    tags=tags[:20],
                    salary=salary,
                    remote="remote" in place.lower(),
                    raw={"usajobs_id": raw_id},
                )
            )
            if len(jobs) >= limit:
                break

        return jobs if jobs else self._offline(query, limit)

    def _offline(self, query: str, limit: int) -> list[JobPosting]:
        q = query.strip().lower()
        out: list[JobPosting] = []
        for title, company, place, tags, url in _OFFLINE:
            hay = f"{title} {company} {' '.join(tags)}".lower()
            if q and q not in hay:
                continue
            digest = hashlib.sha1(f"{self.name}:{title}".encode()).hexdigest()[:12]
            out.append(
                JobPosting(
                    id=f"usajobs-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=f"{title} at {company} (offline USAJOBS sample).",
                    tags=tags,
                    remote="remote" in place.lower(),
                    raw={"offline": True},
                )
            )
            if len(out) >= limit:
                break
        return out