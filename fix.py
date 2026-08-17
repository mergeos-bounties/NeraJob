import requests
import time
from typing import List, Dict, Any, Optional

class BaseScraper:
    def __init__(self, source: str, limit: int = 10):
        self.source = source
        self.limit = limit
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (MergeOS/1.0)"
        })
        self._request_count = 0

    def _get_response(self, url: str, **kwargs) -> requests.Response:
        self._request_count += 1
        sleep_time = 0.4 if self._request_count > 3 else 0.1
        time.sleep(sleep_time)
        response = self.session.get(url, **kwargs)
        response.raise_for_status()
        return response

    def search(self, query: str, location: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        if limit is not None:
            self.limit = limit
        params = {}
        if query:
            params["q"] = query
        if location:
            params["city"] = location

        url = f"https://vietnamworks.vn/jobs"
        response = self._get_response(url, params=params)

        if response.status_code == 200:
            jobs = self._parse_jobs(response.text)
            return jobs[:self.limit]
        return []

    def _parse_jobs(self, html: str) -> List[Dict[str, Any]]:
        jobs: List[Dict[str, Any]] = []
        try:
            card_container = html.find("div", class_="job-list")
            if card_container:
                cards = card_container.find_all("div", class_="job-card")
                if cards:
                    for card in cards:
                        title = card.find("h2", class_="job-title")
                        link = card.find("a", class_="job-link")
                        if title and link:
                            company_div = card.find("div", class_="company-name")
                            company = company_div.get_text(strip=True) if company_div else ""
                            link_href = link.get("href", "")
                            if link_href.startswith("http"):
                                full_link = link_href
                            else:
                                full_link = f"https://vietnamworks.vn{link_href}"
                            
                            jobs.append({
                                "title": title.get_text(strip=True),
                                "company": company,
                                "link": full_link,
                                "source": self.source
                            })
        except AttributeError:
            pass
        return jobs

class VietnamWorksScraper(BaseScraper):
    def __init__(self, limit: int = 10):
        super().__init__(source="vietnamworks", limit=limit)

    def __str__(self):
        return f"VietnamWorksScraper({self.source})"