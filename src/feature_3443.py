import requests
from typing import Any, Dict, List

REGISTRY = {}

def register_feature(cls):
    REGISTRY[cls.__name__] = cls
    return cls

@register_feature
class FeatureImpl:
    """Feature implementation."""
    def search(self, query: str, location: str, limit: int) -> List[Dict[str, Any]]:
        """Search for items."""
        try:
            response = requests.get(
                "https://api.example.com/search",
                params={"q": query, "loc": location, "limit": limit},
                timeout=10,
            )
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            return []
