# Walkthrough Demo Video Script (2–3 Minutes)

Use this script with `scripts/run_demo.py` to record a crisp, high-impact walkthrough video.

## Recording Setup
- Terminal window zoomed to readable font size (`14pt–16pt`), inside `innodata-coding-task-factory/`.
- Activated virtual environment (`.\.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on Linux/macOS).
- Resolution: `1920x1080` (OBS Studio, Xbox Game Bar `Win+G`, or Loom).

---

## Scene-by-Scene Narration & Actions

### [0:00 – 0:25] Problem & Architecture Overview
- **Action**: Show `README.md` or Slide 2 of `Innodata_Coding_Task_Factory_Deck.pdf`.
- **Narration**:
  > "Hi! This is our submission for the Innodata AI Hackathon Track 1: Coding Task Factory. Instead of hand-crafting individual coding tasks, we built an automated pipeline that inspects `pallets/click` at pinned stable release 8.5.1, plans 5 substantively distinct feature tasks across orthogonal subsystems, emits Harbor 0.25.x task packages, and validates every single task via `harbor lint`, baseline `nop`, `oracle`, and mutation testing."

### [0:25 – 1:15] Live Pipeline Execution
- **Action**: Run:
  ```bash
  python scripts/run_demo.py
  ```
- **Narration**:
  > "Running `python scripts/run_demo.py` invokes `factory.cli` end-to-end. Step 1 checks out a clean `pallets/click` commit (`cf19179e...`). Step 2 parses `src/click/*.py` with Python AST and collects 2,459 baseline pytest targets. Step 3 verifies variation across 5 distinct subsystems: option constraint validation, group command aliases, secret parameter redaction, JSON CLI schema introspection, and scoped `.env` context precedence."

### [1:15 – 2:00] Inspecting a Harbor 0.25.x Task Package
- **Action**: Run:
  ```bash
  ls tasks/click-option-constraints
  head -n 25 tasks/click-option-constraints/task.toml
  head -n 25 tasks/click-option-constraints/instruction.md
  ```
- **Narration**:
  > "Each generated task folder strictly follows the Harbor 0.25.x interface: `instruction.md` for the agent, `task.toml` with `schema_version = "1.4"` and the exact 40-char `base_commit`, a pinned `environment/Dockerfile`, `solution/solve.sh` + `patch.diff`, and `tests/` with `test.sh`, `fail_to_pass.json`, and `pass_to_pass.json`."

### [2:00 – 2:35] Validation Matrix & Mutation Testing Evidence
- **Action**: Show the final summary printed by `run_demo.py` and run `harbor lint tasks/*`.
- **Narration**:
  > "All 5 tasks pass `harbor lint` with zero findings, score `0.0` on baseline `nop` (existing regression tests pass, new feature tests fail), score `1.0` on `oracle` (all regression + feature tests pass), and kill 100% of deliberately broken mutations (10/10 mutants caught). Thank you!"
