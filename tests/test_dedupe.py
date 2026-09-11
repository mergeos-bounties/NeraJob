"""Tests for job-posting deduplication."""

from __future__ import annotations

from nerajob.dedupe import dedupe_jobs
from nerajob.models import JobPosting


def test_dedupe_jobs_no_duplicates() -> None:
    """Jobs with distinct URLs should remain unchanged."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/1",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="Backend Developer",
            company="TechCo",
            url="https://example.com/jobs/2",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1", "2"]
    assert result is not jobs


def test_dedupe_jobs_same_url_keeps_first() -> None:
    """URL is the preferred key and the first occurrence is preserved."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/123",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="Different Title",
            company="Different Company",
            url="https://example.com/jobs/123",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1"]


def test_dedupe_jobs_normalizes_url_case_and_whitespace() -> None:
    """URL comparison should ignore case and surrounding whitespace."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/123",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="Another Title",
            company="Another Company",
            url="  HTTPS://EXAMPLE.COM/JOBS/123  ",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1"]


def test_dedupe_jobs_different_urls_remain_distinct() -> None:
    """Different URLs remain distinct even for matching title and company."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/1",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/2",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1", "2"]


def test_dedupe_jobs_falls_back_to_title_company_without_url() -> None:
    """Jobs without URLs should use normalized title+company fallback."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="  python   engineer ",
            company=" ACME ",
            url="",
        ),
        JobPosting(
            id="3",
            source="lever",
            title="Backend Developer",
            company="TechCo",
            url="",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1", "3"]


def test_dedupe_jobs_preserves_first_occurrence_order() -> None:
    """Deduplication should preserve stable first-occurrence ordering."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/1",
        ),
        JobPosting(
            id="2",
            source="remoteok",
            title="Java Developer",
            company="TechCo",
            url="https://example.com/jobs/2",
        ),
        JobPosting(
            id="3",
            source="lever",
            title="Duplicate",
            company="Another",
            url="https://example.com/jobs/1",
        ),
        JobPosting(
            id="4",
            source="ashby",
            title="Go Engineer",
            company="GoCo",
            url="https://example.com/jobs/4",
        ),
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1", "2", "4"]


def test_dedupe_jobs_empty() -> None:
    """Empty input should produce an empty list."""
    assert dedupe_jobs([]) == []


def test_dedupe_jobs_single() -> None:
    """A single job should be returned unchanged."""
    jobs = [
        JobPosting(
            id="1",
            source="sample",
            title="Python Engineer",
            company="Acme",
            url="https://example.com/jobs/1",
        )
    ]

    result = dedupe_jobs(jobs)

    assert [job.id for job in result] == ["1"]
