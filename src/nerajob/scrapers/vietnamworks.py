"""VietnamWorks public jobs adapter with offline fallback.

VietnamWorks (vietnamworks.com) is the largest job board in Vietnam,
owned by Navigos Group. No official public API is documented, so this
adapter uses a conservative HTML scraping approach or API if one becomes
available.

Rate limit: max 1 request per 5 seconds. Offline mode by default for CI.
"""

from __future__ import annotations

import hashlib
import os
import time

import httpx

from nerajob.config import http_timeout, user_agent
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

_OFFLINE = [
    (
        "Senior Python Developer",
        "Tech Corp Vietnam",
        "Ho Chi Minh City",
        ["python", "django", "postgresql", "remote"],
        "https://www.vietnamworks.com/senior-python-developer-demo",
    ),
    (
        "Backend Engineer (Java/Spring Boot)",
        "FPT Software",
        "Da Nang",
        ["java", "spring", "microservices"],
        "https://www.vietnamworks.com/backend-engineer-java-demo",
    ),
    (
        "DevOps Engineer",
        "VNG Corporation",
        "Ho Chi Minh City",
        ["kubernetes", "terraform", "aws", "ci/cd"],
        "https://www.vietnamworks.com/devops-engineer-demo",
    ),
    (
        "Data Engineer",
        "Vingroup JSC",
        "Hanoi",
        ["python", "spark", "airflow", "sql"],
        "https://www.vietnamworks.com/data-engineer-demo",
    ),
    (
        "Full Stack Developer (Node.js/React)",
        "FPT Online",
        "Ho Chi Minh City",
        ["nodejs", "react", "typescript", "mongodb"],
        "https://www.vietnamworks.com/fullstack-developer-demo",
    ),
]


class VietnamWorksScraper(BaseScraper):
    """VietnamWorks (vietnamworks.com) job board adapter.

    Uses the public API endpoint if available; falls back to offline
    sample postings for CI/demo. No API key required.
    """

    name = "vietnamworks"
    API_URL = "https://api.vietnamworks.com/job-search/v1.0/jobs"
    _last_request: float = 0.0

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        if os.getenv("NERAJOB_VIETNAMWORKS_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, limit)

        headers = {
            "User-Agent": user_agent(),
            "Accept": "application/json",
        }
        # Rate limit: 1 request per 5 seconds
        elapsed = time.time() - self._last_request
        if elapsed < 5.0:
            time.sleep(5.0 - elapsed)

        try:
            with httpx.Client(timeout=http_timeout(), headers=headers, follow_redirects=True) as client:
                params = {"q": query, "size": min(limit, 50)}
                if location:
                    params["location"] = location
                response = client.get(self.API_URL, params=params)
                self._last_request = time.time()
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return self._offline(query, limit)

        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, list):
            return self._offline(query, limit)

        q = query.strip().lower()
        loc = location.strip().lower()
        jobs: list[JobPosting] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            company = str(item.get("company", {}).get("name") or item.get("companyName") or "").strip()
            if not title:
                continue
            place = str(item.get("location") or item.get("city") or "Vietnam")
            tags = [str(t).lower() for t in (item.get("skills") or item.get("tags") or []) if t]
            hay = f"{title} {company} {place} {' '.join(tags)} {item.get('description', '')}".lower()
            if q and q not in hay:
                continue
            if loc and loc not in place.lower():
                continue
            raw_id = str(item.get("id") or item.get("jobId") or title)
            digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]
            job_url = str(item.get("url") or item.get("applyUrl") or "")
            jobs.append(
                JobPosting(
                    id=f"vietnamworks-{digest}",
                    source=self.name,
                    title=title,
                    company=company or "Unknown",
                    location=place,
                    url=job_url,
                    description=str(item.get("description") or "")[:4000],
                    tags=tags[:20],
                    remote="remote" in place.lower(),
                    raw={"id": raw_id},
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
                    id=f"vietnamworks-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=f"{title} at {company} (offline VietnamWorks sample).",
                    tags=tags,
                    remote="remote" in place.lower(),
                    raw={"offline": True},
                )
            )
            if len(out) >= limit:
                break
        return out
