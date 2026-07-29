"""
Scraper registry module for NeraJob.
"""

from typing import Dict, Type
from nerajob.scrapers.base import BaseScraper
from nerajob.scrapers.lever import LeverScraper

SCRAPERS: Dict[str, Type[BaseScraper]] = {
    LeverScraper.name: LeverScraper,
}


def get_scraper(name: str, **kwargs) -> BaseScraper:
    """Instantiates registered scraper by name."""
    if name not in SCRAPERS:
        raise ValueError(
            f"Unknown scraper source: '{name}'. Available sources: {list(SCRAPERS.keys())}"
        )
    return SCRAPERS[name](**kwargs)
