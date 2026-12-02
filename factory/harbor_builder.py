"""Harbor 0.25.x task package emitter."""

from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from .models import FeatureBlueprint, FileEdit, RepoProfile


def apply_file_edits(repo_dir: Path, edits: list[FileEdit]) -> None:
    """Apply grounded anchor replacements inside `repo_dir`."""
    for edit in edits:
        target = repo_dir / edit.rel_path
        content = target.read_text(encoding="utf-8")
        if edit.anchor not in content:
            raise ValueError(
                f"Anchor not found in {edit.rel_path}: {edit.description}"
            )
        updated = content.replace(edit.anchor, edit.replacement, 1)
        target.write_text(updated, encoding="utf-8", newline="\n")


def generate_git_patch(profile: RepoProfile, edits: list[FileEdit]) -> str:
    """Generate a real unified `git diff` against `profile.base_commit`."""
    with tempfile.TemporaryDirectory(prefix="click_patch_") as tmp:
        worktree = Path(tmp) / "repo"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", profile.repo_path, str(worktree)],
            check=True,
        )
        subprocess.run(
            ["git", "-C", str(worktree), "checkout", "--quiet", profile.base_commit],
            check=True,
        )
        apply_file_edits(worktree, edits)
        diff = subprocess.check_output(
            ["git", "-C", str(worktree), "diff", "--no-color"],
            text=True,
            encoding="utf-8",
        )
        if not diff.strip():
            raise RuntimeError("Generated git diff is empty.")
        return diff


def _write_lf(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def _select_pass_to_pass(profile: RepoProfile, bp: FeatureBlueprint) -> list[str]:
    """Select real pytest node IDs from the regression test files at base_commit."""
    prefixes = tuple(bp.regression_test_files)
    selected = [
        node_id
        for node_id in profile.collected_pass_tests
        if node_id.startswith(prefixes)
    ]
    if not selected:
        selected = profile.collected_pass_tests[:50]
    return selected


def _render_task_toml(profile: RepoProfile, bp: FeatureBlueprint) -> str:
    tags_toml = json.dumps(bp.tags)
    return f"""schema_version = "1.4"

[metadata]
title = {json.dumps(bp.title)}
author_name = "Innodata Coding Task Factory"
difficulty = {json.dumps(bp.difficulty)}
category = "feature-development"
tags = {tags_toml}
repo = {json.dumps(profile.repo_name)}
repo_url = {json.dumps(profile.repo_url)}
base_commit = {json.dumps(profile.base_commit)}
tag = {json.dumps(profile.tag_name)}
language = {json.dumps(profile.language)}
test_runner = {json.dumps(profile.test_runner)}
license = {json.dumps(profile.license_name)}
subsystem = {json.dumps(bp.subsystem)}
variation_axis = {json.dumps(bp.variation_axis)}

[verifier]
timeout_sec = 300.0
environment_mode = "separate"

[agent]
timeout_sec = 600.0

[environment]
build_timeout_sec = 600.0
cpus = 2
memory = "4G"
storage = "10G"
"""


def _render_dockerfile(profile: RepoProfile) -> str:
    return f"""FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends git \\
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

RUN git clone --quiet {profile.repo_url}.git /app \\
    && git checkout --quiet {profile.base_commit} \\
    && pip install --no-cache-dir -e . \\
    && pip install --no-cache-dir pytest==8.3.5
"""


def _render_solve_sh(patch_diff: str) -> str:
    # Choose a delimiter guaranteed not to appear inside patch_diff.
    delim = "__HARBOR_ORACLE_PATCH_EOF__"
    while delim in patch_diff:
        delim += "_X"
    return f"""#!/bin/bash
set -euo pipefail

cd /app

git apply - <<'{delim}'
{patch_diff.rstrip()}
{delim}
"""


def _render_test_sh(bp: FeatureBlueprint) -> str:
    return f"""#!/bin/bash
set -u

mkdir -p /logs/verifier
cd /app

cp /tests/{bp.test_filename} /app/tests/{bp.test_filename}

python - <<'__HARBOR_VERIFY_EOF__'
import json
import subprocess
from pathlib import Path

with open("/tests/fail_to_pass.json", encoding="utf-8") as f:
    fail_to_pass = json.load(f)

with open("/tests/pass_to_pass.json", encoding="utf-8") as f:
    pass_to_pass = json.load(f)

def run_node_ids(node_ids):
    passed = 0
    failed = 0
    for i in range(0, len(node_ids), 50):
        chunk = node_ids[i : i + 50]
        proc = subprocess.run(
            ["pytest", "-q", "--tb=short", *chunk],
            cwd="/app",
            capture_output=True,
            text=True,
        )
        print(proc.stdout)
        if proc.stderr:
            print(proc.stderr)
        if proc.returncode == 0:
            passed += len(chunk)
            continue
        for nid in chunk:
            sub = subprocess.run(
                ["pytest", "-q", "--tb=no", nid],
                cwd="/app",
                capture_output=True,
                text=True,
            )
            if sub.returncode == 0:
                passed += 1
            else:
                failed += 1
    return passed, failed

reg_passed, reg_failed = run_node_ids(pass_to_pass)
feat_passed, feat_failed = run_node_ids(fail_to_pass)

if reg_failed > 0:
    reward = 0.0
elif feat_failed == 0 and len(fail_to_pass) > 0:
    reward = 1.0
else:
    reward = round(feat_passed / max(len(fail_to_pass), 1), 4)

Path("/logs/verifier/reward.txt").write_text(f"{{reward}}\\n", encoding="utf-8")
Path("/logs/verifier/rewards.json").write_text(
    json.dumps(
        {{
            "reward": reward,
            "regression_passed": reg_passed,
            "regression_failed": reg_failed,
            "feature_passed": feat_passed,
            "feature_failed": feat_failed,
        }},
        indent=2,
    ) + "\\n",
    encoding="utf-8",
)
__HARBOR_VERIFY_EOF__
"""


def build_harbor_task_package(
    profile: RepoProfile,
    bp: FeatureBlueprint,
    output_root: Path,
) -> Path:
    """Write a complete Harbor 0.25.x task package directory for `bp`."""
    task_dir = output_root / bp.task_id
    # Create/reuse directory in-place instead of rmtree to avoid Windows/OneDrive folder locks.
    task_dir.mkdir(parents=True, exist_ok=True)

    patch_diff = generate_git_patch(profile, bp.edits)
    pass_to_pass = _select_pass_to_pass(profile, bp)

    _write_lf(task_dir / "task.toml", _render_task_toml(profile, bp))
    _write_lf(task_dir / "instruction.md", bp.instruction_md.strip() + "\n")
    _write_lf(task_dir / "environment" / "Dockerfile", _render_dockerfile(profile))
    _write_lf(task_dir / "solution" / "patch.diff", patch_diff)
    _write_lf(task_dir / "solution" / "solve.sh", _render_solve_sh(patch_diff))
    _write_lf(task_dir / "tests" / bp.test_filename, bp.test_code.strip() + "\n")
    _write_lf(
        task_dir / "tests" / "fail_to_pass.json",
        json.dumps(bp.fail_to_pass_tests, indent=2) + "\n",
    )
    _write_lf(
        task_dir / "tests" / "pass_to_pass.json",
        json.dumps(pass_to_pass, indent=2) + "\n",
    )
    _write_lf(task_dir / "tests" / "test.sh", _render_test_sh(bp))

    return task_dir
