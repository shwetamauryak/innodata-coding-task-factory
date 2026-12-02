# Feature Request: Scoped `.env` File Parsing & Non-Mutating Context Precedence

## Overview
Add built-in `.env` file parsing (`parse_dotenv` and `load_dotenv` in `click.utils`, exported on `click`) and non-mutating `env_file` / `env_file_strict` support on `click.Context` so CLIs can load environment defaults safely per context without mutating global `os.environ`.

## Functional Requirements
1. **Dotenv Parsing Utilities (`click.utils` & `click.__init__`)**:
   - `parse_dotenv(text: str) -> dict[str, str]`:
     - Parse lines into a `dict[str, str]`.
     - Ignore empty lines and lines starting with `#`.
     - Strip an optional leading `export ` prefix before `KEY=VALUE`.
     - Ignore lines without `=`.
     - Trim whitespace around keys; ignore empty keys.
     - Support single-quoted (`'...'`) and double-quoted (`"..."`, unescaping `\n`, `\t`, `\"`, `\\`) values.
     - For unquoted values, strip inline `# comment` when preceded by whitespace (e.g. `PORT=8080 # port` -> `"8080"`) and strip outer whitespace.
   - `load_dotenv(path: str | os.PathLike[str], *, strict: bool = False) -> dict[str, str]`:
     - Read UTF-8 text from `path` and return `parse_dotenv(text)`.
     - If `path` does not exist: raise `click.FileError` when `strict=True`, or return `{}` when `strict=False`.

2. **Context Integration (`Context.env_file` & `Context.env_file_strict`)**:
   - Add `env_file: str | os.PathLike[str] | Sequence[str | os.PathLike[str]] | None = None` and `env_file_strict: bool = False` to `click.Context.__init__` (usable via `context_settings={"env_file": ...}`).
   - Load the specified file (or sequence of files in order, where later files override earlier ones) into `ctx._env_file_vars: dict[str, str]` without modifying `os.environ`.
   - Subcommands (`parent is not None`) inherit `parent._env_file_vars` when `env_file is None`.

3. **Precedence & Resolution (`Parameter.resolve_envvar_value` & `Option.resolve_envvar_value`)**:
   - Resolve environment variable lookups via `ctx.get_envvar(name)` (checking `os.environ.get(name)` first; falling back to `ctx._env_file_vars.get(name)` if absent or empty).
   - Both explicit `envvar=...` and `auto_envvar_prefix=...` must support `.env` fallback and preserve strict precedence:
     `COMMANDLINE > OS os.environ > env_file > DEFAULT_MAP > DEFAULT`.
   - Values resolved from `env_file` must report `ParameterSource.ENVIRONMENT` from `ctx.get_parameter_source(...)`.

## Constraints
- Never mutate `os.environ` when loading `env_file`.
- Existing `envvar`, `auto_envvar_prefix`, and `default_map` tests must continue passing.
