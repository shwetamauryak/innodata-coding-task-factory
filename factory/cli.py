"""CLI entrypoint for the Automated Coding Task Factory."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from .blueprints import generate_feature_blueprints
from .harbor_builder import build_harbor_task_package
from .llm_client import detect_llm_config
from .repo_analyzer import DEFAULT_REPO_URL, DEFAULT_TAG, build_repo_profile, ensure_repo_clone
from .validator import validate_task_package
from .variation_planner import verify_task_variation


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="task-factory",
        description="Automated Harbor 0.25.x Coding Task Factory for pallets/click",
    )
    parser.add_argument(
        "--repo-dir",
        type=Path,
        default=Path(".cache/click"),
        help="Path to local clone of pallets/click",
    )
    parser.add_argument(
        "--repo-url",
        default=DEFAULT_REPO_URL,
        help="Git clone URL when --repo-dir does not exist",
    )
    parser.add_argument(
        "--ref",
        default=DEFAULT_TAG,
        help="Git tag or commit to check out (default: 8.5.1)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("tasks"),
        help="Directory where Harbor task packages will be written",
    )
    parser.add_argument(
        "--results-dir",
        type=Path,
        default=Path("validation_results"),
        help="Directory where validation metrics and logs will be saved",
    )
    parser.add_argument(
        "--skip-validate",
        action="store_true",
        help="Only generate task packages without running nop/oracle/mutation validation",
    )
    args = parser.parse_args(argv)

    python_exe = sys.executable
    print(f"[1/5] Preparing clean repository clone at {args.repo_dir} ({args.ref})...")
    repo_dir = ensure_repo_clone(args.repo_dir, repo_url=args.repo_url, ref=args.ref)

    print("[2/5] Analyzing repository AST and collecting baseline pytest targets...")
    profile = build_repo_profile(repo_dir, python_exe=python_exe, tag_name=args.ref)
    print(
        f"      Commit={profile.base_commit} | Modules={len(profile.modules)} | "
        f"Collected tests={len(profile.collected_pass_tests)}"
    )

    llm_cfg = detect_llm_config()
    print(f"[3/5] Generating 5 orthogonal feature tasks (mode={llm_cfg.provider})...")
    blueprints, synthesis_meta = generate_feature_blueprints(profile, llm_config=llm_cfg)
    variation_summary = verify_task_variation(blueprints, profile)
    print(
        f"      Verified variation across {variation_summary['unique_subsystems']} "
        f"distinct subsystems."
    )

    print(f"[4/5] Emitting Harbor 0.25.x task packages to {args.output_dir}/...")
    task_dirs: list[tuple] = []
    for bp in blueprints:
        tdir = build_harbor_task_package(profile, bp, args.output_dir)
        task_dirs.append((bp, tdir))
        print(f"      + {tdir}")

    if args.skip_validate:
        print("[5/5] Skipping validation (--skip-validate set).")
        return 0

    print("[5/5] Running Harbor lint, nop (0.0), oracle (1.0), and mutation testing...")
    args.results_dir.mkdir(parents=True, exist_ok=True)
    reports = []
    all_ok = True
    for bp, tdir in task_dirs:
        rep = validate_task_package(
            profile=profile,
            bp=bp,
            task_dir=tdir,
            python_exe=python_exe,
            log_dir=args.results_dir / "logs",
        )
        reports.append(asdict(rep))
        killed_count = sum(1 for m in rep.mutation_results if m["killed"])
        status = (
            rep.lint_passed
            and rep.nop_reward == 0.0
            and rep.oracle_reward == 1.0
            and killed_count == len(rep.mutation_results)
        )
        if not status:
            all_ok = False
        print(
            f"      {'PASS' if status else 'FAIL'} {rep.task_id}: "
            f"lint={rep.lint_passed} nop={rep.nop_reward} oracle={rep.oracle_reward} "
            f"mutations_killed={killed_count}/{len(rep.mutation_results)} ({rep.duration_sec}s)"
        )

    summary = {
        "repository": profile.repo_name,
        "tag": profile.tag_name,
        "base_commit": profile.base_commit,
        "synthesis": synthesis_meta,
        "variation_summary": variation_summary,
        "all_passed": all_ok,
        "tasks": reports,
    }
    (args.results_dir / "validation_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved validation report to {args.results_dir / 'validation_summary.json'}")
    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
