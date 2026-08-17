"""Himalayas remote jobs API adapter for NeraJob."""

from __future__ import annotations

import hashlib
import json
import urllib.parse
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper
from nerajob.config import http_timeout, user_agent


class HimalayasScraper(BaseScraper):
    """
    Himalayas public job board adapter.

    Himalayas provides a JSON feed at:
        https://himalayas.app/jobs/api

    Usage::

        scraper = HimalayasScraper()
        scraper.search(query="design", limit=10)

    Bounty: https://github.com/mergeos-bounties/NeraJob/issues/5
    """

    name = "himalayas"
    BASE_URL = "https://himalayas.app/jobs/api"

    def search(self, query: str, location: str = "", limit: int = 20) -> list[JobPosting]:
        # The Himalayas API returns a list of jobs in the 'jobs' array
        # Optional params like `limit` and `offset` are supported by the API.
        
        q = query.strip().lower()
        loc = location.strip().lower()
        results: list[JobPosting] = []

        params = {"limit": limit * 2}
        
        url = f"{self.BASE_URL}?{urllib.parse.urlencode(params)}"
        req = Request(url, headers={"User-Agent": user_agent(), "Accept": "application/json"})

        try:
            with urlopen(req, timeout=http_timeout()) as resp:
                data = json.loads(resp.read().decode())
                jobs_data = data.get("jobs", [])
        except (HTTPError, URLError, json.JSONDecodeError, OSError):
            jobs_data = []

        for item in jobs_data:
            if len(results) >= limit:
                break

            job = self._normalize(item)
            hay = f"{job.title} {job.description} {' '.join(job.tags)}".lower()

            if q and q not in hay:
                continue
            if loc and loc not in job.location.lower():
                continue

            results.append(job)

        return results

    def _normalize(self, raw: dict) -> JobPosting:
        title = raw.get("title", "") or ""
        desc = (raw.get("description", "") or "")[:4000]
        url = raw.get("applicationLink", "") or raw.get("guid", "")
        company = raw.get("companyName", "") or ""
        location = raw.get("location", "") or "Remote"
        
        raw_id = raw.get("guid") or title
        digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]

        return JobPosting(
            id=f"himalayas-{digest}",
            source=self.name,
            title=title,
            company=company,
            location=location,
            url=url,
            description=_strip_html(desc),
            tags=raw.get("categories", []),
            salary="",
            remote="remote" in location.lower(),
            raw={"himalayas_id": raw_id},
        )

def _strip_html(value: str) -> str:
    import re
    text = re.sub(r"<[^>]+>", " ", value)
    return re.sub(r"\s+", " ", text).strip()
