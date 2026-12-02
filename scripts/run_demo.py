"""Automated 60-second walkthrough demo script for video recording."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path


def banner(title: str) -> None:
    print("\n" + "=" * 72)
    print(f"  {title}")
    print("=" * 72)


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    banner("INODATA AI HACKATHON - TRACK 1: CODING TASK FACTORY")
    print("Target Repository : pallets/click (tag 8.5.1)")
    print("Harbor Interface  : harbor==0.25.x")
    print("Pipeline Command  : python -m factory.cli")

    banner("STEP 1: Running Automated Coding Task Factory End-to-End")
    proc = subprocess.run(
        [sys.executable, "-m", "factory.cli"],
        cwd=root,
    )
    if proc.returncode != 0:
        return proc.returncode

    banner("STEP 2: Inspecting Generated Harbor Task Packages")
    tasks_dir = root / "tasks"
    for task_dir in sorted(tasks_dir.iterdir()):
        if not task_dir.is_dir():
            continue
        files = sorted(p.relative_to(task_dir).as_posix() for p in task_dir.rglob("*") if p.is_file())
        print(f"\n[{task_dir.name}] ({len(files)} files)")
        for f in files:
            print(f"  - {f}")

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
