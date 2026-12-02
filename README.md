# Automated Coding Task Factory (Innodata AI Hackathon — Track 1)

An automated, Harbor `0.25.x`-compliant Coding Task Factory that analyzes `pallets/click` at a pinned stable release commit (`8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), plans **5 substantively distinct feature-development tasks** across orthogonal subsystems, emits complete Harbor task packages, and validates every task through:

1. **`harbor lint`** static compliance verification (`schema_version = "1.4"`, pinned dependencies, separated verifier isolation, zero test leaks).
2. **Baseline (`nop`) check** in an isolated git clone at `base_commit` (existing regression tests pass; new feature tests fail -> reward `0.0`).
3. **Oracle (`oracle`) check** after applying `solution/patch.diff` (all existing regression tests and new feature tests pass -> reward `1.0`).
4. **Mutation testing** against deliberately broken implementation variants to prove feature test integrity.

---

## Repository Structure

```text
innodata-coding-task-factory/
├── factory/
│   ├── cli.py                 # End-to-end pipeline CLI
│   ├── repo_analyzer.py       # Git checkout + Python AST + pytest discovery
│   ├── variation_planner.py   # Enforces 5 orthogonal subsystems & variation axes
│   ├── llm_client.py          # Optional Gemini / OpenAI adapter via env vars
│   ├── blueprints.py          # Feature synthesis + mutation test specs
│   ├── harbor_builder.py      # Emits Harbor 0.25.x task packages & git diffs
│   └── validator.py           # Harbor lint + nop + oracle + mutation runner
├── tasks/                     # 5 generated Harbor 0.25.x task packages
│   ├── click-option-constraints/
│   ├── click-command-aliases/
│   ├── click-secret-redaction/
│   ├── click-help-json-schema/
│   └── click-dotenv-context/
├── validation_results/        # Generated validation summary JSON & execution logs
├── docs/
│   ├── TECHNICAL_EXPLANATION.md
│   ├── VALIDATION_REPORT.md
│   ├── DEMO_VIDEO_SCRIPT.md
│   └── Innodata_Coding_Task_Factory_Deck.pdf
├── scripts/
│   ├── build_deck.py
│   └── run_demo.py
├── requirements.txt
├── pyproject.toml
└── .env.example
```

---

## Prerequisites

- **Python** >= 3.11
- **Git** >= 2.30
- **Harbor CLI** `harbor==0.25.*`
- **Docker** (required only when running containerized `harbor run -a nop/oracle` evaluations)

---

## Setup & Execution

### 1. Create Virtual Environment & Install Dependencies

```bash
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

### 2. Optional: Configure LLM Environment Variables

The factory runs deterministically offline using AST-grounded synthesis by default. To enable optional LLM variation auditing, set environment variables (never commit secrets):

```bash
cp .env.example .env
# Export GEMINI_API_KEY or OPENAI_API_KEY in your shell environment
```

### 3. Run the Coding Task Factory Pipeline

```bash
python -m factory.cli
```

This single command:
1. Clones/checks out `pallets/click` at tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`).
2. Parses `src/click/*.py` via Python `ast` and collects baseline `pytest` node IDs.
3. Generates 5 distinct feature tasks under `tasks/` with `instruction.md`, `task.toml`, `environment/Dockerfile`, `solution/solve.sh`, `solution/patch.diff`, and `tests/` (`test.sh`, `test_feature_*.py`, `fail_to_pass.json`, `pass_to_pass.json`).
4. Runs `harbor lint`, baseline `nop`, `oracle`, and mutation tests, writing results to `validation_results/validation_summary.json`.

### 4. Run Harbor Containerized Validation (Docker Required)

```bash
# Baseline (nop) check — expected reward: 0.0
harbor run -p tasks/click-option-constraints -a nop -k 1 -o out/nop -y

# Oracle check — expected reward: 1.0
harbor run -p tasks/click-option-constraints -a oracle -k 1 -o out/oracle -y
```

### 5. Run Demo Walkthrough

```bash
python scripts/run_demo.py
```

---

## Generated Tasks Summary

| Task ID | Subsystem | Behavioral Focus |
|---|---|---|
| `click-option-constraints` | Option Constraint Engine | `conflicts_with` & `requires` cross-parameter validation via `ParameterSource` |
| `click-command-aliases` | Group Routing & Help | First-class subcommand `aliases`, collision guard, canonical `resolve_command` |
| `click-secret-redaction` | Security & PII Redaction | `secret=True` masking across `BadParameter`, `Context.get_redacted_params()`, and `--help` |
| `click-help-json-schema` | CLI Introspection | `to_help_dict()` & opt-in `--help-json` with recursive `Group` tree & sentinel normalization |
| `click-dotenv-context` | Env & Config Resolution | `parse_dotenv`/`load_dotenv` & scoped `Context(env_file=...)` 5-tier precedence |
