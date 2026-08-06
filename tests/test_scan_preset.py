"""Tests for scan preset profile."""

from pathlib import Path

from typer.testing import CliRunner

from nerajob.cli import app
from nerajob.models import ScanPreset
from nerajob.storage import load_scan_preset, load_scan_presets, save_scan_preset


runner = CliRunner()


def test_scan_preset_defaults():
    preset = ScanPreset()
    assert preset.name == "default"
    assert preset.remote_only is False
    assert preset.skill_filters == []
    assert preset.min_score == 0.0
    assert preset.min_salary == 0
    assert preset.max_results == 20


def test_scan_perset_roundtrip(tmp_path: Path) -> None:
    import nerajob.storage as store

    original_single = store.SCAN_PRESET_PATH
    original_many = store.SCAN_PRESETS_PATH
    try:
        store.SCAN_PRESET_PATH = tmp_path / "scan-preset.json"
        store.SCAN_PRESETS_PATH = tmp_path / "scan-presets.json"
        preset = ScanPreset(name="remote-python", remote_only=True, skill_filters=["python"], min_score=30.0)
        save_scan_preset(preset)
        loaded = load_scan_preset("remote-python")
        assert loaded.name == "remote-python"
        assert loaded.remote_only is True
        assert loaded.skill_filters == ["python"]
        assert loaded.min_score == 30.0
        assert "remote-python" in load_scan_presets()
    finally:
        store.SCAN_PRESET_PATH = original_single
        store.SCAN_PRESETS_PATH = original_many


def test_named_scan_preset_filters_sample_feed(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("NERAJOB_DATA_DIR", str(tmp_path))
    import nerajob.storage as store

    original_single = store.SCAN_PRESET_PATH
    original_many = store.SCAN_PRESETS_PATH
    original_jobs = store.JOBS_PATH
    try:
        store.SCAN_PRESET_PATH = tmp_path / "scan-preset.json"
        store.SCAN_PRESETS_PATH = tmp_path / "scan-presets.json"
        store.JOBS_PATH = tmp_path / "jobs.json"

        result = runner.invoke(
            app,
            [
                "profile",
                "preset",
                "--name",
                "remote-python",
                "--remote-only",
                "--skills",
                "python",
                "--max-results",
                "10",
            ],
        )
        assert result.exit_code == 0, result.output

        scan = runner.invoke(app, ["scan", "--source", "sample", "--profile", "remote-python"])
        assert scan.exit_code == 0, scan.output

        from nerajob.storage import load_jobs

        jobs = load_jobs()
        assert jobs
        assert all(job.remote or "remote" in job.location.lower() for job in jobs)
        assert all(
            "python" in f"{job.title} {job.description} {' '.join(job.tags)}".lower()
            for job in jobs
        )
    finally:
        store.SCAN_PRESET_PATH = original_single
        store.SCAN_PRESETS_PATH = original_many
        store.JOBS_PATH = original_jobs
