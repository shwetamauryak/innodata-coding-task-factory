# Validation Evidence & Quality Report

## 1. Environment & Target Foundation

- **Target Repository**: `pallets/click` (`https://github.com/pallets/click`)
- **Pinned Release Tag**: `8.5.1`
- **Base Commit (`base_commit`)**: `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Baseline Upstream Test Suite**: `2350 passed, 108 skipped, 1 xfailed` (0 failures)
- **Harbor Interface Version**: `harbor==0.25.0` (`schema_version = "1.4"`)
- **Validation Machine**: Local Python `3.12.10` + Git `2.44.0` + `pytest` + `harbor lint` (Note: Docker is not installed on the authoring Windows host, so `nop`, `oracle`, and `mutation` executions were verified in isolated temporary Git clones checked out at `base_commit` with `PYTHONPATH=<clone>/src`, while Harbor structural/packaging compliance was verified via `harbor lint --json`).

---

## 2. Automated Validation Matrix (Final Clean Run)

All metrics below come directly from `validation_results/validation_summary.json` and per-task execution logs in `validation_results/logs/`:

| Task ID | Harbor Lint | Baseline (`nop`) Reward | `nop` Reg / Feat | Oracle (`solve`) Reward | Oracle Reg / Feat | Mutants Killed | Duration (s) |
|---|---:|---:|---:|---:|---:|---:|---:|
| `click-option-constraints` | PASS (`0` findings) | `0.0` | `838P / 0F` \| `0P / 7F` | `1.0` | `838P / 0F` \| `7P / 0F` | `2 / 2` (100%) | `113.12` |
| `click-command-aliases` | PASS (`0` findings) | `0.0` | `166P / 0F` \| `0P / 6F` | `1.0` | `166P / 0F` \| `6P / 0F` | `2 / 2` (100%) | `74.52` |
| `click-secret-redaction` | PASS (`0` findings) | `0.0` | `822P / 0F` \| `0P / 5F` | `1.0` | `822P / 0F` \| `5P / 0F` | `2 / 2` (100%) | `100.84` |
| `click-help-json-schema` | PASS (`0` findings) | `0.0` | `818P / 0F` \| `0P / 4F` | `1.0` | `818P / 0F` \| `4P / 0F` | `2 / 2` (100%) | `84.28` |
| `click-dotenv-context` | PASS (`0` findings) | `0.0` | `77P / 0F` \| `0P / 4F` | `1.0` | `77P / 0F` \| `4P / 0F` | `2 / 2` (100%) | `57.25` |

**Totals**: `5 / 5` Harbor Lint PASS | `5 / 5` Baseline `nop = 0.0` | `5 / 5` Oracle `1.0` | `2,721 / 2,721` Regression Checks Passing | `26 / 26` New Feature Tests Passing | `10 / 10` Mutants Killed (`100%`).

---

## 3. Mutation Testing Summary

Every task includes 2 deliberately flawed mutations applied on top of the oracle patch to verify that feature tests fail when critical behavioral invariants break:

1. **`click-option-constraints`**
   - `mut_treat_default_as_active`: Treats `ParameterSource.DEFAULT` as active -> **KILLED** (`3` feature tests failed).
   - `mut_skip_requires_validation`: Disables the `requires` constraint check -> **KILLED** (`1` feature test failed).
2. **`click-command-aliases`**
   - `mut_skip_alias_collision`: Disables duplicate alias collision checks in `Group.add_command` -> **KILLED** (`1` feature test failed).
   - `mut_omit_aliases_from_help`: Omits aliases from `Group.format_commands` -> **KILLED** (`1` feature test failed).
3. **`click-secret-redaction`**
   - `mut_disable_error_redaction`: Disables secret masking in `BadParameter` -> **KILLED** (`2` feature tests failed).
   - `mut_leak_help_default`: Prints plaintext default in `Option.get_help_extra` -> **KILLED** (`1` feature test failed).
4. **`click-help-json-schema`**
   - `mut_leak_hidden_subcommands`: Exposes hidden subcommands when `include_hidden=False` -> **KILLED** (`1` feature test failed).
   - `mut_raw_callable_default`: Skips `_json_safe_value` normalization -> **KILLED** (`2` feature tests failed).
5. **`click-dotenv-context`**
   - `mut_dotenv_overrides_os_env`: Checks `_env_file_vars` before `os.environ` -> **KILLED** (`1` feature test failed).
   - `mut_ignore_strict_flag`: Ignores `strict=True` on missing `.env` files -> **KILLED** (`1` feature test failed).

---

## 4. Failure Cases Caught & Documented Fixes During Pipeline Development

1. **Windows Command-Line Length Overflow (`WinError 206`)**:
   - *Failure*: Passing 800+ `pass_to_pass.json` pytest node IDs in a single `subprocess.run` exceeded the 32 KB Windows `CreateProcess` command-line limit.
   - *Fix*: Implemented character-budgeted batching in `factory/validator.py` and `tests/test.sh` (chunking at 14 KB / 50–250 node IDs) so every test in `pass_to_pass.json` runs deterministically without hitting OS limits.
2. **Non-JSON-Serializable `Choice(Enum)` Metadata in `to_help_dict()`**:
   - *Failure*: Initial oracle run on `click-help-json-schema` raised `TypeError: Object of type Mode is not JSON serializable` because `Choice.to_info_dict()` embeds raw `Enum` members in `choices`.
   - *Fix*: Wrapped `param.type.to_info_dict()` inside `_json_safe_value(...)` in `Command.to_help_dict`.
3. **Baseline `nop` False Pass on Negative Default Assertion**:
   - *Failure*: `test_help_json_disabled_by_default` initially checked only `--help-json` exit code `2`, which also held on untouched `base_commit` (`nop=0.25`).
   - *Fix*: Added `assert cmd.help_json_option is False` so the test strictly fails on `base_commit` (`nop=0.0`) and passes after oracle patching (`oracle=1.0`).
4. **Click Automatic Underscore-to-Hyphen Conversion & Dotenv Escaping**:
   - *Failure*: `@cli.command()` registers `list_items` as `list-items` and `internal_debug` as `internal-debug`; non-raw string literals also pre-expanded `\n` inside the dotenv test fixture.
   - *Fix*: Aligned test expectations to Click's canonical hyphenated command names and used raw string literals (`r"""..."""`) for dotenv test payloads.
