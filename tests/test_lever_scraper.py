"""
Unit tests for Lever public postings API scraper adapter with mocked HTTP calls.
"""

import json
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

from nerajob.scrapers.lever import LeverScraper
from nerajob.models import JobPosting


SAMPLE_LEVER_RESPONSE = [
    {
        "id": "12345-abc-6789",
        "text": "Senior Backend Engineer - Python",
        "hostedUrl": "https://jobs.lever.co/netflix/12345-abc-6789",
        "applyUrl": "https://jobs.lever.co/netflix/12345-abc-6789/apply",
        "descriptionPlain": "Building high-performance scalable systems in Python.",
        "categories": {
            "commitment": "Full-time",
            "department": "Engineering",
            "location": "Remote - US",
            "team": "Core Platform",
            "workplaceType": "Remote",
        },
    },
    {
        "id": "98765-xyz-4321",
        "text": "Product Designer",
        "hostedUrl": "https://jobs.lever.co/netflix/98765-xyz-4321",
        "descriptionPlain": "Designing intuitive user interfaces.",
        "categories": {
            "commitment": "Full-time",
            "department": "Design",
            "location": "Los Angeles, CA",
            "team": "UX",
            "workplaceType": "On-site",
        },
    },
]


class TestLeverScraper(unittest.TestCase):

    def test_company_slug_sanitization(self):
        """Tests that invalid inputs and comma-separated company strings are properly sanitized."""
        scraper = LeverScraper(companies="netflix, spotify, invalid@slug! , palantir")
        self.assertEqual(scraper.companies, ["netflix", "spotify", "palantir"])

    @patch("urllib.request.urlopen")
    def test_search_successful_fetch_and_mapping(self, mock_urlopen):
        """Tests fetching and mapping jobs from Lever API using mocked HTTP response."""
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.read.return_value = json.dumps(SAMPLE_LEVER_RESPONSE).encode("utf-8")
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        scraper = LeverScraper(companies=["netflix"])
        results = scraper.search()

        self.assertEqual(len(results), 2)
        
        job1 = results[0]
        self.assertIsInstance(job1, JobPosting)
        self.assertEqual(job1.id, "lever-netflix-12345-abc-6789")
        self.assertEqual(job1.title, "Senior Backend Engineer - Python")
        self.assertEqual(job1.company, "Netflix")
        self.assertEqual(job1.location, "Remote - US")
        self.assertTrue(job1.is_remote)
        self.assertIn("Core Platform", job1.tags)
        self.assertEqual(job1.source, "lever")

    @patch("urllib.request.urlopen")
    def test_search_query_filtering(self, mock_urlopen):
        """Tests filtering by search query."""
        mock_response = MagicMock()
        mock_response.status = 200
        mock_response.read.return_value = json.dumps(SAMPLE_LEVER_RESPONSE).encode("utf-8")
        mock_response.__enter__.return_value = mock_response
        mock_urlopen.return_value = mock_response

        scraper = LeverScraper(companies=["netflix"])
        results = scraper.search(query="python")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].title, "Senior Backend Engineer - Python")

    @patch("urllib.request.urlopen")
    def test_http_error_graceful_handling(self, mock_urlopen):
        """Tests graceful degradation when Lever API returns HTTP error."""
        mock_urlopen.side_effect = urllib.error.HTTPError(
            url="https://api.lever.co/v0/postings/nonexistent",
            code=404,
            msg="Not Found",
            hdrs={},
            fp=None,
        )

        scraper = LeverScraper(companies=["nonexistent"])
        results = scraper.search()

        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
