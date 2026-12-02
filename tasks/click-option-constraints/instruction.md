# Feature Request: Declarative Option Mutual-Exclusion & Co-Requirement Constraints

## Overview
Add first-class declarative constraint support to `click.Option` (and `@click.option`) so CLI authors can declare:
- `conflicts_with`: option parameter names that cannot be actively supplied alongside this option.
- `requires`: option parameter names that must be actively supplied whenever this option is actively supplied.

## Functional Requirements
1. **`Option.__init__` Parameters**:
   - Accept `conflicts_with: Sequence[str] | None = None` and `requires: Sequence[str] | None = None` on `click.Option`.
   - Normalize both to `tuple[str, ...]` attributes `self.conflicts_with` and `self.requires` (defaulting to `()`).
   - Validate at construction time in `Option._validate`:
     - Raise `ValueError` if an option lists its own `name` in `conflicts_with` or `requires`.
     - Raise `ValueError` if the same parameter name appears in both `conflicts_with` and `requires`.

2. **Constraint Evaluation in `Command.parse_args`**:
   - After parsing all parameters and converting `UNSET` to `None`, validate constraints when `not ctx.resilient_parsing`.
   - An option is considered **actively provided** if `ctx.get_parameter_source(param.name)` is `ParameterSource.COMMANDLINE` or `ParameterSource.ENVIRONMENT` (values coming solely from `ParameterSource.DEFAULT` or `ParameterSource.DEFAULT_MAP` must NOT trigger `conflicts_with` or satisfy `requires`).
   - If an actively provided `Option` lists a target in `conflicts_with` that is also actively provided, raise `click.UsageError` citing both options (e.g., `"'--json' is mutually exclusive with '--yaml'."`).
   - If an actively provided `Option` lists a target in `requires` that is NOT actively provided, raise `click.UsageError` citing both options (e.g., `"'--ssl-cert' requires '--ssl-key'."`).
   - If a `conflicts_with` or `requires` target name matches a parameter on the command, use its `get_error_hint(ctx)` in the error message; otherwise fall back to `repr(target_name)`.

3. **Help Output Integration (`Option.get_help_extra` & `Option.get_help_record`)**:
   - Add `"conflicts_with"` and `"requires"` entries to `types.OptionHelpExtra` (`tuple[str, ...]`) when non-empty, resolving display names (e.g. `param.opts[0]` or target name).
   - Render them inside `[...]` in `Option.get_help_record` (e.g., `conflicts with: --yaml` and `requires: --ssl-key`).

## Constraints
- Existing Click option, default, parser, and help behavior must remain backward compatible.
- Do not modify unrelated public APIs.
