import pytest
from nerajob.scrapers.usajobs import USAJobsScraper
from nerajob.models import JobPosting
from unittest.mock import patch, MagicMock
import os
import json

@pytest.fixture
def mock_usajobs_response():
    return {
        "SearchResult": {
            "SearchResultItems": [
                {
                    "MatchedObjectDescriptor": {
                        "PositionID": "12345",
                        "PositionTitle": "Software Engineer",
                        "OrganizationName": "Department of Energy",
                        "PositionLocation": [{"LocationName": "Washington, DC"}],
                        "PositionURI": "https://www.usajobs.gov/job/12345"
                    }
                }
            ]
        }
    }

def test_usajobs_scraper_empty_without_key():
    scraper = USAJobsScraper()
    scraper.auth_key = None
    jobs = scraper.search("python")
    assert len(jobs) == 0

@patch("urllib.request.urlopen")
def test_usajobs_scraper_with_key(mock_urlopen, mock_usajobs_response):
    scraper = USAJobsScraper()
    scraper.auth_key = "test-key"
    
    mock_response = MagicMock()
    mock_response.status = 200
    mock_response.read.return_value = json.dumps(mock_usajobs_response).encode("utf-8")
    
    # Needs __enter__ and __exit__ to support 'with' statement
    mock_context_manager = MagicMock()
    mock_context_manager.__enter__.return_value = mock_response
    mock_urlopen.return_value = mock_context_manager
    
    jobs = scraper.search("python")
    
    assert len(jobs) == 1
    assert jobs[0].title == "Software Engineer"
    assert jobs[0].company == "Department of Energy"
    assert jobs[0].location == "Washington, DC"
    assert jobs[0].url == "https://www.usajobs.gov/job/12345"
    assert jobs[0].source == "usajobs"
