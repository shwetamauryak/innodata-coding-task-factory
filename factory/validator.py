"""Automated validation engine: Harbor lint, baseline (nop), oracle, and mutation testing."""

from __future__ import annotations

import json
import subprocess
import tempfile
import time
from pathlib import Path

from .harbor_builder import apply_file_edits
from .models import FeatureBlueprint, RepoProfile, ValidationReport


def run_harbor_lint(task_dir: Path, python_exe: str) -> tuple[bool, list[str]]:
    """Run `harbor lint --json` against a generated task package."""
    harbor_exe = str(Path(python_exe).with_name("harbor.exe"))
    if not Path(harbor_exe).exists():
        harbor_exe = str(Path(python_exe).with_name("harbor"))
    proc = subprocess.run(
        [harbor_exe, "lint", "--json", str(task_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    findings: list[str] = []
    if proc.stdout.strip():
        try:
            data = json.loads(proc.stdout)
            findings = [f"[{item['rule']}] {item['message']}" for item in data]
        except json.JSONDecodeError:
            findings = [proc.stdout.strip()]
    if proc.returncode not in (0, 1):
        findings.append(proc.stderr.strip() or f"harbor lint exited with {proc.returncode}")
    return (proc.returncode == 0 and len(findings) == 0), findings


def _run_pytest_nodes(
    repo_dir: Path,
    python_exe: str,
    node_ids: list[str],
) -> tuple[int, int, str]:
    """Execute pytest node IDs in `repo_dir` and return (passed, failed, output)."""
    proc = subprocess.run(
        [python_exe, "-m", "pytest", "-q", "--tb=short", *node_ids],
        cwd=repo_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode == 0:
        return len(node_ids), 0, proc.stdout

    passed = 0
    failed = 0
    for nid in node_ids:
        sub = subprocess.run(
            [python_exe, "-m", "pytest", "-q", "--tb=no", nid],
            cwd=repo_dir,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if sub.returncode == 0:
            passed += 1
        else:
            failed += 1
    return passed, failed, proc.stdout + "\n" + proc.stderr


def _compute_reward(
    reg_failed: int,
    feat_passed: int,
    feat_failed: int,
    total_feat: int,
) -> float:
    if reg_failed > 0:
        return 0.0
    if feat_failed == 0 and total_feat > 0:
        return 1.0
    return round(feat_passed / max(total_feat, 1), 4)


def _prepare_isolated_clone(profile: RepoProfile, dest_dir: Path) -> Path:
    repo = dest_dir / "click"
    subprocess.run(
        ["git", "clone", "--quiet", "--no-hardlinks", profile.repo_path, str(repo)],
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(repo), "checkout", "--quiet", profile.base_commit],
        check=True,
    )
    return repo


def _run_with_repo_pythonpath(
    repo_dir: Path,
    python_exe: str,
    node_ids: list[str],
) -> tuple[int, int, str]:
    """Run pytest ensuring `repo_dir/src` shadows any editable install."""
    import os

    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_dir / "src")
    total_passed = 0
    total_failed = 0
    outputs: list[str] = []

    chunks: list[list[str]] = []
    current: list[str] = []
    cur_len = 0
    for nid in node_ids:
        if current and (cur_len + len(nid) + 1 > 14000 or len(current) >= 250):
            chunks.append(current)
            current = []
            cur_len = 0
        current.append(nid)
        cur_len += len(nid) + 1
    if current:
        chunks.append(current)

    for chunk in chunks:
        proc = subprocess.run(
            [python_exe, "-m", "pytest", "-q", "--tb=short", *chunk],
            cwd=repo_dir,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        outputs.append(proc.stdout)
        if proc.stderr:
            outputs.append(proc.stderr)
        if proc.returncode == 0:
            total_passed += len(chunk)
            continue

        for nid in chunk:
            sub = subprocess.run(
                [python_exe, "-m", "pytest", "-q", "--tb=no", nid],
                cwd=repo_dir,
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            if sub.returncode == 0:
                total_passed += 1
            else:
                total_failed += 1

    return total_passed, total_failed, "\n".join(outputs)


def validate_task_package(
    profile: RepoProfile,
    bp: FeatureBlueprint,
    task_dir: Path,
    python_exe: str,
    log_dir: Path,
) -> ValidationReport:
    """Validate task package via Harbor lint, nop, oracle, and mutation testing."""
    start = time.monotonic()
    log_dir.mkdir(parents=True, exist_ok=True)

    lint_ok, lint_findings = run_harbor_lint(task_dir, python_exe)

    fail_to_pass = json.loads((task_dir / "tests" / "fail_to_pass.json").read_text(encoding="utf-8"))
    pass_to_pass = json.loads((task_dir / "tests" / "pass_to_pass.json").read_text(encoding="utf-8"))
    patch_path = (task_dir / "solution" / "patch.diff").resolve()
    test_src = task_dir / "tests" / bp.test_filename

    with tempfile.TemporaryDirectory(prefix=f"val_{bp.task_id}_") as tmp:
        tmp_path = Path(tmp)

        # 1) Baseline (nop) check: clean repo at base_commit + new feature tests.
        nop_repo = _prepare_isolated_clone(profile, tmp_path / "nop")
        (nop_repo / "tests" / bp.test_filename).write_text(
            test_src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
        )
        nop_reg_p, nop_reg_f, nop_reg_out = _run_with_repo_pythonpath(
            nop_repo, python_exe, pass_to_pass
        )
        nop_feat_p, nop_feat_f, nop_feat_out = _run_with_repo_pythonpath(
            nop_repo, python_exe, fail_to_pass
        )
        nop_reward = _compute_reward(nop_reg_f, nop_feat_p, nop_feat_f, len(fail_to_pass))

        # 2) Oracle check: apply solution/patch.diff + run regression + feature tests.
        ora_repo = _prepare_isolated_clone(profile, tmp_path / "oracle")
        subprocess.run(
            ["git", "-C", str(ora_repo), "apply", str(patch_path)],
            check=True,
        )
        (ora_repo / "tests" / bp.test_filename).write_text(
            test_src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
        )
        ora_reg_p, ora_reg_f, ora_reg_out = _run_with_repo_pythonpath(
            ora_repo, python_exe, pass_to_pass
        )
        ora_feat_p, ora_feat_f, ora_feat_out = _run_with_repo_pythonpath(
            ora_repo, python_exe, fail_to_pass
        )
        ora_reward = _compute_reward(ora_reg_f, ora_feat_p, ora_feat_f, len(fail_to_pass))

        # 3) Mutation testing: deliberately break oracle solution and confirm tests catch it.
        mutation_results = []
        for mut in bp.mutations:
            mut_repo = _prepare_isolated_clone(profile, tmp_path / mut.mutation_id)
            subprocess.run(
                ["git", "-C", str(mut_repo), "apply", str(patch_path)],
                check=True,
            )
            apply_file_edits(mut_repo, mut.edits)
            (mut_repo / "tests" / bp.test_filename).write_text(
                test_src.read_text(encoding="utf-8"), encoding="utf-8", newline="\n"
            )
            m_feat_p, m_feat_f, _ = _run_with_repo_pythonpath(
                mut_repo, python_exe, fail_to_pass
            )
            mutation_results.append(
                {
                    "mutation_id": mut.mutation_id,
                    "description": mut.description,
                    "feature_passed": m_feat_p,
                    "feature_failed": m_feat_f,
                    "killed": m_feat_f > 0,
                }
            )

    (log_dir / f"{bp.task_id}_nop.log").write_text(
        f"=== REGRESSION ({nop_reg_p} passed, {nop_reg_f} failed) ===\n{nop_reg_out}\n"
        f"=== FEATURE ({nop_feat_p} passed, {nop_feat_f} failed) ===\n{nop_feat_out}\n",
        encoding="utf-8",
    )
    (log_dir / f"{bp.task_id}_oracle.log").write_text(
        f"=== REGRESSION ({ora_reg_p} passed, {ora_reg_f} failed) ===\n{ora_reg_out}\n"
        f"=== FEATURE ({ora_feat_p} passed, {ora_feat_f} failed) ===\n{ora_feat_out}\n",
        encoding="utf-8",
    )

    return ValidationReport(
        task_id=bp.task_id,
        base_commit=profile.base_commit,
        lint_passed=lint_ok,
        lint_findings=lint_findings,
        nop_reward=nop_reward,
        nop_regression_passed=nop_reg_p,
        nop_regression_failed=nop_reg_f,
        nop_feature_passed=nop_feat_p,
        nop_feature_failed=nop_feat_f,
        oracle_reward=ora_reward,
        oracle_regression_passed=ora_reg_p,
        oracle_regression_failed=ora_reg_f,
        oracle_feature_passed=ora_feat_p,
        oracle_feature_failed=ora_feat_f,
        mutation_results=mutation_results,
        duration_sec=round(time.monotonic() - start, 2),
    )
