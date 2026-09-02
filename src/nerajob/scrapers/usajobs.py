"""USAJOBS official API adapter with offline fallback.

USAJOBS (https://www.usajobs.gov) is the U.S. Federal Government's official
employment site. The public Search API at https://data.usajobs.gov/api/Search
returns currently open federal job announcements.

Authentication (required for live calls):
  1. Register for an API key at https://developer.usajobs.gov/APIRequest/
  2. Set the following environment variables:
     - USAJOBS_API_KEY: Your API key from the developer portal
     - USAJOBS_USER_EMAIL: Email used when requesting the API key
       (sent as the User-Agent header per USAJOBS requirements)

Behaviour:
  - When NERAJOB_USAJOBS_OFFLINE=1 is set, or credentials are missing,
    or the live call fails → deterministic offline fixtures.
  - When both USAJOBS_API_KEY and USAJOBS_USER_EMAIL are set → live API.
  - Defaults to "Public" hiring path (jobs open to U.S. citizens).
  - ResultsPerPage capped at 500 per API limits.

API docs: https://developer.usajobs.gov/api-reference/get-api-search
Rate limits: Max 500 results/page, 10,000 total per query.
Terms: https://developer.usajobs.gov/guides/terms-of-use

Bounty: https://github.com/mergeos-bounties/NeraJob/issues/8 (50 MRG)
"""

from __future__ import annotations

import hashlib
import os

import httpx

from nerajob.config import http_timeout
from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper


_OFFLINE: list[tuple[str, str, str, list[str], str, str]] = [
    (
        "IT Specialist (INFOSEC/NETWORK)",
        "Space and Naval Warfare Systems Command",
        "Point Loma Complex, San Diego, California",
        ["information technology", "cybersecurity", "network", "federal"],
        "https://www.usajobs.gov/GetJob/ViewDetails/21947200",
        "This announcement is being used to recruit qualified individuals under OPM Direct Hire Authority. Major duties include network security, intrusion detection, and vulnerability assessment. U.S. citizenship required.",
    ),
    (
        "Software Engineer",
        "Department of Veterans Affairs",
        "Washington, DC",
        ["software development", "python", "java", "aws", "federal", "remote"],
        "https://www.usajobs.gov/GetJob/ViewDetails/21947201",
        "Develop and maintain veteran-facing applications. Experience with Python, Java, AWS, and DevOps practices. Telework eligible. U.S. citizenship required.",
    ),
    (
        "Data Scientist",
        "National Institutes of Health",
        "Bethesda, Maryland",
        ["data science", "python", "machine learning", "r", "federal", "research"],
        "https://www.usajobs.gov/GetJob/ViewDetails/21947202",
        "Apply advanced statistical and machine learning techniques to biomedical research data. PhD preferred. Hybrid schedule available. U.S. citizenship required.",
    ),
    (
        "Cybersecurity Analyst",
        "Department of Homeland Security",
        "Arlington, Virginia",
        ["cybersecurity", "incident response", "siem", "federal", "security clearance"],
        "https://www.usajobs.gov/GetJob/ViewDetails/21947203",
        "Monitor and analyze security events across federal networks. Secret clearance required. Experience with Splunk, CrowdStrike, and MITRE ATT&CK framework.",
    ),
    (
        "Human Resources Specialist",
        "U.S. Office of Personnel Management",
        "Washington, DC",
        ["human resources", "federal hiring", "classification", "staffing"],
        "https://www.usajobs.gov/GetJob/ViewDetails/21947204",
        "Provide HR support for federal hiring actions. Knowledge of OPM regulations, classification standards, and veterans' preference. Telework eligible.",
    ),
]


