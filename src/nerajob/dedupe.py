"""Deduplication helpers for job postings."""

from __future__ import annotations

from nerajob.models import JobPosting


def _normalize_text(value: str) -> str:
    """Normalize text used for fallback deduplication keys."""
    return " ".join(value.split()).casefold()


def dedupe_jobs(jobs: list[JobPosting]) -> list[JobPosting]:
    """Remove duplicate job postings using URL or title+company fallback.

    URL is the preferred deduplication key when present. Jobs without a URL
    fall back to a normalized title+company key. The first occurrence is kept
    and input order is preserved.
    """
    seen: set[tuple[str, ...]] = set()
    deduped: list[JobPosting] = []

    for job in jobs:
        url = job.url.strip()

        if url:
            key = ("url", url.casefold())
        else:
            key = (
                "title_company",
                _normalize_text(job.title),
                _normalize_text(job.company),
            )

        if key in seen:
            continue

        seen.add(key)
        deduped.append(job)

    return deduped
