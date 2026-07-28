from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

from nerajob.config import (
    APPLICATIONS_DIR,
    JOBS_PATH,
    PROFILE_PATH,
    SCAN_PRESET_PATH,
    SCAN_PRESETS_PATH,
)
from nerajob.models import ApplicationPackage, Education, Experience, JobPosting, Profile, ScanPreset, utc_now_iso


def _read_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def _write_json(path: Path, payload) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def load_profile() -> Profile | None:
    if not PROFILE_PATH.exists():
        return None
    return Profile.model_validate(_read_json(PROFILE_PATH, {}))


def save_profile(profile: Profile) -> Path:
    _write_json(PROFILE_PATH, profile.model_dump())
    return PROFILE_PATH


def default_profile() -> Profile:
    return Profile(
        experience=[
            Experience(
                title="Software Engineer",
                company="Example Co",
                start="2022",
                end="Present",
                highlights=[
                    "Built APIs and automation used by product teams",
                    "Improved reliability and delivery speed",
                ],
            )
        ],
        education=[
            Education(
                school="University",
                degree="B.S. Computer Science",
                year="2021",
            )
        ],
        links=["https://github.com/your-handle", "https://linkedin.com/in/your-handle"],
    )


def load_jobs() -> list[JobPosting]:
    raw = _read_json(JOBS_PATH, [])
    return [JobPosting.model_validate(item) for item in raw]


def save_jobs(jobs: Iterable[JobPosting]) -> Path:
    payload = [job.model_dump() for job in jobs]
    _write_json(JOBS_PATH, payload)
    return JOBS_PATH


def upsert_jobs(new_jobs: Iterable[JobPosting]) -> list[JobPosting]:
    by_id = {job.id: job for job in load_jobs()}
    for job in new_jobs:
        by_id[job.id] = job
    merged = sorted(by_id.values(), key=lambda j: j.scraped_at, reverse=True)
    save_jobs(merged)
    return merged


def get_job(job_id: str) -> JobPosting | None:
    for job in load_jobs():
        if job.id == job_id:
            return job
    return None


def load_scan_presets() -> dict[str, ScanPreset]:
    raw = _read_json(SCAN_PRESETS_PATH, {})
    if not raw and SCAN_PRESET_PATH.exists():
        legacy = ScanPreset.model_validate(_read_json(SCAN_PRESET_PATH, {}))
        raw = {legacy.name: legacy.model_dump()}
    return {name: ScanPreset.model_validate({**data, "name": name}) for name, data in raw.items()}


def save_scan_presets(presets: dict[str, ScanPreset]) -> Path:
    payload = {name: preset.model_dump() for name, preset in sorted(presets.items())}
    _write_json(SCAN_PRESETS_PATH, payload)
    return SCAN_PRESETS_PATH


def load_scan_preset(name: str = "default") -> ScanPreset:
    presets = load_scan_presets()
    return presets.get(name, ScanPreset(name=name))


def save_scan_preset(preset: ScanPreset, name: str | None = None) -> Path:
    preset_name = name or preset.name or "default"
    presets = load_scan_presets()
    presets[preset_name] = preset.model_copy(update={"name": preset_name})
    return save_scan_presets(presets)


def save_application(package: ApplicationPackage) -> Path:
    APPLICATIONS_DIR.mkdir(parents=True, exist_ok=True)
    package.updated_at = utc_now_iso()
    path = APPLICATIONS_DIR / f"{package.job_id}.json"
    _write_json(path, package.model_dump())
    return path


def load_application(job_id: str) -> ApplicationPackage | None:
    path = APPLICATIONS_DIR / f"{job_id}.json"
    if not path.exists():
        return None
    return ApplicationPackage.model_validate(_read_json(path, {}))


def load_applications() -> list[ApplicationPackage]:
    if not APPLICATIONS_DIR.exists():
        return []
    packages = []
    for child in sorted(APPLICATIONS_DIR.iterdir()):
        if child.suffix == ".json":
            data = _read_json(child, {})
            if data:
                packages.append(ApplicationPackage.model_validate(data))
    return packages


def update_application_status(job_id: str, new_status: str) -> ApplicationPackage | None:
    package = load_application(job_id)
    if not package:
        return None
    package.set_status(new_status)
    save_application(package)
    return package