class USAJOBSscraper(BaseScraper):
    """https://data.usajobs.gov/api/Search — U.S. Federal Government job search API."""

    name = "usajobs"
    BASE_URL = "https://data.usajobs.gov/api/Search"

    def search(
        self,
        query: str = "",
        location: str = "",
        limit: int = 20,
    ) -> list[JobPosting]:
        """Search USAJOBS for federal jobs matching *query* and *location*.

        Parameters
        ----------
        query : str
            Free-text keyword search (maps to Keyword parameter).
        location : str
            Location name (maps to LocationName parameter, e.g., "Washington, DC").
        limit : int
            Max results to return (capped at API page size 500).

        Returns
        -------
        list[JobPosting]
            Matched job postings, or offline fixtures on failure.
        """
        if os.getenv("NERAJOB_USAJOBS_OFFLINE", "").strip().lower() in {"1", "true", "yes"}:
            return self._offline(query, location, limit)

        api_key = os.getenv("USAJOBS_API_KEY", "").strip()
        user_email = os.getenv("USAJOBS_USER_EMAIL", "").strip()
        if not api_key or not user_email:
            return self._offline(query, location, limit)

        headers = {
            "Host": "data.usajobs.gov",
            "User-Agent": user_email,
            "Authorization-Key": api_key,
            "Accept": "application/json",
        }
        params: dict[str, str | int] = {
            "ResultsPerPage": max(1, min(limit, 500)),
            "WhoMayApply": "public",
        }
        if query.strip():
            params["Keyword"] = query.strip()
        if location.strip():
            params["LocationName"] = location.strip()

        try:
            with httpx.Client(
                timeout=http_timeout(),
                headers=headers,
                follow_redirects=True,
            ) as client:
                response = client.get(self.BASE_URL, params=params)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return self._offline(query, location, limit)

        search_result = payload.get("SearchResult") if isinstance(payload, dict) else {}
        results = search_result.get("SearchResultItems") if isinstance(search_result, dict) else []
        if not isinstance(results, list):
            return self._offline(query, location, limit)

        q = query.strip().lower()
        loc = location.strip().lower()
        jobs: list[JobPosting] = []
        for item in results:
            if not isinstance(item, dict):
                continue
            posting = self._posting_from_api(item)
            if posting is None:
                continue
            hay = (
                f"{posting.title} {posting.company} {posting.location} "
                f"{' '.join(posting.tags)} {posting.description}"
            ).lower()
            if q and q not in hay:
                continue
            if loc and loc not in posting.location.lower() and "remote" not in posting.location.lower():
                continue
            jobs.append(posting)
            if len(jobs) >= limit:
                break

        return jobs if jobs else self._offline(query, location, limit)

    def _posting_from_api(self, item: dict) -> JobPosting | None:
        """Convert a USAJOBS API result dict to a JobPosting.

        API field reference (MatchedObjectDescriptor):
          - MatchedObjectId (str)          -> control number
          - PositionID (str)               -> job announcement number
          - PositionTitle (str)            -> job title
          - PositionURI (str)              -> URL to view job on USAJOBS
          - ApplyURI (list[str])           -> URL(s) to apply
          - PositionLocationDisplay (str)  -> formatted location string
          - PositionLocation (list[dict])  -> structured location details
          - OrganizationName (str)         -> hiring agency name
          - DepartmentName (str)           -> department name
          - JobCategory (list[dict])       -> job categories with Name/Code
          - PositionSchedule (list[dict])  -> schedule type (Full Time, etc.)
          - PositionOfferingType (list[dict]) -> offering type (Permanent, etc.)
          - PositionRemuneration (list[dict]) -> salary range
          - QualificationSummary (str)     -> qualifications summary
          - UserArea.Details.JobSummary (str) -> job summary
          - UserArea.Details.MajorDuties (str) -> major duties
        """
        descriptor = item.get("MatchedObjectDescriptor") if isinstance(item, dict) else {}
        if not isinstance(descriptor, dict):
            return None

        title = str(descriptor.get("PositionTitle") or "").strip()
        if not title:
            return None

        company = str(descriptor.get("OrganizationName") or descriptor.get("DepartmentName") or "").strip()
        if not company:
            company = "U.S. Federal Government"

        place = str(descriptor.get("PositionLocationDisplay") or "").strip()
        if not place:
            loc_list = descriptor.get("PositionLocation") or []
            if isinstance(loc_list, list) and loc_list:
                first_loc = loc_list[0]
                if isinstance(first_loc, dict):
                    place = str(first_loc.get("LocationName") or "").strip()
        if not place:
            place = "United States"

        url = str(descriptor.get("PositionURI") or "").strip()
        if not url:
            apply_uris = descriptor.get("ApplyURI") or []
            if isinstance(apply_uris, list) and apply_uris:
                url = str(apply_uris[0]).strip()

        desc_parts = []
        for field in ("QualificationSummary", "JobSummary", "MajorDuties"):
            val = descriptor.get(field)
            if isinstance(val, str) and val.strip():
                desc_parts.append(val.strip())
            elif field in ("JobSummary", "MajorDuties"):
                user_area = descriptor.get("UserArea") or {}
                details = user_area.get("Details") if isinstance(user_area, dict) else {}
                val = details.get(field) if isinstance(details, dict) else None
                if isinstance(val, str) and val.strip():
                    desc_parts.append(val.strip())
        description = "\n\n".join(desc_parts)[:4000]

        tags: list[str] = []
        for cat in descriptor.get("JobCategory") or []:
            if isinstance(cat, dict):
                name = str(cat.get("Name") or "").strip().lower()
                if name:
                    tags.append(name)
        for sched in descriptor.get("PositionSchedule") or []:
            if isinstance(sched, dict):
                name = str(sched.get("Name") or "").strip().lower()
                if name:
                    tags.append(name)
        for offer in descriptor.get("PositionOfferingType") or []:
            if isinstance(offer, dict):
                name = str(offer.get("Name") or "").strip().lower()
                if name:
                    tags.append(name)
        tags = sorted(set(tags))

        salary_str = ""
        for rem in descriptor.get("PositionRemuneration") or []:
            if isinstance(rem, dict):
                min_range = rem.get("MinimumRange")
                max_range = rem.get("MaximumRange")
                interval = rem.get("RateIntervalCode")
                if min_range or max_range:
                    low = f"${int(min_range):,}" if min_range else ""
                    high = f"${int(max_range):,}" if max_range else ""
                    per = f" {interval}" if interval else ""
                    salary_str = f"{low}–{high}{per}" if low and high else (low or high) + per
                    break

        remote = "remote" in place.lower() or "telework" in description.lower()

        raw_id = str(item.get("MatchedObjectId") or descriptor.get("PositionID") or f"{company}:{title}")
        digest = hashlib.sha1(f"{self.name}:{raw_id}".encode()).hexdigest()[:12]

        return JobPosting(
            id=f"{self.name}-{digest}",
            source=self.name,
            title=title,
            company=company,
            location=place,
            url=url,
            description=description,
            tags=tags[:20],
            salary=salary_str,
            remote=remote,
            raw=item,
        )

    def _offline(self, query: str, location: str, limit: int) -> list[JobPosting]:
        """Return deterministic offline fixtures filtered by query + location."""
        q = query.strip().lower()
        loc = location.strip().lower()
        jobs: list[JobPosting] = []
        for title, company, place, tags, url, desc in _OFFLINE:
            hay = f"{title} {company} {place} {' '.join(tags)} {desc}".lower()
            if q and q not in hay:
                continue
            if loc and loc not in place.lower() and "remote" not in place.lower():
                continue
            digest = hashlib.sha1(f"{self.name}:{title}:{company}".encode()).hexdigest()[:12]
            jobs.append(
                JobPosting(
                    id=f"{self.name}-{digest}",
                    source=self.name,
                    title=title,
                    company=company,
                    location=place,
                    url=url,
                    description=desc,
                    tags=tags[:20],
                    remote="remote" in place.lower() or "telework" in desc.lower(),
                )
            )
            if len(jobs) >= limit:
                break
        if not jobs and not q:
            for title, company, place, tags, url, desc in _OFFLINE[:limit]:
                digest = hashlib.sha1(f"{self.name}:{title}:{company}".encode()).hexdigest()[:12]
                jobs.append(
                    JobPosting(
                        id=f"{self.name}-{digest}",
                        source=self.name,
                        title=title,
                        company=company,
                        location=place,
                        url=url,
                        description=desc,
                        tags=tags[:20],
                        remote="remote" in place.lower() or "telework" in desc.lower(),
                    )
                )
        return jobs


# Alias for backward compatibility
USAJOBSScraper = USAJOBSscraper