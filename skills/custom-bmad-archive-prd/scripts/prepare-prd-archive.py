#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6.0"]
# ///
"""
Pre-pass for custom-bmad-archive-prd.

Discovers BMad PRD candidates, parses frontmatter, scans for temporary markers,
and proposes a kebab-case archive filename. Also supports --validate to verify
an archived file is clean.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Optional

import yaml

BMAD_FM_FIELDS = {"stepsCompleted", "inputDocuments", "workflowType"}
TEMPLATE_VAR_RE = re.compile(r"\{\{[^}]+\}\}")
WIP_MARKER_RE = re.compile(r"\[(?:DRAFT|TODO|NOTE|FIXME|WIP)\]", re.IGNORECASE)
_KEBAB_STRIP = re.compile(r"[^a-z0-9\s-]")
_KEBAB_SPACES = re.compile(r"[\s_]+")
_KEBAB_DASHES = re.compile(r"-{2,}")
_PRD_BOILERPLATE = re.compile(
    r"product requirements? document\s*[-–]?\s*", flags=re.IGNORECASE
)


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---"):
        return {}, text
    end = text.find("\n---", 3)
    if end == -1:
        return {}, text
    try:
        fm = yaml.safe_load(text[3:end]) or {}
    except yaml.YAMLError:
        fm = {}
    return fm, text[end + 4:].lstrip("\n")


def to_kebab(s: str) -> str:
    s = s.lower()
    s = _KEBAB_STRIP.sub("", s)
    s = _KEBAB_SPACES.sub("-", s)
    s = _KEBAB_DASHES.sub("-", s)
    return s.strip("-")


def derive_filename(body: str) -> tuple[Optional[str], bool]:
    """Return (filename, name_from_unfilled_template)."""
    for line in body.splitlines():
        line = line.strip()
        if line.startswith("# "):
            title = line[2:].strip()
            title = _PRD_BOILERPLATE.sub("", title)
            title = re.sub(r"\s*prd\s*", " ", title, flags=re.IGNORECASE).strip(" -–")
            if TEMPLATE_VAR_RE.search(title):
                return to_kebab(TEMPLATE_VAR_RE.sub("", title)) or None, True
            if title:
                return to_kebab(title) or None, False
    return None, False


def discover_prds(planning_artifacts: Path) -> list[dict]:
    if not planning_artifacts.exists():
        return []
    candidates = []
    for md in planning_artifacts.rglob("*.md"):
        try:
            text = md.read_text(encoding="utf-8", errors="replace")
            fm, _ = parse_frontmatter(text)
            if fm.get("workflowType") == "prd":
                candidates.append({"path": str(md), "mtime": md.stat().st_mtime})
        except OSError:
            continue
    return sorted(candidates, key=lambda x: x["mtime"], reverse=True)


def analyze_prd(prd_path: Path) -> dict:
    text = prd_path.read_text(encoding="utf-8", errors="replace")
    fm, body = parse_frontmatter(text)
    template_vars = list(set(TEMPLATE_VAR_RE.findall(body)))
    wip_markers = list(set(WIP_MARKER_RE.findall(body)))
    proposed, from_unfilled = derive_filename(body)
    if proposed is None:
        proposed = to_kebab(prd_path.stem) or "archived-prd"
    return {
        "path": str(prd_path),
        "has_frontmatter": bool(fm),
        "frontmatter_fields_to_remove": [k for k in fm if k in BMAD_FM_FIELDS],
        "template_vars": template_vars,
        "wip_markers": wip_markers,
        "proposed_filename": proposed,
        "name_from_unfilled_template": from_unfilled,
        "clean_body": body,
    }


def validate_archived(archived_path: Path) -> dict:
    text = archived_path.read_text(encoding="utf-8", errors="replace")
    fm, body = parse_frontmatter(text)
    issues = []
    if fm:
        issues.append(f"frontmatter still present: {list(fm.keys())}")
    if tv := list(set(TEMPLATE_VAR_RE.findall(body))):
        issues.append(f"unfilled template variables: {tv}")
    if wm := list(set(WIP_MARKER_RE.findall(body))):
        issues.append(f"WIP markers still present: {wm}")
    return {"path": str(archived_path), "clean": not issues, "issues": issues}


def main():
    parser = argparse.ArgumentParser(
        description="Discover, analyze, and prepare a BMad PRD for archiving"
    )
    parser.add_argument("planning_artifacts", help="Path to planning_artifacts directory")
    parser.add_argument("--prd", help="Use this specific PRD path (skip discovery)")
    parser.add_argument("--validate", metavar="PATH", help="Validate archived file is clean")
    parser.add_argument("-o", "--output", help="Output file (default: stdout)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    if args.validate:
        result = validate_archived(Path(args.validate))
        _write(result, args.output)
        sys.exit(0 if result["clean"] else 1)

    planning_artifacts = Path(args.planning_artifacts)

    if args.prd:
        prd_path = Path(args.prd)
        if not prd_path.exists():
            print(json.dumps({"error": f"PRD not found: {prd_path}"}), file=sys.stderr)
            sys.exit(2)
        candidates = [{"path": str(prd_path), "mtime": prd_path.stat().st_mtime}]
    else:
        candidates = discover_prds(planning_artifacts)

    if not candidates:
        _write(
            {
                "candidates": [],
                "no_prd_found": True,
                "planning_artifacts": str(planning_artifacts),
            },
            args.output,
        )
        sys.exit(0)

    selected = analyze_prd(Path(candidates[0]["path"]))
    _write(
        {"candidates": candidates[:5], "selected": selected, "no_prd_found": False},
        args.output,
    )


def _write(data: dict, path: Optional[str]):
    output = json.dumps(data, indent=2)
    if path:
        Path(path).write_text(output, encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
