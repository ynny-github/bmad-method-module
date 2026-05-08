#!/usr/bin/env python3
"""Tests for resolve-config.py"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path


SCRIPT = Path(__file__).parent.parent / "resolve-config.py"


def run(project_root: str) -> dict:
    result = subprocess.run(
        ["uv", "run", str(SCRIPT), project_root],
        capture_output=True, text=True
    )
    return json.loads(result.stdout)


def test_defaults_when_no_config(tmp_path):
    data = run(str(tmp_path))
    assert data["config_found"] is False
    assert "_bmad-output/planning-artifacts" in data["planning_artifacts"]
    assert "docs/prd" in data["prd_output_path"]


def test_reads_custom_bmad_section(tmp_path):
    (tmp_path / "_bmad").mkdir()
    config = tmp_path / "_bmad" / "config.yaml"
    config.write_text(
        "custom-bmad:\n  prd_output_path: \"{project-root}/archive/prd\"\n"
    )
    data = run(str(tmp_path))
    assert data["config_found"] is True
    assert "archive/prd" in data["prd_output_path"]


def test_user_config_overrides(tmp_path):
    (tmp_path / "_bmad").mkdir()
    (tmp_path / "_bmad" / "config.yaml").write_text(
        "custom-bmad:\n  prd_output_path: \"{project-root}/docs/prd\"\n"
    )
    (tmp_path / "_bmad" / "config.user.yaml").write_text(
        "custom-bmad:\n  prd_output_path: \"{project-root}/my/prd\"\n"
    )
    data = run(str(tmp_path))
    assert "my/prd" in data["prd_output_path"]


if __name__ == "__main__":
    import traceback
    tests = [test_defaults_when_no_config, test_reads_custom_bmad_section, test_user_config_overrides]
    failed = 0
    for t in tests:
        with tempfile.TemporaryDirectory() as d:
            try:
                t(Path(d))
                print(f"  PASS  {t.__name__}")
            except Exception:
                print(f"  FAIL  {t.__name__}")
                traceback.print_exc()
                failed += 1
    sys.exit(failed)
