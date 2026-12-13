"""Tests for the EURES scraper (offline mode & mocked online)."""

import os
from unittest.mock import MagicMock

import pytest

os.environ["NERAJOB_EURES_OFFLINE"] = "1"

from nerajob.scrapers.eures import EuresScraper  # noqa: E402


def test_eures_registered():
    """EURES scraper class is importable and has correct name."""
    assert EuresScraper.name == "eures"
    assert hasattr(EuresScraper, "search")


def test_eures_offline_returns_jobs():
    """Offline mode should return demo job postings."""
    scraper = EuresScraper()
    jobs = scraper.search("python", limit=5)
    assert isinstance(jobs, list)
    assert len(jobs) >= 1
    for job in jobs:
        assert job.source == "eures"
        assert job.id.startswith("eures-")
        assert job.title
        assert job.company
        assert job.url.startswith("https://ec.europa.eu/eures/")


def test_eures_offline_respects_query_filter():
    """Offline filtering should work by query string."""
    scraper = EuresScraper()
    # Query "python" should match Python job
    python_jobs = scraper.search("python", limit=10)
    assert any("python" in j.title.lower() for j in python_jobs)

    # Query "nonexistentxyz" should return empty
    empty_jobs = scraper.search("nonexistentxyz", limit=10)
    assert len(empty_jobs) == 0


@pytest.mark.asyncio
async def test_eures_online_mocked(monkeypatch):
    """Online mode with mocked HTTP response returns parsed jobs."""
    from nerajob.scrapers import eures

    mock_client = MagicMock()
    mock_response = MagicMock()
    mock_response.json.return_value = {
        "pubJobList": [
            {
                "id": "EURES-12345",
                "title": "Mocked Python Engineer",
                "companyName": "MockCorp EU",
                "location": {"city": "Amsterdam", "country": "Netherlands"},
                "skills": ["Python", "Django", "REST"],
                "jobDescription": "Build scalable APIs.",
                "url": "https://ec.europa.eu/eures/job/EURES-12345",
            }
        ]
    }
    mock_response.raise_for_status.return_value = None
    mock_client.post.return_value = mock_response
    mock_client.__enter__.return_value = mock_client
    mock_client.__exit__.return_value = None

    monkeypatch.setattr(eures.httpx, "Client", lambda *a, **kw: mock_client)

    os.environ.pop("NERAJOB_EURES_OFFLINE", None)
    scraper = EuresScraper()
    jobs = scraper.search("python", limit=5)

    assert len(jobs) == 1
    assert jobs[0].title == "Mocked Python Engineer"
    assert jobs[0].company == "MockCorp EU"
    assert "amsterdam" in jobs[0].location.lower()
    assert "python" in [t.lower() for t in jobs[0].tags]
    assert jobs[0].id == "eures-1f0f5e59564e"  # sha1("eures:EURES-12345")[:12]

    os.environ["NERAJOB_EURES_OFFLINE"] = "1"
