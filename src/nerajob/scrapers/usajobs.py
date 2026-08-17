import os
import urllib.parse
import urllib.request
import json
from typing import List, Dict, Any

from nerajob.models import JobPosting
from nerajob.scrapers.base import BaseScraper

class USAJobsScraper(BaseScraper):
    """Scraper for USAJOBS API."""
    
    name: str = "usajobs"
    
    def __init__(self):
        self.api_url = "https://data.usajobs.gov/api/search"
        self.auth_key = os.environ.get("USAJOBS_API_KEY")
        self.user_agent = os.environ.get("USAJOBS_USER_AGENT", "nerajob-cli")

    def search(self, query: str, location: str = "", limit: int = 20) -> List[JobPosting]:
        if not self.auth_key:
            return []
            
        params = {}
        if query:
            params["Keyword"] = query
        if location:
            params["LocationName"] = location
        params["ResultsPerPage"] = limit
            
        url = f"{self.api_url}?{urllib.parse.urlencode(params)}"
        req = urllib.request.Request(url, headers={
            "Authorization-Key": self.auth_key,
            "User-Agent": self.user_agent,
            "Host": "data.usajobs.gov",
        })
        
        try:
            with urllib.request.urlopen(req, timeout=10) as response:
                if response.status != 200:
                    return []
                data = json.loads(response.read())
        except Exception:
            return []
            
        jobs = []
        search_results = data.get("SearchResult", {}).get("SearchResultItems", [])
        for item in search_results:
            job_data = item.get("MatchedObjectDescriptor", {})
            
            # Map location
            locations = job_data.get("PositionLocation", [])
            loc_str = locations[0].get("LocationName", "") if locations else ""
            
            jobs.append(JobPosting(
                id=job_data.get("PositionID", ""),
                title=job_data.get("PositionTitle", ""),
                company=job_data.get("OrganizationName", ""),
                location=loc_str,
                url=job_data.get("PositionURI", ""),
                source=self.name
            ))
            
        return jobs
