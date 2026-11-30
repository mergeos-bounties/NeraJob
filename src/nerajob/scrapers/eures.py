"""EURES (European Job Mobility Portal) Open Data / Public API job scraper adapter with offline fallback."""

from __location__ import annotations

import hashlib
import os

import httpx

from nerajob.config import http_timeout, user_agent
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

_OFFLINE = [
    (
        "Senior Python Developer",
        "EuroTech Solutions GmbH",
        "Brussels / Remote EU",
        ["python", "django", "api", "eu"],
        "https://ec.europa.eu/eures/job/demo-eures-1",
    ),
    (
        "Cloud Infrastructure Engineer",
        "Nordic Systems AB",
        "Stockholm, Sweden",
        ["aws", "kubernetes", "terraform"],
        "https://ec.europa.eu/eures/job/demo-eures-2",
    ),
    (
        "Full Stack Software Engineer",
        "Berlin Digital Hub",
        "Berlin, Germany",
        ["python", "react", "typescript"],
        "https://ec.europa.eu/eures/job/demo-eures-3",
    ),
]


class EuresScraper(BaseScraper):
    """EURES Open API / Public Job Search feed adapter."""

    name = "eures"
    API_URL = "https://ec.europa.eu/eures/eures-ms-search-job-backend/rest/search"

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        if os.getenv("NERAJOB_EURES_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, limit)

        headers = {
            "User-Agent": user_agent(),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        payload = {
            "searchCriteria": {
                "keywords": [{"keyword": query}] if query.strip() else [],
                "page": 1,
                "resultsPerPage": limit,
            }
        }
        try:
            with httpx.Client(timeout=http_timeout(), headers=headers, follow_redirects=True) as client:
                response = client.post(self.API_URL, json=payload)
                response.raise_for_status()
                data = response.json()
        except Exception:
            return self._offline(query, limit)

        items = data.get("pubJobList") or data.get("jobs") or data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            # Try alternative root keys or fallback
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, list):
                        items = v
                        break
            if not isinstance(items, list):
                return self._offline(query, limit)

        q = query.strip().lower()
        loc = location.strip().lower()
        jobs: list[JobPosting] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("jobTitle") or "").strip()
            company = str(item.get("companyName") or item.get("employerName") or "EURES Employer").strip()
            if not title:
                continue

            # Extract location/countries
            place_parts = []
            loc_obj = item.get("location") or item.get("locations") or item.get("postalAddress")
            if isinstance(loc_obj, str):
                place_parts.append(loc_obj)
            elif isinstance(loc_obj, list):
                for p in loc_obj:
                    if isinstance(p, dict):
                        city = p.get("city") or p.get("municipality")
                        country = p.get("country") or p.get("countryCode")
                        if city:
                            place_parts.append(str(city))
                        if country:
                            place_parts.append(str(country))
                    elif isinstance(p, str):
                        place_parts.append(p)
            elif isinstance(loc_obj, dict):
                city = loc_obj.get("city")
                country = loc_obj.get("country")
                if city:
                    place_parts.append(str(city))
                if country:
                    place_parts.append(str(country))

            place = ", ".join(place_parts) if place_parts else str(item.get("country") or "Remote EU")

            raw_tags = item.get("skills") or item.get("tags") or item.get("occupations") or []
            tags = []
            if isinstance(raw_tags, list):
                for t in raw_tags:
                    if isinstance(t, str):
                        tags.append(t.lower())
                    elif isinstance(t, dict):
                        tn = t.get("name") or t.get("label")
                        if tn:
                            tags.append(str(tn).lower())
            if not tags and query.strip():
                tags = [query.strip().lower()]

            description = str(item.get("description") or item.get("jobDescription") or title)
            url = str(item.get("url") or item.get("link") or f"https://ec.europa.eu/eures/job/{item.get('id', 'eu')}")

            hay = f"{title} {company} {place} {' '.join(tags)} {description}".lower()
            if q and q not in hay:
                continue
            if loc and loc not in place.lower() and "eu" not in place.lower() and "remote" not in place.lower():
                continue

            raw_id = str(item.get("id") or item.get("reference") or title)
            digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]
            jobs.append(
                JobPosting(
                    id=f"eures-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=description[:4000],
                    tags=tags[:20],
                    remote="remote" in place.lower() or "eu" in place.lower(),
                    raw={"eures_id": raw_id},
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
                    id=f"eures-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=f"{title} at {company} (offline EURES sample).",
                    tags=tags,
                    remote=True,
                    raw={"offline": True},
                )
            )
            if len(out) >= limit:
                break
        return out
