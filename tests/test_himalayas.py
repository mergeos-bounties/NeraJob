from nerajob.scrapers.registry import available_scrapers, get_scraper


def test_himalayas_registered() -> None:
    assert "himalayas" in available_scrapers()


def test_himalayas_offline(monkeypatch) -> None:
    monkeypatch.setenv("NERAJOB_HIMALAYAS_OFFLINE", "1")
    jobs = get_scraper("himalayas").search("automation", limit=5)
    assert len(jobs) >= 1
    assert all(j.source == "himalayas" for j in jobs)


def test_himalayas_online_mocked(monkeypatch) -> None:
    """Test the online path with a mocked HTTP response."""
    mock_payload = {
        "updatedAt": 1786188991,
        "offset": 0,
        "limit": 2,
        "totalCount": 98863,
        "jobs": [
            {
                "title": "Mobile Automation Engineer",
                "companyName": "CXT Software",
                "companySlug": "cxt-software",
                "categories": ["QA-Engineer", "Automation-Testing"],
                "locationRestrictions": ["Argentina"],
                "description": "We are looking for a Mobile Automation Engineer...",
                "pubDate": 1786189418,
                "applicationLink": "https://himalayas.app/companies/cxt-software/jobs/mobile-automation-engineer",
                "guid": "https://himalayas.app/companies/cxt-software/jobs/mobile-automation-engineer"
            },
            {
                "title": "Social Media Manager",
                "companyName": "Tala",
                "companySlug": "tala",
                "categories": ["Marketing"],
                "locationRestrictions": ["Mexico"],
                "description": "About Tala...",
                "pubDate": 1786188991,
                "applicationLink": "https://himalayas.app/companies/tala/jobs/social-media-and-creative-manager",
                "guid": "https://himalayas.app/companies/tala/jobs/social-media-and-creative-manager"
            }
        ]
    }

    class MockResponse:
        def __init__(self, json_data, status_code=200):
            self._json = json_data
            self.status_code = status_code

        def json(self):
            return self._json

        def raise_for_status(self):
            if self.status_code >= 400:
                raise Exception(f"HTTP {self.status_code}")

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def get(self, url, *args, **kwargs):
            return MockResponse(mock_payload)

    # Patch httpx.Client to return our mock
    monkeypatch.setattr("httpx.Client", MockClient)
    # Ensure offline mode is not set
    monkeypatch.delenv("NERAJOB_HIMALAYAS_OFFLINE", raising=False)

    # With query="automation", only the Automation job should match
    jobs_automation = get_scraper("himalayas").search("automation", limit=5)
    assert len(jobs_automation) == 1
    assert jobs_automation[0].title == "Mobile Automation Engineer"
    assert jobs_automation[0].company == "CXT Software"
    assert jobs_automation[0].location == "Argentina"
    assert "qa-engineer" in jobs_automation[0].tags

    # Without query, both jobs should be returned
    jobs_all = get_scraper("himalayas").search("", limit=5)
    assert len(jobs_all) == 2
    assert all(j.source == "himalayas" for j in jobs_all)
    assert jobs_all[1].title == "Social Media Manager"
    assert jobs_all[1].company == "Tala"
