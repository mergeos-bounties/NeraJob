import pytest
from nerajob.scrapers.himalayas import HimalayasScraper
from nerajob.models import JobPosting
from unittest.mock import patch, MagicMock
import json

@pytest.fixture
def mock_himalayas_response():
    return {
        "jobs": [
            {
                "title": "Software Engineer",
                "companyName": "Acme Corp",
                "location": "Remote",
                "categories": ["Engineering"],
                "applicationLink": "https://himalayas.app/jobs/123",
                "guid": "123",
                "description": "<p>We are looking for a Software Engineer</p>"
            }
        ]
    }

@patch("nerajob.scrapers.himalayas.urlopen")
def test_himalayas_scraper_search(mock_urlopen, mock_himalayas_response):
    scraper = HimalayasScraper()
    
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.read.return_value = json.dumps(mock_himalayas_response).encode("utf-8")
    
    mock_context_manager = MagicMock()
    mock_context_manager.__enter__.return_value = mock_response
    mock_urlopen.return_value = mock_context_manager
    
    jobs = scraper.search("Software Engineer")
    
    assert len(jobs) == 1
    assert jobs[0].title == "Software Engineer"
    assert jobs[0].company == "Acme Corp"
    assert jobs[0].location == "Remote"
    assert jobs[0].url == "https://himalayas.app/jobs/123"
    assert jobs[0].source == "himalayas"
    assert "Software Engineer" in jobs[0].description
    assert jobs[0].tags == ["Engineering"]
    assert jobs[0].remote == True
