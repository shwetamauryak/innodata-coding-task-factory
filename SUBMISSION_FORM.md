# Innodata AI Hackathon — Submission Form Copy (Ready to Paste)

## 1. Challenges
Select: **Coding Task Factory**

---

## 2. Prototype Brief (<= 1024 characters)
> Character count: **905 / 1024**

```text
We built an automated Harbor 0.25.x Coding Task Factory targeting pallets/click at release 8.5.1 (commit cf19179e8e2fd54c601378cec9e0d21bb12b6fb1). The pipeline inspects src/click/*.py via Python AST and pytest discovery, then generates 5 distinct feature-development tasks across orthogonal subsystems: (1) Option Mutual-Exclusion & Co-Requirement Constraints (conflicts_with/requires), (2) First-Class Group Command Aliases & Collision Guards, (3) Sensitive Parameter Redaction (secret=True), (4) Machine-Readable CLI Schema Export (to_help_dict & --help-json), and (5) Scoped .env File Parsing & Context Precedence. Each task includes instruction.md, task.toml (schema v1.4), pinned environment/Dockerfile, solution/solve.sh + patch.diff, and tests/ (test.sh, fail_to_pass.json, pass_to_pass.json). All 5 tasks pass harbor lint (0 findings), baseline nop (0.0), oracle (1.0), and 10/10 mutation checks.
```

---

## 3. Technology Stack being used (<= 1024 characters)
> Character count: **656 / 1024**

```text
Python 3.12 (ast, subprocess, tempfile, argparse, json), Harbor CLI (harbor==0.25.* with schema_version 1.4 and harbor lint), pytest (>=8.3.5) for baseline test collection and feature/regression verification, Git (2.44+) for clean commit checkouts, isolated clones, and unified diff patches, PyYAML, ReportLab (PDF solution deck generation), Docker (containerized task environments based on python:3.12-slim), and an optional LLM adapter supporting Google Gemini (gemini-2.5-flash) and OpenAI (gpt-4.1-mini) via environment variables alongside a deterministic offline AST-grounded synthesis mode. Target repository: pallets/click (tag 8.5.1, BSD-3-Clause).
```

---

## 4. GitHub Public Repository Link
1. Push the contents of `innodata-coding-task-factory/` to a **public** GitHub repository (e.g. `https://github.com/<your-username>/innodata-coding-task-factory`).
2. Paste that `https://github.com/...` URL in the form field.

## 5. Demo Video Link
1. Activate `.venv` and run `python scripts/run_demo.py` while recording your screen (follow `docs/DEMO_VIDEO_SCRIPT.md`, ~2.5 minutes).
2. Upload the video to YouTube (Unlisted/Public) or Google Drive ("Anyone with the link can view") and paste the `https://...` URL.

## 6. Upload your solution deck
Upload: `docs/Innodata_Coding_Task_Factory_Deck.pdf` (under 5 MB).
