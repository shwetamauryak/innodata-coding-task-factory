# Feature Request: Machine-Readable CLI Schema Export (`to_help_dict` & `--help-json`)

## Overview
Add a machine-readable JSON introspection API (`Command.to_help_dict` and `Group.to_help_dict`) together with an opt-in `--help-json` eager CLI flag (`help_json_option=True` on `Command`) so tools and agents can inspect any Click CLI hierarchy as valid JSON.

## Functional Requirements
1. **`Command.to_help_dict(self, ctx: Context, include_hidden: bool = False) -> dict[str, Any]`**:
   - Returns a dictionary guaranteed to be serializable via `json.dumps(...)` (never containing raw `UNSET` sentinels, `Enum` objects, or raw Python callables):
     - `"schema_version"`: `"1.0"`
     - `"name"`: `self.name`
     - `"command_path"`: `ctx.command_path`
     - `"help"`: `self.help`
     - `"epilog"`: `self.epilog`
     - `"deprecated"`: `self.deprecated`
     - `"hidden"`: `self.hidden`
     - `"params"`: list of parameter dictionaries for `self.get_params(ctx)` (excluding parameters with `hidden=True` when `include_hidden=False`, and excluding Click's internal auto-generated `_click_default_help` / `_click_default_help_json` options).
   - Each serialized parameter dictionary must contain:
     - `"name"`, `"param_type"` (`param.param_type_name`), `"opts"`, `"secondary_opts"`, `"type"` (`param.type.to_info_dict()`), `"required"`, `"default"` (JSON-safe normalized value: `UNSET` -> `None`, `Enum` -> `val.value`, `callable` -> `"<dynamic>"`, `tuple`/`list` -> recursively normalized `list`, non-JSON primitives -> `str(val)`), `"multiple"`, `"nargs"`, `"is_flag"` (`getattr(param, "is_flag", False)`), `"envvar"` (`list` of strings if sequence, `str` if string, else `None`), `"help"`, `"hidden"` (`getattr(param, "hidden", False)`), `"deprecated"`.

2. **`Group.to_help_dict(self, ctx: Context, include_hidden: bool = False) -> dict[str, Any]`**:
   - Extends `super().to_help_dict(ctx, include_hidden=include_hidden)` with:
     - `"chain"`: `self.chain`
     - `"commands"`: dictionary mapping subcommand name to `subcmd.to_help_dict(sub_ctx, include_hidden=include_hidden)` for every subcommand in `self.list_commands(ctx)`.
   - Must skip subcommands where `subcmd.hidden` is `True` unless `include_hidden=True`.

3. **Opt-in `--help-json` Flag (`help_json_option: bool = False`)**:
   - Accept `help_json_option: bool = False` on `click.Command.__init__` (defaults to `False` to preserve existing parameter lists and `--help` output).
   - When `help_json_option=True`, `Command.get_params(ctx)` includes a cached eager `--help-json` option (stored under reserved name `_click_default_help_json`) that prints `json.dumps(ctx.command.to_help_dict(ctx), indent=2)` to stdout and exits with code `0` (unless `ctx.resilient_parsing` or `--help-json` is already claimed by a user parameter).

## Constraints
- Existing `to_info_dict()` methods and `--help` formatting must remain untouched and backward compatible.
