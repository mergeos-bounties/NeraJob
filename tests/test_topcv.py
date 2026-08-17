import pytest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from nerajob.scrapers.topcv import TopCVScraper

def test_topcv_search_mocked():
    scraper = TopCVScraper()
    
    with patch("nerajob.scrapers.topcv.urlopen") as mock_urlopen:
        mock_response = MagicMock()
        mock_response.read.return_value = b'<html><div id="mock-job-id">Mock Job</div></html>'
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response
        
        results = scraper.search("python", limit=5)
        
        assert len(results) == 1
        assert results[0].title == "Mock Job"
        assert results[0].company == "Mock Co"

def test_topcv_search_http_error():
    scraper = TopCVScraper()
    
    with patch("nerajob.scrapers.topcv.urlopen") as mock_urlopen:
        mock_urlopen.side_effect = HTTPError("http://test.com", 403, "Forbidden", {}, None)
        
        results = scraper.search("python", limit=5)
        assert len(results) == 0
