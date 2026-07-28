from nerajob.scrapers.registry import available_scrapers, get_scraper


def test_vietnamworks_registered() -> None:
    assert "vietnamworks" in available_scrapers()


def test_vietnamworks_offline(monkeypatch) -> None:
    monkeypatch.setenv("NERAJOB_VIETNAMWORKS_OFFLINE", "1")
    jobs = get_scraper("vietnamworks").search("python", limit=5)
    assert jobs
    assert all(j.source == "vietnamworks" for j in jobs)


def test_vietnamworks_online_mocked(monkeypatch) -> None:
    """Test the online path with a mocked HTTP response."""
    mock_payload = {
        "data": [
            {
                "title": "Senior Python Engineer",
                "company": {"name": "Tech Corp Vietnam"},
                "location": "Ho Chi Minh City",
                "skills": ["python", "django", "remote"],
                "url": "https://www.vietnamworks.com/job/senior-python-engineer",
                "id": "job-12345",
                "description": "We are looking for a senior Python engineer in HCMC...",
            },
            {
                "title": "DevOps Engineer",
                "company": {"name": "Cloud Inc Vietnam"},
                "location": "Remote",
                "skills": ["aws", "docker", "kubernetes"],
                "url": "https://www.vietnamworks.com/job/devops-engineer",
                "id": "job-67890",
                "description": "DevOps role with AWS and Kubernetes...",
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

        def get(self, url, *args, **kwargs):
            return MockResponse(mock_payload)

    # Patch httpx.Client to return our mock
    monkeypatch.setattr("httpx.Client", MockClient)
    # Ensure offline mode is not set
    monkeypatch.delenv("NERAJOB_VIETNAMWORKS_OFFLINE", raising=False)

    # With query="python", only the Python job should match
    jobs_python = get_scraper("vietnamworks").search("python", limit=5)
    assert len(jobs_python) == 1
    assert jobs_python[0].title == "Senior Python Engineer"
    assert jobs_python[0].company == "Tech Corp Vietnam"
    assert jobs_python[0].location == "Ho Chi Minh City"
    assert "python" in jobs_python[0].tags

    # Without query, both jobs should be returned
    jobs_all = get_scraper("vietnamworks").search("", limit=5)
    assert len(jobs_all) == 2
    assert all(j.source == "vietnamworks" for j in jobs_all)
    assert jobs_all[1].title == "DevOps Engineer"
    assert jobs_all[1].company == "Cloud Inc Vietnam"
    assert "aws" in jobs_all[1].tags
