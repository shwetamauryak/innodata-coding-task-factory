# Feature Request: Sensitive Parameter Redaction (`secret=True`)

## Overview
Add a `secret: bool = False` flag to `click.Parameter` (inherited by `Option` and `Argument`) that prevents sensitive inputs and defaults from leaking into exception messages, help text, or context audit snapshots.

## Functional Requirements
1. **`Parameter.secret` Attribute**:
   - Accept `secret: bool = False` on `click.Parameter.__init__` (available via `Option(..., secret=True)` and `Argument(..., secret=True)`).
   - Store `self.secret: bool`.

2. **Safe Context Snapshot (`Context.get_redacted_params`)**:
   - Add `Context.get_redacted_params(self) -> dict[str, Any]` on `click.Context`.
   - Returns a shallow copy of `self.params` where any parameter marked `secret=True` has its value masked:
     - `None` remains `None`.
     - A `tuple` (e.g. `multiple=True` or `nargs > 1`) is replaced by a `tuple` of `"***"` of the same length.
     - A `list` is replaced by a `list` of `"***"` of the same length.
     - Any other non-`None` value is replaced by `"***"`.
   - Non-secret parameters keep their exact values.

3. **Error Message Redaction (`BadParameter` & `Parameter.process_value`)**:
   - When `self.secret` is `True` and `BadParameter` (excluding `MissingParameter`) is raised while processing or validating that parameter's value, redact any occurrence of the raw input token(s) in `exc.message` to `"***"` (preserving error structure, e.g., `'***' is not one of 'dev', 'prod'.` or `*** is not a valid integer.`).
   - Also check in `BadParameter.format_message()`: if `self.param is not None and getattr(self.param, "secret", False)` and `not isinstance(self, MissingParameter)`, if `self.ctx` has a recorded raw secret value for `self.param.name`, ensure it is redacted in the formatted output as well.

4. **Help Default Masking (`Option.get_help_extra`)**:
   - In `Option.get_help_extra(ctx)`, when `self.secret` is `True` and `"default"` is included (e.g. `show_default=True` with a non-empty default), mask `extra["default"]` to `"***"` so plaintext secrets are never printed in `--help`.

## Constraints
- `ctx.params` must continue holding the real unmasked value for command callback execution.
- All existing parameter, type conversion, and context tests must continue passing.
