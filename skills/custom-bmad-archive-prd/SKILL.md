---
name: custom-bmad-archive-prd
description: Archives a completed PRD by stripping workflow metadata. Use when the user says 'archive the PRD', 'finalize and archive the PRD', or 'save the PRD to docs'.
---

# Archive PRD

## Overview

This skill archives a completed BMad PRD by removing workflow-tracking metadata, detecting any remaining temporary markers, deriving a descriptive filename from the document content, and saving the clean version to the configured archive path. Preserve all requirement content — the goal is a clean, standalone document free of session artifacts.

Supports `--headless` / `-H` with optional `--name {filename}` for automated or CI use.

## On Activation

### Step 1: Resolve the Workflow Block

Run: `python3 {project-root}/_bmad/scripts/resolve_customization.py --skill {skill-root} --key workflow`

If the script fails, resolve the `workflow` block yourself by reading `{skill-root}/customize.toml`, `{project-root}/_bmad/custom/custom-bmad-archive-prd.toml`, and `{project-root}/_bmad/custom/custom-bmad-archive-prd.user.toml` in order, applying scalar-override merge rules.

### Step 2: Load Config

Run: `uv run scripts/resolve-config.py {project-root}`

If the script fails or is unavailable, load `{project-root}/_bmad/config.yaml` and `{project-root}/_bmad/config.user.yaml` manually (root level and `custom-bmad` section). If config is missing entirely, let the user know `custom-bmad-setup` can configure the module at any time and proceed with defaults.

Resolve:
- `{planning_artifacts}` — source path for PRD discovery (default: `{project-root}/_bmad-output/planning-artifacts`)
- `{prd_output_path}` — archive destination (default: `{project-root}/docs/prd`)

### Step 3: Parse Flags

If `--headless` / `-H` was passed, set `{headless_mode}=true`.
If `--name {value}` was provided, store as `{confirmed_name}` and skip Steps 3 and 4 of the workflow.

## Workflow

### 1. Locate and Analyze PRD

Run the pre-pass script to discover candidates and analyze the selected PRD:

```
uv run scripts/prepare-prd-archive.py {planning_artifacts} [--prd {path-if-provided}]
```

If the script is unavailable, scan `{planning_artifacts}` manually for `.md` files with `workflowType: 'prd'` in their frontmatter, sorted by modification time.

**If no PRD is found** (`"no_prd_found": true` or empty scan), respond:
> "No BMad PRD found in `{planning_artifacts}`. You can provide a direct file path to archive, or run `bmad-create-prd` to create one first."
Stop and wait for user input.

If multiple candidates exist and `{headless_mode}` is false, present the top candidates for selection. In headless mode, use the most recent.

### 2. Review Findings

The script's `"selected"` object (or your manual analysis) identifies everything that must not appear in the archived document:

- **YAML frontmatter** (`---` … `---`) — workflow tracking state (`stepsCompleted`, `inputDocuments`, `workflowType`), not product requirements
- **Unfilled template variables** — any `{{...}}` placeholders remaining in the content
- **Work-in-progress markers** — `[DRAFT]`, `[TODO]`, `[NOTE]`, and similar annotations

### 3. Confirm Filename

Use `"proposed_filename"` from the script output as the basis for the archive name.

If `"name_from_unfilled_template": true`, the proposed name is derived from an unfilled template variable. Do not use it silently — ask the user to provide the product or project name explicitly before proceeding.

In headless mode with `--name` provided, use `{confirmed_name}` and skip this step.

### 4. Confirm Archive

Skip this step if `{headless_mode}` is true.

Present:
- Source file path
- Summary of temporary items found (by category and count)
- Proposed archive path: `{prd_output_path}/{name}.md`

If a file already exists at `{prd_output_path}/{name}.md`, surface before proceeding:
> "⚠ `{name}.md` already exists. Overwrite, rename to `{name}-v2.md`, or cancel?"

Wait for confirmation before writing.

### 5. Archive and Verify

Create `{prd_output_path}` if it does not exist. Strip all identified temporary data from the PRD content and write the clean document to `{prd_output_path}/{confirmed-name}.md`.

Verify the output is clean by running:
```
uv run scripts/prepare-prd-archive.py {planning_artifacts} --validate {prd_output_path}/{confirmed-name}.md
```

If validation reports issues, surface them to the user.

Confirm the saved location. Suggest next steps: `bmad-create-architecture` or `bmad-create-epics-and-stories`.

Run: `python3 {project-root}/_bmad/scripts/resolve_customization.py --skill {skill-root} --key workflow.on_complete`

If the resolved `workflow.on_complete` is non-empty, follow it as the final terminal instruction before exiting.