"""EURES (European Job Mobility Portal) Open Data / Public API job scraper adapter with offline fallback."""

from __future__ import annotations

import hashlib
import os

import httpx

from nerajob.config import http_timeout, user_agent
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

_OFFLINE = [
    (
        "Senior Python Developer",
        "EuroTech Solutions GmbH",
        "Brussels / Remote EU",
        ["python", "django", "api", "eu"],
        "https://ec.europa.eu/eures/job/demo-eures-1",
    ),
    (
        "Cloud Infrastructure Engineer",
        "Nordic Systems AB",
        "Stockholm, Sweden",
        ["aws", "kubernetes", "terraform"],
        "https://ec.europa.eu/eures/job/demo-eures-2",
    ),
    (
        "Full Stack Software Engineer",
        "Berlin Digital Hub",
        "Berlin, Germany",
        ["python", "react", "typescript"],
        "https://ec.europa.eu/eures/job/demo-eures-3",
    ),
]


class EuresScraper(BaseScraper):
    """EURES Open API / Public Job Search feed adapter."""

    name = "eures"
    API_URL = "https://ec.europa.eu/eures/eures-ms-search-job-backend/rest/search"

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        if os.getenv("NERAJOB_EURES_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, limit)

        headers = {
            "User-Agent": user_agent(),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        payload = {
            "searchCriteria": {
                "keywords": [{"keyword": query}] if query.strip() else [],
                "page": 1,
                "resultsPerPage": limit,
            }
        }
        try:
            with httpx.Client(timeout=http_timeout(), headers=headers, follow_redirects=True) as client:
                response = client.post(self.API_URL, json=payload)
                response.raise_for_status()
                data = response.json()
        except Exception:
            return self._offline(query, limit)

        items = data.get("pubJobList") or data.get("jobs") or data.get("data") if isinstance(data, dict) else None
        if not isinstance(items, list):
            if isinstance(data, dict):
                for k, v in data.items():
                    if isinstance(v, list):
                        items = v
                        break
            if not isinstance(items, list):
                return self._offline(query, limit)

        q = query.strip().lower()
        loc = location.strip().lower()
        jobs: list[JobPosting] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or item.get("jobTitle") or "").strip()
            company = str(item.get("companyName") or item.get("employerName") or "EURES Employer").strip()
            if not title:
                continue

            place_parts = []
            loc_obj = item.get("location") or item.get("locations") or item.get("postalAddress")
            if isinstance(loc_obj, str):
                place_parts.append(loc_obj)
            elif isinstance(loc_obj, list):
                for p in loc_obj:
                    if isinstance(p, dict):
                        city = p.get("city") or p.get("municipality")
                        country = p.get("country") or p.get("countryCode")
                        if city:
                            place_parts.append(str(city))
                        if country:
                            place_parts.append(str(country))
                    elif isinstance(p, str):
                        place_parts.append(p)
            elif isinstance(loc_obj, dict):
                city = loc_obj.get("city")
                country = loc_obj.get("country")
                if city:
                    place_parts.append(str(city))
                if country:
                    place_parts.append(str(country))

            place = ", ".join(place_parts) if place_parts else str(item.get("country") or "Remote EU")

            raw_tags = item.get("skills") or item.get("tags") or item.get("occupations") or []
            tags = []
            if isinstance(raw_tags, list):
                for t in raw_tags:
                    if isinstance(t, str):
                        tags.append(t.lower())
                    elif isinstance(t, dict):
                        tn = t.get("name") or t.get("label")
                        if tn:
                            tags.append(str(tn).lower())
            if not tags and query.strip():
                tags = [query.strip().lower()]

            description = str(item.get("description") or item.get("jobDescription") or title)
            url = str(item.get("url") or item.get("link") or f"https://ec.europa.eu/eures/job/{item.get('id', 'eu')}")

            hay = f"{title} {company} {place} {' '.join(tags)} {description}".lower()
            if q and q not in hay:
                continue
            if loc and loc not in place.lower() and "eu" not in place.lower() and "remote" not in place.lower():
                continue

            raw_id = str(item.get("id") or item.get("reference") or title)
            digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]
            jobs.append(
                JobPosting(
                    id=f"eures-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=description[:4000],
                    tags=tags[:20],
                    remote="remote" in place.lower() or "eu" in place.lower(),
                    raw={"eures_id": raw_id},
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
                    id=f"eures-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=f"{title} at {company} (offline EURES sample).",
                    tags=tags,
                    remote=True,
                    raw={"offline": True},
                )
            )
            if len(out) >= limit:
                break
        return out
