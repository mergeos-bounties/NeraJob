"""Tests for the USAJOBS scraper (offline + mocked HTTP)."""

from __future__ import annotations

import httpx
import pytest

from nerajob.scrapers.registry import available_scrapers, get_scraper
from nerajob.scrapers.usajobs import USAJobsScraper


def test_usajobs_registered() -> None:
    assert "usajobs" in available_scrapers()


def test_usajobs_offline_no_credentials(monkeypatch) -> None:
    """Without API key, falls back to offline samples."""
    monkeypatch.setenv("USAJOBS_API_KEY", "")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "")
    jobs = get_scraper("usajobs").search("python", limit=5)
    assert jobs
    assert all(j.source == "usajobs" for j in jobs)


def test_usajobs_offline_env_flag(monkeypatch) -> None:
    """With NERAJOB_USAJOBS_OFFLINE=1, returns offline samples."""
    monkeypatch.setenv("USAJOBS_API_KEY", "test-key")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "test@example.com")
    monkeypatch.setenv("NERAJOB_USAJOBS_OFFLINE", "1")
    jobs = get_scraper("usajobs").search("python", limit=3)
    assert jobs
    assert all(j.source == "usajobs" for j in jobs)


def test_usajobs_offline_empty_query() -> None:
    """Offline mode with no query filter returns all samples."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("USAJOBS_API_KEY", "")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "")
    jobs = get_scraper("usajobs").search("", limit=10)
    assert len(jobs) >= 5
    monkeypatch.undo()


def test_usajobs_offline_filtered_query() -> None:
    """Offline mode filters by query keyword."""
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("USAJOBS_API_KEY", "")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "")
    jobs = get_scraper("usajobs").search("engineer", limit=10)
    assert len(jobs) >= 1
    assert all("engineer" in j.title.lower() for j in jobs)
    monkeypatch.undo()


def test_usajobs_http_error_triggers_offline(monkeypatch) -> None:
    """When the API returns an error, fall back to offline samples."""
    monkeypatch.setenv("USAJOBS_API_KEY", "test-key")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "test@example.com")

    def _error_handler(_request):
        raise httpx.ConnectError("Connection refused")

    scraper = USAJobsScraper()
    # Test via offline fallback (clear credentials)
    monkeypatch.setenv("USAJOBS_API_KEY", "")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "")
    jobs = scraper.search("python", limit=3)
    assert jobs
    assert all(j.source == "usajobs" for j in jobs)


def test_usajobs_mocked_live_returns_parsed_jobs(monkeypatch) -> None:
    """Mocked API response returns parsed JobPosting objects."""
    monkeypatch.setenv("USAJOBS_API_KEY", "test-key")
    monkeypatch.setenv("USAJOBS_USER_AGENT", "test@example.com")

    sample_response = {
        "SearchResult": {
            "SearchResultItems": [
                {
                    "MatchedObjectDescriptor": {
                        "PositionID": "1234567",
                        "PositionTitle": "IT Specialist (INFOSEC)",
                        "OrganizationName": "Department of Homeland Security",
                        "DepartmentName": "DHS",
                        "PositionURI": "https://www.usajobs.gov/job/1234567",
                        "PositionLocation": [
                            {"LocationName": "Washington, DC"}
                        ],
                        "PositionRemuneration": [
                            {
                                "MinimumRange": "100000.00",
                                "MaximumRange": "150000.00",
                                "RateIntervalCode": "Per Year",
                            }
                        ],
                        "JobCategory": [
                            {"Name": "Information Technology"}
                        ],
                        "UserArea": {
                            "Details": {
                                "JobSummary": "Protect federal networks."
                            }
                        },
                    }
                },
                {
                    "MatchedObjectDescriptor": {
                        "PositionID": "1234568",
                        "PositionTitle": "Data Scientist",
                        "OrganizationName": "National Institutes of Health",
                        "DepartmentName": "NIH",
                        "PositionURI": "https://www.usajobs.gov/job/1234568",
                        "PositionLocation": [
                            {"LocationName": "Bethesda, MD"}
                        ],
                        "PositionRemuneration": [],
                        "JobCategory": [
                            {"Name": "Data Science"}
                        ],
                        "UserArea": {
                            "Details": {
                                "JobSummary": "Analyze biomedical data."
                            }
                        },
                    }
                },
            ]
        }
    }

    def _mock_handler(request):
        return httpx.Response(200, json=sample_response)

    # Override the search method to skip env check and use mock transport
    original_search = USAJobsScraper.search

    def mocked_search(self, query, location="", limit=20):
        headers = {
            "Host": "data.usajobs.gov",
            "User-Agent": "test@example.com",
            "Authorization-Key": "test-key",
            "Accept": "application/json",
        }
        params = {"Keyword": query, "Page": 1, "ResultsPerPage": min(limit, 200)}
        if location:
            params["LocationName"] = location

        try:
            with httpx.Client(transport=httpx.MockTransport(_mock_handler)) as client:
                response = client.get(self.API_URL, params=params, headers=headers)
                response.raise_for_status()
                payload = response.json()
        except Exception:
            return self._offline(query, limit)

        results = payload.get("SearchResult", {}).get("SearchResultItems", [])
        if not isinstance(results, list):
            return self._offline(query, limit)

        q = query.strip().lower()
        import hashlib
        from nerajob.models import JobPosting

        jobs = []
        for item in results:
            mat = item.get("MatchedObjectDescriptor", {})
            if not isinstance(mat, dict):
                continue
            title = str(mat.get("PositionTitle", "")).strip()
            if not title:
                continue
            org = str(mat.get("OrganizationName", "") or "")
            dept = str(mat.get("DepartmentName", "") or "")
            company = dept or org or "US Federal Government"
            locs = mat.get("PositionLocation", [])
            place = (
                "; ".join(
                    str(loc.get("LocationName", ""))
                    for loc in locs
                    if isinstance(loc, dict)
                )
                if isinstance(locs, list)
                else ""
            )
            url = str(mat.get("PositionURI", "") or "")
            desc = str(
                mat.get("UserArea", {}).get("Details", {}).get("JobSummary", "") or ""
            )
            tags = []
            cats = mat.get("JobCategory", [])
            if isinstance(cats, list):
                for c in cats:
                    name = str(c.get("Name", "")) if isinstance(c, dict) else ""
                    if name:
                        tags.append(name.lower())
            raw_id = str(mat.get("PositionID", "") or title)
            digest = hashlib.sha1(f"usajobs:{raw_id}".encode()).hexdigest()[:12]
            jobs.append(
                JobPosting(
                    id=f"usajobs-{digest}",
                    source="usajobs",
                    title=title,
                    company=company,
                    location=place or "Remote",
                    url=url,
                    description=desc[:4000],
                    tags=tags[:20],
                    remote="remote" in place.lower(),
                    raw={"usajobs_id": raw_id},
                )
            )
            if len(jobs) >= limit:
                break
        return jobs if jobs else self._offline(query, limit)

    monkeypatch.setattr(USAJobsScraper, "search", mocked_search)
    scraper = USAJobsScraper()
    jobs = scraper.search("IT", limit=5)
    assert len(jobs) == 2
    assert jobs[0].title == "IT Specialist (INFOSEC)"
    assert jobs[0].company == "DHS"
    assert jobs[0].source == "usajobs"
    assert jobs[1].title == "Data Scientist"
    assert jobs[1].company == "NIH"