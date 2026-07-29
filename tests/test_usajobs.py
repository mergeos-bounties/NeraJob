"""
Tests for USAJOBS API client & scraper.
"""

import os
import unittest
from unittest.mock import MagicMock, patch

from usajobs import (
    USAJOBSClient,
    USAJOBSConfig,
    JobListing,
    MissingCredentialsError,
    USAJOBSHTTPError,
    USAJOBSParsingError,
    sanitize_string,
)


class TestUSAJOBSSanitizer(unittest.TestCase):
    def test_sanitize_string(self):
        self.assertIsNone(sanitize_string(None))
        self.assertIsNone(sanitize_string("   "))
        self.assertEqual(sanitize_string("  Software Engineer  "), "Software Engineer")
        self.assertEqual(sanitize_string("Clean\x00Control\x1fChar"), "CleanControlChar")
        self.assertEqual(sanitize_string("A" * 300, max_len=10), "AAAAAAAAAA")


class TestUSAJOBSConfig(unittest.TestCase):
    @patch.dict(os.environ, {}, clear=True)
    def test_missing_credentials_raises_error(self):
        with self.assertRaises(MissingCredentialsError):
            USAJOBSConfig.from_env()

    @patch.dict(
        os.environ,
        {"USAJOBS_API_KEY": "test-key-123", "USAJOBS_USER_AGENT": "test@example.com"},
        clear=True,
    )
    def test_valid_env_config(self):
        config = USAJOBSConfig.from_env()
        self.assertEqual(config.api_key, "test-key-123")
        self.assertEqual(config.user_agent, "test@example.com")


class TestUSAJOBSClient(unittest.TestCase):
    def setUp(self):
        self.config = USAJOBSConfig(
            api_key="mock-key",
            user_agent="mock-user@example.com",
        )
        self.mock_session = MagicMock()
        self.client = USAJOBSClient(config=self.config, session=self.mock_session)

    def test_successful_search_parsing(self):
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.json.return_value = {
            "SearchResult": {
                "SearchResultCount": 1,
                "SearchResultItems": [
                    {
                        "MatchedObjectDescriptor": {
                            "PositionTitle": "IT Specialist (INFOSEC)",
                            "OrganizationName": "Department of Homeland Security",
                            "PositionURI": "https://www.usajobs.gov/GetJob/ViewDetails/123456",
                            "PositionLocation": [
                                {"LocationName": "Washington, District of Columbia"},
                                {"LocationName": "Arlington, Virginia"},
                            ],
                        }
                    }
                ],
            }
        }
        self.mock_session.get.return_value = mock_response

        listings = self.client.search(keyword="Cybersecurity", page=1, results_per_page=10)

        self.assertEqual(len(listings), 1)
        job = listings[0]
        self.assertEqual(job.title, "IT Specialist (INFOSEC)")
        self.assertEqual(job.organization, "Department of Homeland Security")
        self.assertEqual(job.locations, ["Washington, District of Columbia", "Arlington, Virginia"])
        self.assertEqual(job.url, "https://www.usajobs.gov/GetJob/ViewDetails/123456")

        # Verify search headers and parameters sent
        self.mock_session.get.assert_called_once()
        _, kwargs = self.mock_session.get.call_args
        self.assertEqual(kwargs["headers"]["Authorization-Key"], "mock-key")
        self.assertEqual(kwargs["headers"]["User-Agent"], "mock-user@example.com")
        self.assertEqual(kwargs["params"]["Keyword"], "Cybersecurity")

    def test_http_error_handling(self):
        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 401
        mock_response.reason = "Unauthorized"
        mock_response.text = "Invalid API Key"
        self.mock_session.get.return_value = mock_response

        with self.assertRaises(USAJOBSHTTPError) as ctx:
            self.client.search(keyword="Software")

        self.assertEqual(ctx.exception.status_code, 401)
        self.assertIn("Unauthorized", str(ctx.exception))

    def test_invalid_parameters_raise_value_error(self):
        with self.assertRaises(ValueError):
            self.client.search(page=0)

        with self.assertRaises(ValueError):
            self.client.search(results_per_page=600)


if __name__ == "__main__":
    unittest.main()
