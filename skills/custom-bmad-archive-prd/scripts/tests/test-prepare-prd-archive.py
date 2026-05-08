#!/usr/bin/env python3
"""Tests for prepare-prd-archive.py"""
import json
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "prepare-prd-archive.py"

PRD_WITH_FRONTMATTER = """\
---
stepsCompleted: [step-01, step-12-complete]
inputDocuments: []
workflowType: 'prd'
---

# Online Shop

## Executive Summary

This PRD defines requirements for an online shop.
"""

PRD_WITH_MARKERS = """\
---
workflowType: 'prd'
---

# Task Manager App

[DRAFT] Early version.
TODO: add {{feature_name}} section.
"""


def run_script(*args) -> tuple[dict, int]:
    result = subprocess.run(
        ["uv", "run", str(SCRIPT), *args],
        capture_output=True, text=True
    )
    try:
        return json.loads(result.stdout), result.returncode
    except json.JSONDecodeError:
        return {"error": result.stderr}, result.returncode


def test_no_prd_found(tmp_path):
    data, code = run_script(str(tmp_path))
    assert data["no_prd_found"] is True
    assert code == 0


def test_discovers_prd(tmp_path):
    prd = tmp_path / "prd.md"
    prd.write_text(PRD_WITH_FRONTMATTER)
    data, code = run_script(str(tmp_path))
    assert data["no_prd_found"] is False
    assert data["selected"]["proposed_filename"] == "online-shop"
    assert "stepsCompleted" in data["selected"]["frontmatter_fields_to_remove"]
    assert code == 0


def test_detects_markers(tmp_path):
    prd = tmp_path / "prd2.md"
    prd.write_text(PRD_WITH_MARKERS)
    data, code = run_script(str(tmp_path))
    sel = data["selected"]
    assert any("DRAFT" in m.upper() for m in sel["wip_markers"])
    assert any("feature_name" in v for v in sel["template_vars"])
    assert code == 0


def test_validate_clean(tmp_path):
    clean = tmp_path / "clean.md"
    clean.write_text("# My Product\n\nAll good here.\n")
    data, code = run_script(str(tmp_path), "--validate", str(clean))
    assert data["clean"] is True
    assert code == 0


def test_validate_dirty(tmp_path):
    dirty = tmp_path / "dirty.md"
    dirty.write_text("---\nworkflowType: prd\n---\n\n# My Product\n")
    data, code = run_script(str(tmp_path), "--validate", str(dirty))
    assert data["clean"] is False
    assert code == 1


if __name__ == "__main__":
    tests = [
        test_no_prd_found,
        test_discovers_prd,
        test_detects_markers,
        test_validate_clean,
        test_validate_dirty,
    ]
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
