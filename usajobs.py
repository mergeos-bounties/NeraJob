"""
USAJOBS Official API Integration & Scraper CLI

Provides strongly-typed parameters, input sanitization, graceful error handling,
and custom exceptions for interacting with the USAJOBS Search API.
"""

from __future__ import annotations

import argparse
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
import requests


# Set up module logger
logger = logging.getLogger(__name__)


# Custom Exceptions
class USAJOBSError(Exception):
    """Base exception class for USAJOBS API errors."""
    pass


class MissingCredentialsError(USAJOBSError):
    """Raised when required API credentials (API key or User-Agent) are missing."""
    pass


class USAJOBSHTTPError(USAJOBSError):
    """Raised when the USAJOBS API returns an HTTP error status code."""
    def __init__(self, status_code: int, message: str, response_body: str = ""):
        super().__init__(f"USAJOBS API HTTP {status_code}: {message}")
        self.status_code = status_code
        self.response_body = response_body


class USAJOBSParsingError(USAJOBSError):
    """Raised when failing to parse the API response."""
    pass


@dataclass(frozen=True)
class USAJOBSConfig:
    """Strongly-typed configuration for USAJOBS API client."""

    api_key: str
    user_agent: str
    host: str = "data.usajobs.gov"
    base_url: str = "https://data.usajobs.gov/api/search"
    timeout: float = 10.0

    @classmethod
    def from_env(cls, timeout: float = 10.0) -> USAJOBSConfig:
        """
        Loads configuration from environment variables:
        - USAJOBS_API_KEY (or USAJOBS_AUTH_KEY)
        - USAJOBS_USER_AGENT
        """
        api_key = os.getenv("USAJOBS_API_KEY") or os.getenv("USAJOBS_AUTH_KEY") or ""
        user_agent = os.getenv("USAJOBS_USER_AGENT") or ""

        if not api_key.strip():
            raise MissingCredentialsError(
                "USAJOBS API key is missing. Please set the USAJOBS_API_KEY environment variable."
            )
        if not user_agent.strip():
            raise MissingCredentialsError(
                "USAJOBS User-Agent (contact email) is missing. Please set the USAJOBS_USER_AGENT environment variable."
            )

        return cls(
            api_key=api_key.strip(),
            user_agent=user_agent.strip(),
            timeout=timeout,
        )


