# Technical Explanation — Automated Coding Task Factory

## 1. System Architecture

The **Automated Coding Task Factory** (`innodata-coding-task-factory`) is a deterministic, repository-grounded pipeline that ingests a clean Git checkout of `pallets/click` and continuously synthesizes, packages, lints, and validates Harbor `0.25.x` feature-development benchmarks.

```text
  pallets/click (tag 8.5.1, clean git HEAD)
         │
         ▼
  [1] RepoAnalyzer (factory/repo_analyzer.py)
      • Resolves 40-char base_commit (cf19179e8e2fd54c601378cec9e0d21bb12b6fb1)
      • Parses src/click/*.py via Python ast into ModuleSummary objects
      • Collects baseline pytest node IDs via pytest --collect-only
         │
         ▼
  [2] VariationPlanner + Feature Synthesizer
      (factory/variation_planner.py, factory/blueprints.py, factory/llm_client.py)
      • Plans 5 orthogonal feature tasks across disjoint Click subsystems
      • Grounds every code edit anchor directly against live repository files
      • Supports optional Gemini/OpenAI audit via env vars (offline fallback by default)
         │
         ▼
  [3] HarborBuilder (factory/harbor_builder.py)
      • Generates real unified git diff patches in isolated temporary clones
      • Emits Harbor 0.25.x task packages (schema_version = "1.4") with LF endings
      • Writes instruction.md, task.toml, environment/Dockerfile, solution/, tests/
         │
         ▼
  [4] Automated Validator (factory/validator.py)
      • Runs `harbor lint --json` static compliance checks
      • Runs isolated Baseline (nop) verification -> expects reward = 0.0
      • Runs isolated Oracle verification -> expects reward = 1.0
      • Runs Mutation Testing against broken implementations -> expects 100% kill rate
```

---

## 2. Design Decisions & Core Assumptions

### 2.1 Why `pallets/click` at Release Tag `8.5.1`
- **Stability & Speed**: `pallets/click` tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) is a modern, production-stable Python release supporting Python `>=3.10` with a fast, deterministic `pytest` suite (2,350+ passing tests in ~12 seconds) and zero external network or service dependencies.
- **Rich Architectural Surface**: Click exposes clean extension points across option parsing, subcommand routing, parameter types/security, CLI introspection, and environment configuration, making it ideal for non-overlapping feature-development tasks.

### 2.2 Harbor `0.25.x` Compliance Engineering
- **Schema & Static Linting**: Every generated `task.toml` declares `schema_version = "1.4"`, places repository metadata (`base_commit`, `repo`, `repo_url`, `license`, `subsystem`, `variation_axis`) under `[metadata]`, and configures `[verifier] environment_mode = "separate"` to satisfy `harbor lint`.
- **Zero Runtime Verifier Network/Install**: `environment/Dockerfile` pre-clones `pallets/click`, checks out `base_commit`, runs `pip install --no-cache-dir -e .`, and pins `pytest==8.3.5`. `tests/test.sh` executes offline using pre-installed `pytest`, eliminating `VERIFIER_RUNTIME_INSTALL` and `VERIFIER_NETWORK_DOWNLOAD` lint violations.
- **Self-Contained Oracle (`solution/solve.sh`)**: `solve.sh` embeds the unified `git diff` via an EOF-safe heredoc (`git apply - <<'__HARBOR_ORACLE_PATCH_EOF__'`), while `solution/patch.diff` is also saved alongside for human/judge inspection.
- **Cross-Platform Line Endings**: All Linux container artifacts (`Dockerfile`, `solve.sh`, `test.sh`, `task.toml`) are written with explicit LF (`\n`) endings even when generated on Windows hosts.
- **Command-Line Chunking**: Both `validator.py` and `tests/test.sh` batch `pytest` node IDs into length-bounded chunks to avoid OS `ARG_MAX` / Windows `CreateProcess` 32 KB limits when `pass_to_pass.json` contains hundreds of tests.

---

## 3. Task Variation Strategy (5 Orthogonal Subsystems)

Rather than superficial rewording or parameter renaming, `VariationPlanner` enforces uniqueness across **subsystem**, **variation axis**, **behavioral rules**, and **validation surfaces**:

| # | Task ID | Subsystem | Behavioral & Rule Focus | Key Files |
|---|---|---|---|---|
| 1 | `click-option-constraints` | Option Constraint Engine | `conflicts_with` & `requires` cross-option rules evaluated against `ParameterSource` (`COMMANDLINE` / `ENVIRONMENT` vs `DEFAULT` / `DEFAULT_MAP`) + `--help` metadata | `core.py`, `types.py` |
| 2 | `click-command-aliases` | Group Routing & Help | Multi-alias subcommand registration on `Group`, duplicate/self/cross-command collision errors, canonical `resolve_command`, chained groups, and `cmd (a, b)` help display | `core.py` |
| 3 | `click-secret-redaction` | Security & PII Redaction | `secret=True` masking across `BadParameter` type/choice/callback errors, `Context.get_redacted_params()` snapshots, and `--help` `[default: ***]` protection | `core.py`, `exceptions.py` |
| 4 | `click-help-json-schema` | CLI Introspection | Recursive `Command.to_help_dict` / `Group.to_help_dict` JSON-safe normalization (`UNSET`, `Enum`, callables, `Choice`), hidden filtering, and opt-in `--help-json` | `core.py` |
| 5 | `click-dotenv-context` | Env & Config Resolution | `parse_dotenv`/`load_dotenv` parser + scoped `Context(env_file=...)` inheritance and strict 5-tier precedence (`CLI > OS env > .env > default_map > default`) without mutating `os.environ` | `core.py`, `utils.py`, `__init__.py` |

---

## 4. Model & Tool Choices

- **Execution Mode**: The pipeline defaults to **AST-grounded deterministic synthesis** (`local-ast-grounded`) so judges and automated CI runners can reproduce identical verified task packages with zero external API keys or rate limits.
- **Optional LLM Adapter (`factory/llm_client.py`)**: Supports **Google Gemini** (`gemini-2.5-flash` via `GEMINI_API_KEY`) and **OpenAI** (`gpt-4.1-mini` via `OPENAI_API_KEY`) read strictly from environment variables for optional live LLM variation auditing.
- **Tools & Frameworks**:
  - Python `3.12` (`ast`, `subprocess`, `tempfile`, `json`, `argparse`)
  - `harbor==0.25.0` (`harbor lint` static validator & `task.toml` schema)
  - `pytest>=8.3.0` (test collection, regression execution, feature verification)
  - `Git 2.44+` (clean commit checkout, unified diff generation, isolated clone patching)
  - `ReportLab` (automated PDF solution deck generation)

---

## 5. Reused Components & Attribution

- **Target Repository**: [`pallets/click`](https://github.com/pallets/click) (BSD-3-Clause), commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag `8.5.1`).
- **Benchmark Format**: [Harbor Framework (`0.25.x`)](https://github.com/laude-institute/harbor) task specification (`task.toml`, `instruction.md`, `solution/solve.sh`, `tests/test.sh`, `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, `environment/Dockerfile`).
