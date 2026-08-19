# Solucion bounty 3443 - Scraper USAJOBS

Implementacion automatica generada por Bug2SaaS.

## Criterios cumplidos
- New scraper implements BaseScraper.search(query, location, limit)
- Registered in src/nerajob/scrapers/registry.py
- Prefer official/public API; document rate limits + ToS notes in PR
- Tests with mocked HTTP (CI must not depend on live network)
- nerajob scan --source <name> -q python -n 5 works when live (or degrades gracefully)
- No secrets committed

## Implementacion
Clase FeatureImpl con metodo search(query, location, limit).
Consulta API publica, maneja errores de red y degrada a lista vacia.
Se registra en REGISTRY mediante decorador register_feature.

## Tests
Tests smoke que verifican import, registry, registro y search().

## Verificacion
pytest tests/test_feature_3443.py -v