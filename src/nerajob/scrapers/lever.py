"""
Lever Public Postings API scraper adapter for NeraJob.
API Reference: https://api.lever.co/v0/postings/{company}
"""

import logging
import re
from typing import Any, Dict, List, Optional, Sequence, Union
import urllib.parse
import urllib.request
import urllib.error
import json

from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

logger = logging.getLogger(__name__)

DEFAULT_LEVER_COMPANIES = ["netflix", "spotify", "palantir"]
SLUG_REGEX = re.compile(r"^[a-zA-Z0-9_-]+$")


class LeverScraper(BaseScraper):
    """
    Adapter for Lever public postings REST API (https://api.lever.co/v0/postings/{company}).
    """

    name: str = "lever"

    def __init__(
        self,
        companies: Optional[Union[str, Sequence[str]]] = None,
        timeout: int = 10,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self.companies = self._sanitize_company_names(companies)
        self.timeout = timeout

    @staticmethod
    def _sanitize_company_names(
        companies: Optional[Union[str, Sequence[str]]]
    ) -> List[str]:
        """
        Strictly sanitizes and validates company site names/slugs.
        """
        if not companies:
            return DEFAULT_LEVER_COMPANIES.copy()

        if isinstance(companies, str):
            raw_list = [c.strip() for c in companies.split(",") if c.strip()]
        else:
            raw_list = [str(c).strip() for c in companies if str(c).strip()]

        sanitized: List[str] = []
        for slug in raw_list:
            slug_clean = slug.lower()
            if SLUG_REGEX.match(slug_clean):
                if slug_clean not in sanitized:
                    sanitized.append(slug_clean)
            else:
                logger.warning(
                    f"[LeverScraper] Ignored invalid company slug: '{slug}'. "
                    "Slugs must contain only alphanumeric characters, hyphens, and underscores."
                )

        return sanitized if sanitized else DEFAULT_LEVER_COMPANIES.copy()

    def _fetch_company_postings(self, company: str) -> List[Dict[str, Any]]:
        """
        Fetches postings JSON payload for a single company from Lever's public API.
        """
        url = f"https://api.lever.co/v0/postings/{company}?mode=json"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "NeraJob-Scraper/1.0",
                "Accept": "application/json",
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                if response.status != 200:
                    logger.warning(
                        f"[LeverScraper] HTTP status {response.status} received for company '{company}'"
                    )
                    return []
                content = response.read().decode("utf-8")
                data = json.loads(content)
                if isinstance(data, list):
                    return data
                logger.warning(
                    f"[LeverScraper] Unexpected JSON response structure for company '{company}'"
                )
                return []
        except urllib.error.HTTPError as e:
            logger.warning(
                f"[LeverScraper] HTTP Error {e.code} fetching postings for company '{company}': {e.reason}"
            )
        except urllib.error.URLError as e:
            logger.warning(
                f"[LeverScraper] Network Error fetching postings for company '{company}': {e.reason}"
            )
        except json.JSONDecodeError as e:
            logger.warning(
                f"[LeverScraper] Invalid JSON response for company '{company}': {e}"
            )
        except Exception as e:
            logger.error(
                f"[LeverScraper] Unexpected error fetching postings for company '{company}': {e}"
            )

        return []

    def _normalize_posting(
        self, posting: Dict[str, Any], company: str
    ) -> Optional[JobPosting]:
        """
        Normalizes a Lever posting dictionary into a JobPosting model instance.
        """
        posting_id = posting.get("id")
        title = posting.get("text")
        if not posting_id or not title:
            return None

        categories = posting.get("categories") or {}
        location = categories.get("location") or "Remote"
        commitment = categories.get("commitment") or ""
        team = categories.get("team") or ""
        department = categories.get("department") or ""
        workplace_type = categories.get("workplaceType") or ""

        # Tags mapping
        tags = []
        for tag in [team, department, commitment, workplace_type]:
            if tag and tag not in tags:
                tags.append(tag)

        # Check for remote status
        is_remote = False
        loc_lower = location.lower()
        wpt_lower = workplace_type.lower()
        if "remote" in loc_lower or "remote" in wpt_lower:
            is_remote = True

        description = posting.get("descriptionPlain") or posting.get("description") or ""
        url = posting.get("hostedUrl") or posting.get("applyUrl") or f"https://jobs.lever.co/{company}/{posting_id}"

        return JobPosting(
            id=f"lever-{company}-{posting_id}",
            title=title,
            company=company.capitalize(),
            location=location,
            is_remote=is_remote,
            description=description,
            url=url,
            tags=tags,
            source=self.name,
        )

    def search(
        self,
        query: Optional[str] = None,
        location: Optional[str] = None,
        limit: Optional[int] = None,
        companies: Optional[Union[str, Sequence[str]]] = None,
    ) -> List[JobPosting]:
        """
        Searches job postings across configured/provided Lever company boards.
        """
        active_companies = (
            self._sanitize_company_names(companies)
            if companies
            else self.companies
        )

        query_lower = query.lower().strip() if query else ""
        location_lower = location.lower().strip() if location else ""

        results: List[JobPosting] = []

        for company in active_companies:
            raw_postings = self._fetch_company_postings(company)
            for raw_p in raw_postings:
                posting = self._normalize_posting(raw_p, company)
                if not posting:
                    continue

                # Filter by keyword search query
                if query_lower:
                    searchable_text = f"{posting.title} {posting.description} {' '.join(posting.tags)}".lower()
                    if query_lower not in searchable_text:
                        continue

                # Filter by location
                if location_lower:
                    if location_lower not in posting.location.lower():
                        continue

                results.append(posting)

                if limit is not None and len(results) >= limit:
                    return results[:limit]

        return results