@dataclass
class JobListing:
    """Dataclass representing a normalized USAJOBS job listing."""

    title: str
    organization: str
    locations: List[str] = field(default_factory=list)
    url: str = ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert listing to dictionary representation."""
        return {
            "title": self.title,
            "organization": self.organization,
            "locations": self.locations,
            "url": self.url,
        }


def sanitize_string(val: Optional[str], max_len: int = 250) -> Optional[str]:
    """
    Sanitizes string inputs by stripping whitespace, stripping control characters,
    and enforcing a maximum length constraint.
    """
    if val is None:
        return None
    # Strip control characters except basic space
    cleaned = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", str(val)).strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


class USAJOBSClient:
    """Client for querying the USAJOBS Search API."""

    def __init__(self, config: Optional[USAJOBSConfig] = None, session: Optional[requests.Session] = None):
        if config is None:
            config = USAJOBSConfig.from_env()
        self.config = config
        self.session = session or requests.Session()

    def _get_headers(self) -> Dict[str, str]:
        """Constructs required headers per USAJOBS API documentation."""
        return {
            "Host": self.config.host,
            "User-Agent": self.config.user_agent,
            "Authorization-Key": self.config.api_key,
            "Accept": "application/json",
        }

    def search(
        self,
        keyword: Optional[str] = None,
        position_title: Optional[str] = None,
        location_name: Optional[str] = None,
        page: int = 1,
        results_per_page: int = 25,
    ) -> List[JobListing]:
        """
        Executes a search query against USAJOBS.

        :param keyword: General search keyword
        :param position_title: Filters by specific title substring
        :param location_name: Location filter (e.g. "Washington, DC")
        :param page: Page number (1-indexed, positive integer)
        :param results_per_page: Number of items per page (1 to 500)
        :return: List of parsed JobListing objects
        """
        # Validate parameters
        if not isinstance(page, int) or page < 1:
            raise ValueError("Page must be a positive integer greater than or equal to 1.")
        
        if not isinstance(results_per_page, int) or not (1 <= results_per_page <= 500):
            raise ValueError("Results per page must be an integer between 1 and 500.")

        params: Dict[str, Any] = {
            "Page": page,
            "ResultsPerPage": results_per_page,
        }

        clean_keyword = sanitize_string(keyword)
        if clean_keyword:
            params["Keyword"] = clean_keyword

        clean_title = sanitize_string(position_title)
        if clean_title:
            params["PositionTitle"] = clean_title

        clean_location = sanitize_string(location_name)
        if clean_location:
            params["LocationName"] = clean_location

        try:
            response = self.session.get(
                self.config.base_url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            )
        except requests.RequestException as req_err:
            raise USAJOBSError(f"Network error while connecting to USAJOBS API: {req_err}") from req_err

        if not response.ok:
            raise USAJOBSHTTPError(
                status_code=response.status_code,
                message=response.reason or "HTTP Error",
                response_body=response.text[:500],
            )

        try:
            data = response.json()
        except ValueError as json_err:
            raise USAJOBSParsingError("Failed to parse JSON response from USAJOBS API.") from json_err

        return self._parse_search_results(data)

    def _parse_search_results(self, data: Dict[str, Any]) -> List[JobListing]:
        """Parses raw USAJOBS JSON structure into clean JobListing dataclasses."""
        search_result = data.get("SearchResult", {})
        items = search_result.get("SearchResultItems", [])

        if not isinstance(items, list):
            raise USAJOBSParsingError("Unexpected format: 'SearchResultItems' is not a list.")

        listings: List[JobListing] = []
        for item in items:
            descriptor = item.get("MatchedObjectDescriptor", {})
            if not isinstance(descriptor, dict):
                continue

            title = sanitize_string(descriptor.get("PositionTitle")) or "N/A"
            organization = sanitize_string(descriptor.get("OrganizationName")) or "N/A"
            url = descriptor.get("PositionURI", "").strip()

            # Parse locations list
            raw_locations = descriptor.get("PositionLocation", [])
            locations: List[str] = []
            if isinstance(raw_locations, list):
                for loc in raw_locations:
                    if isinstance(loc, dict) and "LocationName" in loc:
                        loc_name = sanitize_string(loc["LocationName"])
                        if loc_name:
                            locations.append(loc_name)

            listings.append(
                JobListing(
                    title=title,
                    organization=organization,
                    locations=locations,
                    url=url,
                )
            )

        return listings


def main() -> None:
    """CLI Entrypoint for USAJOBS API Scraper."""
    parser = argparse.ArgumentParser(description="USAJOBS Official API CLI Tool")
    parser.add_argument("-k", "--keyword", type=str, help="Search keyword")
    parser.add_argument("-t", "--title", type=str, help="Position title filter")
    parser.add_argument("-l", "--location", type=str, help="Location name filter")
    parser.add_argument("-p", "--page", type=int, default=1, help="Page number (default: 1)")
    parser.add_argument(
        "-n", "--results-per-page", type=int, default=10, help="Results per page (1-500, default: 10)"
    )

    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")

    try:
        config = USAJOBSConfig.from_env()
        client = USAJOBSClient(config=config)
        results = client.search(
            keyword=args.keyword,
            position_title=args.title,
            location_name=args.location,
            page=args.page,
            results_per_page=args.results_per_page,
        )

        print(f"Found {len(results)} job(s):\n")
        for i, job in enumerate(results, start=1):
            loc_str = ", ".join(job.locations) if job.locations else "N/A"
            print(f"{i}. {job.title}")
            print(f"   Organization: {job.organization}")
            print(f"   Locations   : {loc_str}")
            print(f"   URL         : {job.url}\n")

    except MissingCredentialsError as cred_err:
        logger.error("Authentication Error: %s", cred_err)
        sys.exit(1)
    except USAJOBSError as api_err:
        logger.error("USAJOBS API Error: %s", api_err)
        sys.exit(1)
    except Exception as err:
        logger.error("Unexpected error: %s", err)
        sys.exit(1)


if __name__ == "__main__":
    main()
