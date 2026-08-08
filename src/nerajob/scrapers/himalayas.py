"""Himalayas remote jobs public API adapter with offline fallback."""

from __future__ import annotations

import hashlib
import os
import urllib.parse

import httpx

from nerajob.config import http_timeout, user_agent
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

_OFFLINE = [
    (
        "Social Media and Creative Manager",
        "Tala",
        "Mexico",
        ["brand", "marketing", "social-media"],
        "https://himalayas.app/companies/tala/jobs/social-media-and-creative-manager",
    ),
    (
        "Systems Migration & Support Specialist",
        "Asset Living",
        "United States",
        ["it", "support", "systems"],
        "https://himalayas.app/companies/asset-living/jobs/systems-migration-support-specialist",
    ),
    (
        "Mobile Automation Engineer",
        "CXT Software",
        "Argentina",
        ["qa", "automation", "playwright"],
        "https://himalayas.app/companies/cxt-software/jobs/mobile-automation-engineer",
    ),
]


class HimalayasScraper(BaseScraper):
    """
    Himalayas remote jobs API.
    
    Docs: https://himalayas.app/jobs/api
    Endpoints:
      - Unfiltered: https://himalayas.app/jobs/api?offset=0&limit=20
      - Search: https://himalayas.app/jobs/api/search?q=query
    """

    name = "himalayas"
    API_URL = "https://himalayas.app/jobs/api"
    SEARCH_URL = "https://himalayas.app/jobs/api/search"

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        if os.getenv("NERAJOB_HIMALAYAS_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, limit)

        headers = {
            "User-Agent": user_agent(),
            "Accept": "application/json",
        }
        
        q = query.strip()
        loc = location.strip().lower()
        
        # Build URL
        if q:
            url = f"{self.SEARCH_URL}?q={urllib.parse.quote(q)}"
        else:
            url = f"{self.API_URL}?limit={limit}"

        try:
            with httpx.Client(timeout=http_timeout(), headers=headers, follow_redirects=True) as client:
                response = client.get(url)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return self._offline(query, limit)

        jobs_raw = payload.get("jobs") if isinstance(payload, dict) else None
        if not isinstance(jobs_raw, list):
            return self._offline(query, limit)

        jobs: list[JobPosting] = []
        for item in jobs_raw:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            company = str(item.get("companyName") or "").strip()
            if not title:
                continue
            
            tags = [str(t).lower() for t in (item.get("categories") or []) if t]
            
            loc_restrictions = item.get("locationRestrictions") or []
            place = ", ".join(loc_restrictions) if isinstance(loc_restrictions, list) else str(loc_restrictions)
            if not place:
                place = "Remote"

            hay = f"{title} {company} {place} {' '.join(tags)} {item.get('description', '')} {item.get('excerpt', '')}".lower()
            if q.lower() and q.lower() not in hay:
                continue
            if loc and loc not in place.lower() and "remote" not in place.lower():
                continue

            url = str(item.get("applicationLink") or item.get("guid") or "")
            raw_id = str(item.get("guid") or title)
            digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]
            
            jobs.append(
                JobPosting(
                    id=f"himalayas-{digest}",
                    source=self.name,
                    title=title,
                    company=company or "Unknown",
                    location=place,
                    url=url,
                    description=str(item.get("description") or item.get("excerpt") or "")[:4000],
                    tags=tags[:20],
                    remote=True,
                    raw={"guid": raw_id},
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
            digest = hashlib.sha1(f"{self.name}:{title}:{company}".encode()).hexdigest()[:12]
            out.append(
                JobPosting(
                    id=f"himalayas-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=f"{title} at {company} (offline Himalayas sample).",
                    tags=tags,
                    remote=True,
                    raw={"offline": True},
                )
            )
            if len(out) >= limit:
                break
        return out
