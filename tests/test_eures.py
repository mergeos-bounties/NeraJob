from nerajob.scrapers.registry import available_scrapers, get_scraper


def test_eures_registered() -> None:
    assert "eures" in available_scrapers()


def test_eures_offline(monkeypatch) -> None:
    monkeypatch.setenv("NERAJOB_EURES_OFFLINE", "1")
    jobs = get_scraper("eures").search("python", limit=5)
    assert jobs
    assert all(j.source == "eures" for j in jobs)


def test_eures_online_mocked(monkeypatch) -> None:
    """Test the online EURES path with a mocked HTTP response."""
    mock_payload = {
        "pubJobList": [
            {
                "id": "eu-101",
                "title": "Senior Python Engineer",
                "companyName": "EuroCorp NV",
                "location": [{"city": "Brussels", "country": "Belgium"}],
                "skills": ["python", "django", "eu-standards"],
                "url": "https://ec.europa.eu/eures/job/101",
                "description": "Looking for a senior Python engineer in Brussels...",
            },
            {
                "id": "eu-102",
                "title": "DevOps Specialist",
                "companyName": "Cloud Berlin",
                "location": [{"city": "Berlin", "country": "Germany"}],
                "skills": ["aws", "terraform"],
                "url": "https://ec.europa.eu/eures/job/102",
                "description": "DevOps role with AWS...",
            },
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

        def post(self, url, *args, **kwargs):
            return MockResponse(mock_payload)

    monkeypatch.setattr("httpx.Client", MockClient)
    monkeypatch.delenv("NERAJOB_EURES_OFFLINE", raising=False)

    jobs_python = get_scraper("eures").search("python", limit=5)
    assert len(jobs_python) == 1
    assert jobs_python[0].title == "Senior Python Engineer"
    assert jobs_python[0].company == "EuroCorp NV"
    assert "Brussels" in jobs_python[0].location
    assert "python" in jobs_python[0].tags

    jobs_all = get_scraper("eures").search("", limit=5)
    assert len(jobs_all) == 2
    assert all(j.source == "eures" for j in jobs_all)
from nerajob.scrapers.registry import available_scrapers, get_scraper


def test_eures_registered() -> None:
    assert "eures" in available_scrapers()


def test_eures_offline(monkeypatch) -> None:
    monkeypatch.setenv("NERAJOB_EURES_OFFLINE", "1")
    jobs = get_scraper("eures").search("python", limit=5)
    assert jobs
    assert all(j.source == "eures" for j in jobs)


def test_eures_online_mocked(monkeypatch) -> None:
    """Test the online EURES path with a mocked HTTP response."""
    mock_payload = {
        "pubJobList": [
            {
                "id": "eu-101",
                "title": "Senior Python Engineer",
                "companyName": "EuroCorp NV",
                "location": [{"city": "Brussels", "country": "Belgium"}],
                "skills": ["python", "django", "eu-standards"],
                "url": "https://ec.europa.eu/eures/job/101",
                "description": "Looking for a senior Python engineer in Brussels...",
            },
            {
                "id": "eu-102",
                "title": "DevOps Specialist",
                "companyName": "Cloud Berlin",
                "location": [{"city": "Berlin", "country": "Germany"}],
                "skills": ["aws", "terraform"],
                "url": "https://ec.europa.eu/eures/job/102",
                "description": "DevOps role with AWS...",
            },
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

        def post(self, url, *args, **kwargs):
            return MockResponse(mock_payload)

    monkeypatch.setattr("httpx.Client", MockClient)
    monkeypatch.delenv("NERAJOB_EURES_OFFLINE", raising=False)

    jobs_python = get_scraper("eures").search("python", limit=5)
    assert len(jobs_python) == 1
    assert jobs_python[0].title == "Senior Python Engineer"
    assert jobs_python[0].company == "EuroCorp NV"
    assert "Brussels" in jobs_python[0].location
    assert "python" in jobs_python[0].tags

    jobs_all = get_scraper("eures").search("", limit=5)
    assert len(jobs_all) == 2
    assert all(j.source == "eures" for j in jobs_all)
