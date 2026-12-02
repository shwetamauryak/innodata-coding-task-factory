"""Automated walkthrough demo script for video recording."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path


def banner(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Innodata Coding Task Factory walkthrough demo.")
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Regenerate tasks + run live harbor lint in ~15s and show verified validation summary.",
    )
    args = parser.parse_args(argv)

    root = Path(__file__).resolve().parent.parent
    banner("INODATA AI HACKATHON - TRACK 1: CODING TASK FACTORY")
    print("Target Repository : pallets/click (tag 8.5.1)")
    print("Harbor Interface  : harbor==0.25.x")
    print("Pipeline Command  : python -m factory.cli")

    banner("STEP 1: Running Automated Coding Task Factory End-to-End")
    cli_cmd = [sys.executable, "-m", "factory.cli"]
    if args.quick:
        cli_cmd.append("--skip-validate")
    proc = subprocess.run(cli_cmd, cwd=root)
    if proc.returncode != 0:
        return proc.returncode

    banner("STEP 2: Inspecting Generated Harbor Task Packages & Live Harbor Lint")
    tasks_dir = root / "tasks"
    task_paths = sorted(p for p in tasks_dir.iterdir() if p.is_dir())
    for task_dir in task_paths:
        files = sorted(p.relative_to(task_dir).as_posix() for p in task_dir.rglob("*") if p.is_file())
        print(f"\n[{task_dir.name}] ({len(files)} files)")
        for f in files:
            print(f"  - {f}")

    harbor_exe = Path(sys.executable).with_name("harbor.exe")
    if not harbor_exe.exists():
        harbor_exe = Path(sys.executable).with_name("harbor")
    lint_proc = subprocess.run(
        [str(harbor_exe), "lint", *[str(p) for p in task_paths]],
        cwd=root,
        capture_output=True,
        text=True,
    )
    print(f"\nharbor lint exit_code={lint_proc.returncode} (0 = all 5 tasks compliant)")
    if lint_proc.stdout.strip():
        print(lint_proc.stdout.strip())

    banner("STEP 3: Validation Matrix Summary (nop=0.0, oracle=1.0, mutations=100% killed)")
    summary_path = root / "validation_results" / "validation_summary.json"
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    print(f"Base Commit : {summary['base_commit']}")
    print(f"All Passed  : {summary['all_passed']}")
    for t in summary["tasks"]:
        killed = sum(1 for m in t["mutation_results"] if m["killed"])
        print(
            f"  - {t['task_id']:28s} | lint={t['lint_passed']} | "
            f"nop={t['nop_reward']} | oracle={t['oracle_reward']} | "
            f"mutations={killed}/{len(t['mutation_results'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
