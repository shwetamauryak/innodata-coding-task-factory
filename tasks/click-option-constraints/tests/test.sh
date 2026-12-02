#!/bin/bash
set -u

mkdir -p /logs/verifier
cd /app

cp /tests/test_feature_option_constraints.py /app/tests/test_feature_option_constraints.py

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

Path("/logs/verifier/reward.txt").write_text(f"{reward}\n", encoding="utf-8")
Path("/logs/verifier/rewards.json").write_text(
    json.dumps(
        {
            "reward": reward,
            "regression_passed": reg_passed,
            "regression_failed": reg_failed,
            "feature_passed": feat_passed,
            "feature_failed": feat_failed,
        },
        indent=2,
    ) + "\n",
    encoding="utf-8",
)
__HARBOR_VERIFY_EOF__
