#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6.0"]
# ///
"""Resolve custom-bmad module config paths from _bmad/config.yaml and config.user.yaml."""

import argparse
import json
import sys
from pathlib import Path

import yaml


def load_yaml(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def resolve_config(project_root: Path) -> dict:
    config = load_yaml(project_root / "_bmad" / "config.yaml")
    user_config = load_yaml(project_root / "_bmad" / "config.user.yaml")

    # Precedence: user module section > module section > user root > root > bmad-method section > default
    def pick(*values, default=""):
        return next((v for v in values if v), default)

    cm = config.get("custom-bmad") or {}
    ucm = user_config.get("custom-bmad") or {}
    bm = config.get("bmad-method") or {}

    planning_artifacts = pick(
        ucm.get("planning_artifacts"),
        cm.get("planning_artifacts"),
        user_config.get("planning_artifacts"),
        config.get("planning_artifacts"),
        bm.get("planning_artifacts"),
        default="{project-root}/_bmad-output/planning-artifacts",
    )
    prd_output_path = pick(
        ucm.get("prd_output_path"),
        cm.get("prd_output_path"),
        user_config.get("prd_output_path"),
        config.get("prd_output_path"),
        default="{project-root}/docs/prd",
    )

    root = str(project_root)
    return {
        "planning_artifacts": planning_artifacts.replace("{project-root}", root),
        "prd_output_path": prd_output_path.replace("{project-root}", root),
        "config_found": (project_root / "_bmad" / "config.yaml").exists(),
    }


def main():
    parser = argparse.ArgumentParser(description="Resolve custom-bmad config paths")
    parser.add_argument("project_root", nargs="?", default=".", help="Project root directory")
    parser.add_argument("-o", "--output", help="Output file (default: stdout)")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    try:
        result = resolve_config(Path(args.project_root).resolve())
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(2)

    output = json.dumps(result, indent=2)
    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        if args.verbose:
            print(f"Config written to {args.output}", file=sys.stderr)
    else:
        print(output)


if __name__ == "__main__":
    main()
