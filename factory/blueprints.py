"""Grounded feature-development blueprints and mutation specs for pallets/click."""

from __future__ import annotations

from .llm_client import LLMConfig, query_llm_json
from .models import FeatureBlueprint, FileEdit, MutationSpec, RepoProfile


def _task_01_option_constraints(profile: RepoProfile) -> FeatureBlueprint:
    regression_files = [
        "tests/test_options.py",
        "tests/test_basic.py",
        "tests/test_defaults.py",
        "tests/test_parser.py",
    ]
    instruction = """# Feature Request: Declarative Option Mutual-Exclusion & Co-Requirement Constraints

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
"""

    edits = [
        FileEdit(
            rel_path="src/click/types.py",
            anchor="""class OptionHelpExtra(t.TypedDict, total=False):
    envvars: tuple[str, ...]
    default: str
    range: str
    required: str""",
            replacement="""class OptionHelpExtra(t.TypedDict, total=False):
    envvars: tuple[str, ...]
    default: str
    range: str
    required: str
    conflicts_with: tuple[str, ...]
    requires: tuple[str, ...]""",
            description="Extend OptionHelpExtra TypedDict with constraint keys.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        ctx.args = args
        ctx._opt_prefixes.update(parser._opt_prefixes)
        return args""",
            replacement="""        if not ctx.resilient_parsing:
            self._validate_option_constraints(ctx)

        ctx.args = args
        ctx._opt_prefixes.update(parser._opt_prefixes)
        return args

    def _validate_option_constraints(self, ctx: Context) -> None:
        active_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT}
        params_by_name = {
            param.name: param for param in self.get_params(ctx) if param.name
        }

        for param in self.get_params(ctx):
            if not isinstance(param, Option) or not param.name:
                continue
            if not param.conflicts_with and not param.requires:
                continue
            if ctx.get_parameter_source(param.name) not in active_sources:
                continue

            hint = param.get_error_hint(ctx)
            for target in param.conflicts_with:
                if ctx.get_parameter_source(target) in active_sources:
                    target_param = params_by_name.get(target)
                    target_hint = (
                        target_param.get_error_hint(ctx)
                        if target_param is not None
                        else repr(target)
                    )
                    raise UsageError(
                        _("{opt} is mutually exclusive with {other}.").format(
                            opt=hint, other=target_hint
                        ),
                        ctx=ctx,
                    )

            for req in param.requires:
                if ctx.get_parameter_source(req) not in active_sources:
                    req_param = params_by_name.get(req)
                    req_hint = (
                        req_param.get_error_hint(ctx)
                        if req_param is not None
                        else repr(req)
                    )
                    raise UsageError(
                        _("{opt} requires {other}.").format(opt=hint, other=req_hint),
                        ctx=ctx,
                    )""",
            description="Validate conflicts_with and requires constraints in Command.parse_args.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    show_choices: bool
    show_envvar: bool

    def __init__(
        self,
        param_decls: cabc.Sequence[str] | None = None,
        show_default: bool | str | None = None,
        prompt: bool | str = False,
        confirmation_prompt: bool | str = False,
        prompt_required: bool = True,
        hide_input: bool = False,
        is_flag: bool | None = None,
        flag_value: t.Any = UNSET,
        multiple: bool = False,
        count: bool = False,
        allow_from_autoenv: bool = True,
        type: types.ParamType[t.Any] | t.Any | None = None,
        help: str | None = None,
        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        **attrs: t.Any,
    ) -> None:""",
            replacement="""    show_choices: bool
    show_envvar: bool
    conflicts_with: tuple[str, ...]
    requires: tuple[str, ...]

    def __init__(
        self,
        param_decls: cabc.Sequence[str] | None = None,
        show_default: bool | str | None = None,
        prompt: bool | str = False,
        confirmation_prompt: bool | str = False,
        prompt_required: bool = True,
        hide_input: bool = False,
        is_flag: bool | None = None,
        flag_value: t.Any = UNSET,
        multiple: bool = False,
        count: bool = False,
        allow_from_autoenv: bool = True,
        type: types.ParamType[t.Any] | t.Any | None = None,
        help: str | None = None,
        hidden: bool = False,
        show_choices: bool = True,
        show_envvar: bool = False,
        deprecated: bool | str = False,
        conflicts_with: cabc.Sequence[str] | None = None,
        requires: cabc.Sequence[str] | None = None,
        **attrs: t.Any,
    ) -> None:""",
            description="Add conflicts_with and requires arguments to Option.__init__.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self.allow_from_autoenv = allow_from_autoenv
        self.show_default = show_default
        self.show_choices = show_choices
        self.show_envvar = show_envvar

        # Phase 5: validate. Raises on illegal kwarg combinations.
        self._validate(prompt, deprecated)""",
            replacement="""        self.allow_from_autoenv = allow_from_autoenv
        self.show_default = show_default
        self.show_choices = show_choices
        self.show_envvar = show_envvar
        self.conflicts_with = tuple(conflicts_with) if conflicts_with else ()
        self.requires = tuple(requires) if requires else ()

        # Phase 5: validate. Raises on illegal kwarg combinations.
        self._validate(prompt, deprecated)""",
            description="Store normalized conflicts_with and requires tuples on Option.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if self.count:
            if self.multiple:
                raise TypeError("'count' is not valid with 'multiple'.")
            if self.is_flag:
                raise TypeError("'count' is not valid with 'is_flag'.")""",
            replacement="""        if self.count:
            if self.multiple:
                raise TypeError("'count' is not valid with 'multiple'.")
            if self.is_flag:
                raise TypeError("'count' is not valid with 'is_flag'.")
        if self.name:
            if self.name in self.conflicts_with:
                raise ValueError(
                    f"Option {self.name!r} cannot conflict with itself."
                )
            if self.name in self.requires:
                raise ValueError(
                    f"Option {self.name!r} cannot require itself."
                )
        overlap = set(self.conflicts_with) & set(self.requires)
        if overlap:
            raise ValueError(
                f"Option {self.name!r} cannot both conflict with and require {sorted(overlap)}."
            )""",
            description="Validate self-referential and contradictory option constraints.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if "range" in extra:
            extra_items.append(extra["range"])
        if "required" in extra:
            extra_items.append(_(extra["required"]))""",
            replacement="""        if "range" in extra:
            extra_items.append(extra["range"])
        if "conflicts_with" in extra:
            extra_items.append(
                _("conflicts with: {opts}").format(
                    opts=", ".join(extra["conflicts_with"])
                )
            )
        if "requires" in extra:
            extra_items.append(
                _("requires: {opts}").format(opts=", ".join(extra["requires"]))
            )
        if "required" in extra:
            extra_items.append(_(extra["required"]))""",
            description="Display conflicts_with and requires in Option.get_help_record.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if self.required:
            extra["required"] = "required"

        return extra""",
            replacement="""        if self.conflicts_with or self.requires:
            by_name = {p.name: p for p in ctx.command.get_params(ctx) if p.name}
            if self.conflicts_with:
                extra["conflicts_with"] = tuple(
                    by_name[n].opts[0] if n in by_name and by_name[n].opts else n
                    for n in self.conflicts_with
                )
            if self.requires:
                extra["requires"] = tuple(
                    by_name[n].opts[0] if n in by_name and by_name[n].opts else n
                    for n in self.requires
                )

        if self.required:
            extra["required"] = "required"

        return extra""",
            description="Populate conflicts_with and requires in Option.get_help_extra.",
        ),
    ]

    test_code = '''import pytest
import click


def test_conflicts_with_rejects_simultaneous_cli_options(runner):
    @click.command()
    @click.option("--as-json", "fmt_json", is_flag=True, conflicts_with=["fmt_yaml"])
    @click.option("--as-yaml", "fmt_yaml", is_flag=True)
    def export(fmt_json, fmt_yaml):
        click.echo(f"{fmt_json}:{fmt_yaml}")

    ok = runner.invoke(export, ["--as-json"])
    assert ok.exit_code == 0
    assert ok.output.strip() == "True:False"

    bad = runner.invoke(export, ["--as-json", "--as-yaml"])
    assert bad.exit_code == 2
    assert "mutually exclusive" in bad.output
    assert "--as-json" in bad.output
    assert "--as-yaml" in bad.output


def test_conflicts_with_ignores_default_values(runner):
    @click.command()
    @click.option("--format", "fmt", default="text", conflicts_with=["raw"])
    @click.option("--raw", is_flag=True)
    def cmd(fmt, raw):
        click.echo(f"{fmt}:{raw}")

    res = runner.invoke(cmd, ["--raw"])
    assert res.exit_code == 0
    assert res.output.strip() == "text:True"


def test_conflicts_with_detects_envvar_source(runner, monkeypatch):
    @click.command()
    @click.option("--token", envvar="API_TOKEN", conflicts_with=["anonymous"])
    @click.option("--anonymous", is_flag=True)
    def auth(token, anonymous):
        click.echo(f"{token}:{anonymous}")

    monkeypatch.setenv("API_TOKEN", "abc")
    res = runner.invoke(auth, ["--anonymous"])
    assert res.exit_code == 2
    assert "mutually exclusive" in res.output


def test_requires_enforces_companion_option_and_ignores_default_map(runner):
    @click.command()
    @click.option("--ssl-cert", requires=["ssl_key"])
    @click.option("--ssl-key")
    def serve(ssl_cert, ssl_key):
        click.echo(f"{ssl_cert}:{ssl_key}")

    missing = runner.invoke(serve, ["--ssl-cert", "cert.pem"])
    assert missing.exit_code == 2
    assert "requires" in missing.output
    assert "--ssl-key" in missing.output

    from_default_map = runner.invoke(
        serve,
        ["--ssl-cert", "cert.pem"],
        default_map={"ssl_key": "map.key"},
    )
    assert from_default_map.exit_code == 2

    ok = runner.invoke(serve, ["--ssl-cert", "cert.pem", "--ssl-key", "priv.key"])
    assert ok.exit_code == 0
    assert ok.output.strip() == "cert.pem:priv.key"


def test_requires_satisfied_by_envvar(runner, monkeypatch):
    @click.command()
    @click.option("--ssl-cert", requires=["ssl_key"])
    @click.option("--ssl-key", envvar="SSL_KEY_PATH")
    def serve(ssl_cert, ssl_key):
        click.echo(f"{ssl_cert}:{ssl_key}")

    monkeypatch.setenv("SSL_KEY_PATH", "/etc/ssl/key.pem")
    res = runner.invoke(serve, ["--ssl-cert", "/etc/ssl/cert.pem"])
    assert res.exit_code == 0
    assert res.output.strip() == "/etc/ssl/cert.pem:/etc/ssl/key.pem"


def test_invalid_option_constraint_definitions_raise_value_error():
    with pytest.raises(ValueError, match="conflict with itself"):
        click.Option(["--mode"], conflicts_with=["mode"])

    with pytest.raises(ValueError, match="require itself"):
        click.Option(["--mode"], requires=["mode"])

    with pytest.raises(ValueError, match="cannot both conflict with and require"):
        click.Option(["--mode"], conflicts_with=["other"], requires=["other"])


def test_help_output_displays_conflicts_and_requires(runner):
    @click.command()
    @click.option("--json", "use_json", is_flag=True, conflicts_with=["use_yaml"], help="JSON output.")
    @click.option("--yaml", "use_yaml", is_flag=True, requires=["schema"], help="YAML output.")
    @click.option("--schema", help="Schema path.")
    def cli(use_json, use_yaml, schema):
        pass

    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "conflicts with: --yaml" in res.output
    assert "requires: --schema" in res.output
'''

    fail_to_pass = [
        f"tests/{name}"
        for name in [
            "test_feature_option_constraints.py::test_conflicts_with_rejects_simultaneous_cli_options",
            "test_feature_option_constraints.py::test_conflicts_with_ignores_default_values",
            "test_feature_option_constraints.py::test_conflicts_with_detects_envvar_source",
            "test_feature_option_constraints.py::test_requires_enforces_companion_option_and_ignores_default_map",
            "test_feature_option_constraints.py::test_requires_satisfied_by_envvar",
            "test_feature_option_constraints.py::test_invalid_option_constraint_definitions_raise_value_error",
            "test_feature_option_constraints.py::test_help_output_displays_conflicts_and_requires",
        ]
    ]

    mutations = [
        MutationSpec(
            mutation_id="mut_treat_default_as_active",
            description="Treats DEFAULT source as active, causing false-positive mutual exclusion.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="        active_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT}",
                    replacement="        active_sources = {ParameterSource.COMMANDLINE, ParameterSource.ENVIRONMENT, ParameterSource.DEFAULT}",
                    description="Buggy inclusion of DEFAULT in active_sources.",
                )
            ],
        ),
        MutationSpec(
            mutation_id="mut_skip_requires_validation",
            description="Omits the requires constraint loop in _validate_option_constraints.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="""            for req in param.requires:
                if ctx.get_parameter_source(req) not in active_sources:""",
                    replacement="""            for req in ():
                if ctx.get_parameter_source(req) not in active_sources:""",
                    description="Disable requires validation loop.",
                )
            ],
        ),
    ]

    return FeatureBlueprint(
        task_id="click-option-constraints",
        title="Declarative Option Mutual-Exclusion & Co-Requirement Constraints",
        subsystem="option-constraint-engine",
        variation_axis="Cross-parameter CLI/envvar validation via ParameterSource",
        difficulty="medium",
        target_files=["src/click/core.py", "src/click/types.py"],
        tags=["python", "click", "cli", "validation", "options"],
        instruction_md=instruction,
        edits=edits,
        test_filename="test_feature_option_constraints.py",
        test_code=test_code,
        fail_to_pass_tests=fail_to_pass,
        regression_test_files=regression_files,
        mutations=mutations,
    )


def _task_02_command_aliases(profile: RepoProfile) -> FeatureBlueprint:
    regression_files = [
        "tests/test_commands.py",
        "tests/test_command_decorators.py",
        "tests/test_formatting.py",
        "tests/test_chain.py",
    ]
    instruction = """# Feature Request: First-Class Subcommand Aliases on `Group`

## Overview
Add built-in support for subcommand aliases on `click.Command` and `click.Group` so users can register short or alternative command names (e.g., `rm` / `del` for `delete`) with collision checking, transparent resolution, and clean help formatting.

## Functional Requirements
1. **`Command.aliases` Attribute**:
   - Accept `aliases: Sequence[str] | None = None` on `click.Command.__init__`.
   - Store deduplicated aliases as `self.aliases: tuple[str, ...]` preserving declaration order.

2. **Registration & Collision Detection (`Group.add_command` & `Group.__init__`)**:
   - Initialize `self._aliases: dict[str, str] = {}` (alias -> canonical command name) and `self._command_aliases: dict[str, tuple[str, ...]] = {}` (canonical command name -> tuple of aliases) on `click.Group`.
   - Extend `Group.add_command(self, cmd: Command, name: str | None = None, aliases: Sequence[str] | None = None) -> None` to combine `cmd.aliases` with any `aliases` argument (deduplicated, preserving order).
   - Register aliases for commands passed via `Group(commands=...)` as well.
   - Collision rules:
     - Raise `ValueError` if an alias equals the command's own canonical `name`.
     - Raise `ValueError` if an alias conflicts with an existing registered command name (other than itself) or another command's alias.
     - Raise `ValueError` if a newly added command's canonical `name` collides with an already-registered alias of another command.
   - When re-registering/replacing the same canonical command name, clean up any stale aliases previously attached to that canonical name first.

3. **Resolution & Execution (`Group.get_command` & `Group.resolve_command`)**:
   - `Group.get_command(ctx, cmd_name)` must look up `self.commands` first, then resolve `self._aliases.get(cmd_name)` to return the target `Command`.
   - `Group.resolve_command(ctx, args)` must return the **canonical** command name (`self._aliases.get(cmd_name, cmd_name)`) as the first tuple element so `ctx.invoked_subcommand`, `ctx.info_name`, and `default_map` lookups behave consistently regardless of which alias was invoked.
   - `Group.list_commands(ctx)` must continue returning only canonical command names (no duplicate entries for aliases).

4. **Help Formatting (`Group.format_commands`)**:
   - When a subcommand has aliases registered in `self._command_aliases`, render them next to the canonical name in the help table: e.g. `delete (rm, del)`.
   - Ensure column alignment (`limit` width calculation) accounts for the formatted label length.

## Constraints
- Existing `Group`, `Command`, chained group, and help formatting tests must continue to pass.
"""

    edits = [
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
            replacement="""    no_args_is_help: bool
    hidden: bool
    deprecated: bool | str
    aliases: tuple[str, ...]

    def __init__(
        self,
        name: str | None,
        context_settings: cabc.MutableMapping[str, t.Any] | None = None,
        callback: t.Callable[..., t.Any] | None = None,
        params: list[Parameter] | None = None,
        help: str | None = None,
        epilog: str | None = None,
        short_help: str | None = None,
        options_metavar: str | None = "[OPTIONS]",
        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:""",
            description="Add aliases parameter to Command.__init__.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated""",
            replacement="""        self.no_args_is_help = no_args_is_help
        self.hidden = hidden
        self.deprecated = deprecated
        self.aliases = tuple(dict.fromkeys(aliases)) if aliases else ()""",
            description="Store deduplicated aliases tuple on Command.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        #: The registered subcommands by their exported names.
        self.commands = commands""",
            replacement="""        #: The registered subcommands by their exported names.
        self.commands = {}
        self._aliases: dict[str, str] = {}
        self._command_aliases: dict[str, tuple[str, ...]] = {}
        for cmd_name, cmd_obj in commands.items():
            self.add_command(cmd_obj, name=cmd_name)""",
            description="Track alias mappings on Group and register initial commands.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    def add_command(self, cmd: Command, name: str | None = None) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd""",
            replacement="""    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] | None = None,
    ) -> None:
        \"\"\"Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        \"\"\"
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)

        existing_alias_owner = self._aliases.get(name)
        if existing_alias_owner is not None and existing_alias_owner != name:
            raise ValueError(
                f"Command name {name!r} conflicts with an alias for {existing_alias_owner!r}."
            )

        effective_aliases = tuple(
            dict.fromkeys([*getattr(cmd, "aliases", ()), *(aliases or ())])
        )
        for alias in effective_aliases:
            if alias == name:
                raise ValueError(
                    f"Alias {alias!r} cannot match canonical command name {name!r}."
                )
            if alias in self.commands:
                raise ValueError(
                    f"Alias {alias!r} conflicts with existing command {alias!r}."
                )
            owner = self._aliases.get(alias)
            if owner is not None and owner != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {owner!r}."
                )

        # Remove stale aliases if replacing an existing command of the same name.
        for old_alias in self._command_aliases.pop(name, ()):
            self._aliases.pop(old_alias, None)

        self.commands[name] = cmd
        if effective_aliases:
            self._command_aliases[name] = effective_aliases
            for alias in effective_aliases:
                self._aliases[alias] = name""",
            description="Register and validate subcommand aliases in Group.add_command.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        return self.commands.get(cmd_name)""",
            replacement="""    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        \"\"\"Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        \"\"\"
        cmd = self.commands.get(cmd_name)
        if cmd is None:
            canonical = self._aliases.get(cmd_name)
            if canonical is not None:
                cmd = self.commands.get(canonical)
        return cmd""",
            description="Resolve subcommand aliases in Group.get_command.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""            commands.append((subcommand, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for subcommand, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((subcommand, help))""",
            replacement="""            aliases = self._command_aliases.get(subcommand, ())
            label = f"{subcommand} ({', '.join(aliases)})" if aliases else subcommand
            commands.append((label, cmd))

        # allow for 3 times the default spacing
        if len(commands):
            limit = formatter.width - 6 - max(len(cmd[0]) for cmd in commands)

            rows = []
            for label, cmd in commands:
                help = cmd.get_short_help_str(limit)
                rows.append((label, help))""",
            description="Display aliases alongside canonical subcommand names in Group.format_commands.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
        return cmd_name if cmd else None, cmd, args[1:]""",
            replacement="""        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            possibilities = [*self.commands, *self._aliases]
            raise NoSuchCommand(cmd_name, possibilities=possibilities, ctx=ctx)
        canonical_name = self._aliases.get(cmd_name, cmd_name) if cmd else None
        return canonical_name, cmd, args[1:]""",
            description="Return canonical command name and include aliases in NoSuchCommand suggestions.",
        ),
    ]

    test_code = '''import pytest
import click


def test_command_alias_invocation_and_canonical_context(runner):
    seen = {}

    @click.group()
    @click.pass_context
    def cli(ctx):
        seen["invoked_subcommand"] = ctx.invoked_subcommand

    @cli.command(aliases=["rm", "del"])
    @click.argument("item")
    @click.pass_context
    def delete(ctx, item):
        seen["info_name"] = ctx.info_name
        click.echo(f"deleted:{item}")

    res = runner.invoke(cli, ["rm", "widget"])
    assert res.exit_code == 0
    assert res.output.strip() == "deleted:widget"
    assert seen["invoked_subcommand"] == "delete"
    assert seen["info_name"] == "delete"

    res2 = runner.invoke(cli, ["del", "gadget"])
    assert res2.exit_code == 0
    assert res2.output.strip() == "deleted:gadget"


def test_add_command_accepts_explicit_aliases_and_preserves_default_map(runner):
    @click.command()
    @click.option("--force", is_flag=True)
    def deploy(force):
        click.echo(f"force={force}")

    @click.group()
    def cli():
        pass

    cli.add_command(deploy, aliases=["ship", "push"])
    res = runner.invoke(cli, ["ship"], default_map={"deploy": {"force": True}})
    assert res.exit_code == 0
    assert res.output.strip() == "force=True"


def test_alias_collision_raises_value_error():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["ls"])
    def list_items():
        pass

    with pytest.raises(ValueError, match="already registered"):
        cli.add_command(click.Command("other"), aliases=["ls"])

    with pytest.raises(ValueError, match="conflicts with"):
        cli.add_command(click.Command("other"), aliases=["list-items"])

    with pytest.raises(ValueError, match="conflicts with an alias"):
        cli.add_command(click.Command("ls"))

    with pytest.raises(ValueError, match="cannot match canonical"):
        cli.add_command(click.Command("sync"), aliases=["sync"])


def test_help_formatting_shows_aliases_without_duplicate_list_commands(runner):
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["st", "info"])
    def status():
        """Show service status."""

    with click.Context(cli) as ctx:
        assert cli.list_commands(ctx) == ["status"]

    res = runner.invoke(cli, ["--help"])
    assert res.exit_code == 0
    assert "status (st, info)" in res.output
    assert "Show service status." in res.output


def test_token_normalize_func_works_with_aliases(runner):
    @click.group(context_settings={"token_normalize_func": str.lower})
    def cli():
        pass

    @cli.command(aliases=["co"])
    def checkout():
        click.echo("checked out")

    res = runner.invoke(cli, ["CO"])
    assert res.exit_code == 0
    assert res.output.strip() == "checked out"


def test_chained_group_supports_aliases(runner):
    @click.group(chain=True)
    def cli():
        pass

    @cli.command(aliases=["b"])
    def build():
        click.echo("build")

    @cli.command(aliases=["t"])
    def test():
        click.echo("test")

    res = runner.invoke(cli, ["b", "t"])
    assert res.exit_code == 0
    assert res.output.splitlines() == ["build", "test"]
'''

    fail_to_pass = [
        f"tests/{name}"
        for name in [
            "test_feature_command_aliases.py::test_command_alias_invocation_and_canonical_context",
            "test_feature_command_aliases.py::test_add_command_accepts_explicit_aliases_and_preserves_default_map",
            "test_feature_command_aliases.py::test_alias_collision_raises_value_error",
            "test_feature_command_aliases.py::test_help_formatting_shows_aliases_without_duplicate_list_commands",
            "test_feature_command_aliases.py::test_token_normalize_func_works_with_aliases",
            "test_feature_command_aliases.py::test_chained_group_supports_aliases",
        ]
    ]

    mutations = [
        MutationSpec(
            mutation_id="mut_skip_alias_collision",
            description="Skips alias collision validation in Group.add_command.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="""            owner = self._aliases.get(alias)
            if owner is not None and owner != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {owner!r}."
                )""",
                    replacement="""            owner = self._aliases.get(alias)
            if False and owner is not None and owner != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {owner!r}."
                )""",
                    description="Disable duplicate alias collision check.",
                )
            ],
        ),
        MutationSpec(
            mutation_id="mut_omit_aliases_from_help",
            description="Omits registered aliases from Group.format_commands help output.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="            label = f\"{subcommand} ({', '.join(aliases)})\" if aliases else subcommand",
                    replacement="            label = subcommand",
                    description="Do not format aliases in help output.",
                )
            ],
        ),
    ]

    return FeatureBlueprint(
        task_id="click-command-aliases",
        title="First-Class Subcommand Aliases & Collision Guard",
        subsystem="group-routing-and-help",
        variation_axis="Subcommand dispatch, alias collision guards, and help formatting",
        difficulty="medium",
        target_files=["src/click/core.py"],
        tags=["python", "click", "group", "aliases", "routing"],
        instruction_md=instruction,
        edits=edits,
        test_filename="test_feature_command_aliases.py",
        test_code=test_code,
        fail_to_pass_tests=fail_to_pass,
        regression_test_files=regression_files,
        mutations=mutations,
    )


def _task_03_secret_redaction(profile: RepoProfile) -> FeatureBlueprint:
    regression_files = [
        "tests/test_context.py",
        "tests/test_types.py",
        "tests/test_options.py",
        "tests/test_arguments.py",
    ]
    instruction = """# Feature Request: Sensitive Parameter Redaction (`secret=True`)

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
"""

    edits = [
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self._close_callbacks = []
        self._depth = 0
        self._parameter_source = {}""",
            replacement="""        self._close_callbacks = []
        self._depth = 0
        self._parameter_source = {}
        self._secret_raw_values: dict[str, t.Any] = {}""",
            description="Track raw secret inputs per context for BadParameter redaction.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    def to_info_dict(self) -> dict[str, t.Any]:
        \"\"\"Gather information that could be useful for a tool generating""",
            replacement="""    def get_redacted_params(self) -> dict[str, t.Any]:
        \"\"\"Return a copy of :attr:`params` with ``secret=True`` values masked.\"\"\"
        redacted = dict(self.params)
        secret_names = {
            param.name
            for param in self.command.get_params(self)
            if param.name and getattr(param, "secret", False)
        }
        for name in secret_names:
            if name not in redacted:
                continue
            val = redacted[name]
            if val is None or val is UNSET:
                redacted[name] = None
            elif isinstance(val, tuple):
                redacted[name] = tuple("***" for _ in val)
            elif isinstance(val, list):
                redacted[name] = ["***" for _ in val]
            else:
                redacted[name] = "***"
        return redacted

    def to_info_dict(self) -> dict[str, t.Any]:
        \"\"\"Gather information that could be useful for a tool generating""",
            description="Add Context.get_redacted_params() method.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        deprecated: bool | str = False,
        help: str | None = None,
    ) -> None:""",
            replacement="""        deprecated: bool | str = False,
        help: str | None = None,
        secret: bool = False,
    ) -> None:""",
            description="Add secret parameter to Parameter.__init__.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self._custom_shell_complete = shell_complete
        self.deprecated = deprecated""",
            replacement="""        self._custom_shell_complete = shell_complete
        self.deprecated = deprecated
        self.secret = secret""",
            description="Store self.secret on Parameter.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""            # Process the value through the parameter's type.
            try:
                value = self.process_value(ctx, value)
            except Exception:
                if not ctx.resilient_parsing:
                    raise""",
            replacement="""            if self.secret and self.name and value not in (None, UNSET):
                ctx._secret_raw_values[self.name] = value

            # Process the value through the parameter's type.
            try:
                value = self.process_value(ctx, value)
            except BadParameter as exc:
                if not ctx.resilient_parsing:
                    if self.secret and not isinstance(exc, MissingParameter):
                        exc.message = _redact_secret_message(exc.message, value)
                    raise
                value = UNSET
            except Exception:
                if not ctx.resilient_parsing:
                    raise""",
            description="Redact raw secret tokens in BadParameter messages during parsing.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""            if default_string:
                extra["default"] = default_string""",
            replacement="""            if default_string:
                extra["default"] = "***" if self.secret else default_string""",
            description="Mask default value in Option.get_help_extra when secret=True.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""def _echo_aborted() -> None:""",
            replacement="""def _redact_secret_message(message: str, raw_value: t.Any) -> str:
    \"\"\"Replace occurrences of raw secret tokens in an error message with '***'.\"\"\"
    tokens: list[str] = []
    if isinstance(raw_value, (list, tuple)):
        tokens.extend(str(item) for item in raw_value if item not in (None, UNSET))
    elif raw_value not in (None, UNSET):
        tokens.append(str(raw_value))

    redacted = message
    for tok in sorted(set(tokens), key=len, reverse=True):
        if not tok:
            continue
        redacted = redacted.replace(repr(tok), "'***'")
        redacted = redacted.replace(tok, "***")
    return redacted


def _echo_aborted() -> None:""",
            description="Add _redact_secret_message helper in core.py.",
        ),
        FileEdit(
            rel_path="src/click/exceptions.py",
            anchor="""    def format_message(self) -> str:
        if self.param_hint is not None:
            param_hint = self.param_hint
        elif self.param is not None:
            param_hint = self.param.get_error_hint(self.ctx)
        else:
            return _("Invalid value: {message}").format(message=self.message)

        return _("Invalid value for {param_hint}: {message}").format(
            param_hint=_join_param_hints(param_hint), message=self.message
        )""",
            replacement="""    def format_message(self) -> str:
        message = self.message
        if (
            self.param is not None
            and getattr(self.param, "secret", False)
            and not isinstance(self, MissingParameter)
            and self.ctx is not None
            and self.param.name
        ):
            raw_vals = getattr(self.ctx, "_secret_raw_values", {})
            if self.param.name in raw_vals:
                from .core import _redact_secret_message

                message = _redact_secret_message(message, raw_vals[self.param.name])

        if self.param_hint is not None:
            param_hint = self.param_hint
        elif self.param is not None:
            param_hint = self.param.get_error_hint(self.ctx)
        else:
            return _("Invalid value: {message}").format(message=message)

        return _("Invalid value for {param_hint}: {message}").format(
            param_hint=_join_param_hints(param_hint), message=message
        )""",
            description="Ensure BadParameter.format_message also redacts secret raw values.",
        ),
    ]

    test_code = '''import click


def test_get_redacted_params_masks_secrets_and_preserves_callback_values(runner):
    captured = {}

    @click.command()
    @click.option("--api-key", secret=True)
    @click.option("--tag", multiple=True, secret=True)
    @click.option("--optional-secret", secret=True, default=None)
    @click.option("--region", default="us-east-1")
    @click.pass_context
    def deploy(ctx, api_key, tag, optional_secret, region):
        captured["raw"] = dict(ctx.params)
        captured["redacted"] = ctx.get_redacted_params()

    res = runner.invoke(
        deploy,
        ["--api-key", "sk-live-998877", "--tag", "secret1", "--tag", "secret2"],
    )
    assert res.exit_code == 0
    assert captured["raw"]["api_key"] == "sk-live-998877"
    assert captured["raw"]["tag"] == ("secret1", "secret2")
    assert captured["redacted"] == {
        "api_key": "***",
        "tag": ("***", "***"),
        "optional_secret": None,
        "region": "us-east-1",
    }


def test_secret_type_conversion_error_redacts_input(runner):
    @click.command()
    @click.option("--pin", type=int, secret=True)
    def unlock(pin):
        click.echo(pin)

    res = runner.invoke(unlock, ["--pin", "hunter2-bad"])
    assert res.exit_code == 2
    assert "hunter2-bad" not in res.output
    assert "***" in res.output
    assert "is not a valid integer" in res.output


def test_secret_choice_and_callback_errors_redact_secret_value(runner):
    def check_token(ctx, param, value):
        if value and len(value) < 20:
            raise click.BadParameter(f"Token {value!r} is too short.", ctx=ctx, param=param)
        return value

    @click.command()
    @click.option("--env", type=click.Choice(["dev", "prod"]), secret=True)
    @click.option("--token", secret=True, callback=check_token)
    def run(env, token):
        pass

    res1 = runner.invoke(run, ["--env", "staging-secret-99"])
    assert res1.exit_code == 2
    assert "staging-secret-99" not in res1.output
    assert "'***'" in res1.output

    res2 = runner.invoke(run, ["--token", "my-short-secret"])
    assert res2.exit_code == 2
    assert "my-short-secret" not in res2.output
    assert "'***'" in res2.output


def test_secret_argument_is_redacted(runner):
    captured = {}

    @click.command()
    @click.argument("passphrase", secret=True)
    @click.pass_context
    def login(ctx, passphrase):
        captured["redacted"] = ctx.get_redacted_params()

    res = runner.invoke(login, ["top-secret-phrase"])
    assert res.exit_code == 0
    assert captured["redacted"]["passphrase"] == "***"


def test_secret_option_masks_default_in_help(runner):
    @click.command()
    @click.option("--api-key", default="super-secret-default", show_default=True, secret=True)
    @click.option("--user", default="alice", show_default=True)
    def cmd(api_key, user):
        pass

    res = runner.invoke(cmd, ["--help"])
    assert res.exit_code == 0
    assert "super-secret-default" not in res.output
    assert "[default: ***]" in res.output
    assert "[default: alice]" in res.output
'''

    fail_to_pass = [
        f"tests/{name}"
        for name in [
            "test_feature_secret_redaction.py::test_get_redacted_params_masks_secrets_and_preserves_callback_values",
            "test_feature_secret_redaction.py::test_secret_type_conversion_error_redacts_input",
            "test_feature_secret_redaction.py::test_secret_choice_and_callback_errors_redact_secret_value",
            "test_feature_secret_redaction.py::test_secret_argument_is_redacted",
            "test_feature_secret_redaction.py::test_secret_option_masks_default_in_help",
        ]
    ]

    mutations = [
        MutationSpec(
            mutation_id="mut_disable_error_redaction",
            description="Skips redacting secret values inside BadParameter exceptions.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="                    if self.secret and not isinstance(exc, MissingParameter):",
                    replacement="                    if False and self.secret and not isinstance(exc, MissingParameter):",
                    description="Disable BadParameter message redaction.",
                ),
                FileEdit(
                    rel_path="src/click/exceptions.py",
                    anchor="            and getattr(self.param, \"secret\", False)",
                    replacement="            and False and getattr(self.param, \"secret\", False)",
                    description="Disable BadParameter.format_message redaction.",
                ),
            ],
        ),
        MutationSpec(
            mutation_id="mut_leak_help_default",
            description="Prints plaintext default value even when secret=True.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor='                extra["default"] = "***" if self.secret else default_string',
                    replacement='                extra["default"] = default_string',
                    description="Leak plaintext default in Option.get_help_extra.",
                )
            ],
        ),
    ]

    return FeatureBlueprint(
        task_id="click-secret-redaction",
        title="Sensitive Parameter Redaction across Errors, Context & Help",
        subsystem="security-and-redaction",
        variation_axis="PII/secret masking across Context snapshots, BadParameter errors, and help defaults",
        difficulty="medium",
        target_files=["src/click/core.py", "src/click/exceptions.py"],
        tags=["python", "click", "security", "redaction", "pii"],
        instruction_md=instruction,
        edits=edits,
        test_filename="test_feature_secret_redaction.py",
        test_code=test_code,
        fail_to_pass_tests=fail_to_pass,
        regression_test_files=regression_files,
        mutations=mutations,
    )


def _task_04_help_json_schema(profile: RepoProfile) -> FeatureBlueprint:
    regression_files = [
        "tests/test_info_dict.py",
        "tests/test_commands.py",
        "tests/test_options.py",
    ]
    instruction = """# Feature Request: Machine-Readable CLI Schema Export (`to_help_dict` & `--help-json`)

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
"""

    edits = [
        FileEdit(
            rel_path="src/click/core.py",
            anchor="_HELP_OPTION_STORAGE_NAME = \"_click_default_help\"",
            replacement="""_HELP_OPTION_STORAGE_NAME = "_click_default_help"
_HELP_JSON_OPTION_STORAGE_NAME = "_click_default_help_json"


def _json_safe_value(value: t.Any) -> t.Any:
    if value is UNSET or value is None:
        return None
    if isinstance(value, enum.Enum):
        return _json_safe_value(value.value)
    if callable(value):
        return "<dynamic>"
    if isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_safe_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): _json_safe_value(v) for k, v in value.items()}
    return str(value)""",
            description="Add JSON normalization helper and reserved storage name for --help-json.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    add_help_option: bool
    _help_option: Option | None
    no_args_is_help: bool""",
            replacement="""    add_help_option: bool
    _help_option: Option | None
    help_json_option: bool
    _help_json_option: Option | None
    no_args_is_help: bool""",
            description="Declare help_json_option attributes on Command.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
    ) -> None:""",
            replacement="""        add_help_option: bool = True,
        no_args_is_help: bool = False,
        hidden: bool = False,
        deprecated: bool | str = False,
        help_json_option: bool = False,
    ) -> None:""",
            description="Add help_json_option kwarg to Command.__init__.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self.add_help_option = add_help_option
        self._help_option = None""",
            replacement="""        self.add_help_option = add_help_option
        self._help_option = None
        self.help_json_option = help_json_option
        self._help_json_option = None""",
            description="Initialize help_json_option state on Command.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
        return {
            "name": self.name,
            "params": [param.to_info_dict() for param in self.get_params(ctx)],
            "help": self.help,
            "epilog": self.epilog,
            "short_help": self.short_help,
            "hidden": self.hidden,
            "deprecated": self.deprecated,
        }""",
            replacement="""    def to_info_dict(self, ctx: Context) -> dict[str, t.Any]:
        return {
            "name": self.name,
            "params": [param.to_info_dict() for param in self.get_params(ctx)],
            "help": self.help,
            "epilog": self.epilog,
            "short_help": self.short_help,
            "hidden": self.hidden,
            "deprecated": self.deprecated,
        }

    def to_help_dict(
        self, ctx: Context, include_hidden: bool = False
    ) -> dict[str, t.Any]:
        \"\"\"Return a JSON-serializable schema describing this command and its params.\"\"\"
        serialized_params: list[dict[str, t.Any]] = []
        for param in self.get_params(ctx):
            if param.name in {
                _HELP_OPTION_STORAGE_NAME,
                _HELP_JSON_OPTION_STORAGE_NAME,
            }:
                continue
            is_hidden = getattr(param, "hidden", False)
            if is_hidden and not include_hidden:
                continue
            raw_default = (
                param._resolve_lazy_default(param.default)
                if isinstance(param, Option)
                else param.default
            )
            envvar = param.envvar
            if isinstance(envvar, (list, tuple)):
                envvar_val: str | list[str] | None = [str(e) for e in envvar]
            elif envvar is not None:
                envvar_val = str(envvar)
            else:
                envvar_val = None

            serialized_params.append(
                {
                    "name": param.name,
                    "param_type": param.param_type_name,
                    "opts": list(param.opts),
                    "secondary_opts": list(param.secondary_opts),
                    "type": _json_safe_value(param.type.to_info_dict()),
                    "required": param.required,
                    "default": _json_safe_value(raw_default),
                    "multiple": param.multiple,
                    "nargs": param.nargs,
                    "is_flag": getattr(param, "is_flag", False),
                    "envvar": envvar_val,
                    "help": param.help,
                    "hidden": is_hidden,
                    "deprecated": param.deprecated,
                }
            )

        return {
            "schema_version": "1.0",
            "name": self.name,
            "command_path": ctx.command_path,
            "help": self.help,
            "epilog": self.epilog,
            "deprecated": self.deprecated,
            "hidden": self.hidden,
            "params": serialized_params,
        }""",
            description="Implement Command.to_help_dict JSON schema serializer.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    def get_params(self, ctx: Context) -> list[Parameter]:
        params = self.params
        help_option = self.get_help_option(ctx)

        if help_option is not None:
            params = [*params, help_option]""",
            replacement="""    def get_help_json_option(self, ctx: Context) -> Option | None:
        \"\"\"Return the eager ``--help-json`` option when ``help_json_option`` is enabled.\"\"\"
        if not self.help_json_option:
            return None
        for param in self.params:
            if "--help-json" in (*param.opts, *param.secondary_opts):
                return None
        if self._help_json_option is None:
            import json
            from .decorators import option

            def _show_help_json(ctx: Context, param: Parameter, value: bool) -> None:
                if value and not ctx.resilient_parsing:
                    echo(json.dumps(ctx.command.to_help_dict(ctx), indent=2), color=ctx.color)
                    ctx.exit()

            option(
                "--help-json",
                _HELP_JSON_OPTION_STORAGE_NAME,
                is_flag=True,
                expose_value=False,
                is_eager=True,
                help=_("Show machine-readable JSON help schema and exit."),
                callback=_show_help_json,
            )(self)
            self._help_json_option = self.params.pop()  # type: ignore[assignment]
        return self._help_json_option

    def get_params(self, ctx: Context) -> list[Parameter]:
        params = self.params
        help_json_opt = self.get_help_json_option(ctx)
        if help_json_opt is not None:
            params = [*params, help_json_opt]
        help_option = self.get_help_option(ctx)

        if help_option is not None:
            params = [*params, help_option]""",
            description="Register cached --help-json option in Command.get_params when enabled.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        info_dict.update(commands=commands, chain=self.chain)
        return info_dict""",
            replacement="""        info_dict.update(commands=commands, chain=self.chain)
        return info_dict

    def to_help_dict(
        self, ctx: Context, include_hidden: bool = False
    ) -> dict[str, t.Any]:
        help_dict = super().to_help_dict(ctx, include_hidden=include_hidden)
        commands: dict[str, t.Any] = {}
        for name in self.list_commands(ctx):
            command = self.get_command(ctx, name)
            if command is None:
                continue
            if command.hidden and not include_hidden:
                continue
            sub_ctx = ctx._make_sub_context(command)
            with sub_ctx.scope(cleanup=False):
                commands[name] = command.to_help_dict(sub_ctx, include_hidden=include_hidden)
        help_dict.update(chain=self.chain, commands=commands)
        return help_dict""",
            description="Implement recursive Group.to_help_dict with hidden filtering.",
        ),
    ]

    test_code = '''import enum
import json
import click


class Mode(enum.Enum):
    FAST = "fast"
    SAFE = "safe"


def test_help_json_flag_outputs_valid_json_tree_and_exits(runner):
    @click.group(help_json_option=True)
    @click.option("--verbose", is_flag=True, help="Verbose logging.")
    def cli(verbose):
        """Top-level service CLI."""

    @cli.command()
    @click.argument("target")
    @click.option("--workers", type=int, default=4, envvar=["APP_WORKERS", "WORKERS"])
    def build(target, workers):
        """Build a target."""

    res = runner.invoke(cli, ["--help-json"])
    assert res.exit_code == 0
    payload = json.loads(res.output)
    assert payload["schema_version"] == "1.0"
    assert payload["name"] == "cli"
    assert payload["chain"] is False
    assert [p["name"] for p in payload["params"]] == ["verbose"]
    assert "build" in payload["commands"]
    build_params = {p["name"]: p for p in payload["commands"]["build"]["params"]}
    assert build_params["target"]["param_type"] == "argument"
    assert build_params["workers"]["default"] == 4
    assert build_params["workers"]["envvar"] == ["APP_WORKERS", "WORKERS"]


def test_to_help_dict_filters_hidden_unless_requested():
    @click.group()
    def cli():
        pass

    @cli.command()
    @click.option("--secret-flag", is_flag=True, hidden=True)
    @click.option("--region", default="us-west")
    def deploy(secret_flag, region):
        pass

    @cli.command(hidden=True)
    def internal_debug():
        pass

    with click.Context(cli, info_name="cli") as ctx:
        public_schema = cli.to_help_dict(ctx)
        assert "internal-debug" not in public_schema["commands"]
        deploy_param_names = [p["name"] for p in public_schema["commands"]["deploy"]["params"]]
        assert deploy_param_names == ["region"]

        full_schema = cli.to_help_dict(ctx, include_hidden=True)
        assert "internal-debug" in full_schema["commands"]
        full_param_names = [p["name"] for p in full_schema["commands"]["deploy"]["params"]]
        assert full_param_names == ["secret_flag", "region"]


def test_to_help_dict_normalizes_enum_callable_and_unset_defaults():
    @click.command()
    @click.option("--mode", type=click.Choice(Mode), default=Mode.FAST)
    @click.option("--dynamic", default=lambda: "computed")
    @click.option("--unset-opt")
    def cmd(mode, dynamic, unset_opt):
        pass

    with click.Context(cmd, info_name="cmd") as ctx:
        dumped = json.dumps(cmd.to_help_dict(ctx))
        parsed = json.loads(dumped)
        by_name = {p["name"]: p for p in parsed["params"]}
        assert by_name["mode"]["default"] == "fast"
        assert by_name["dynamic"]["default"] == "<dynamic>"
        assert by_name["unset_opt"]["default"] is None


def test_help_json_disabled_by_default(runner):
    @click.command()
    def cmd():
        click.echo("ok")

    assert cmd.help_json_option is False
    res = runner.invoke(cmd, ["--help-json"])
    assert res.exit_code == 2
    assert "No such option '--help-json'" in res.output
'''

    fail_to_pass = [
        f"tests/{name}"
        for name in [
            "test_feature_help_json_schema.py::test_help_json_flag_outputs_valid_json_tree_and_exits",
            "test_feature_help_json_schema.py::test_to_help_dict_filters_hidden_unless_requested",
            "test_feature_help_json_schema.py::test_to_help_dict_normalizes_enum_callable_and_unset_defaults",
            "test_feature_help_json_schema.py::test_help_json_disabled_by_default",
        ]
    ]

    mutations = [
        MutationSpec(
            mutation_id="mut_leak_hidden_subcommands",
            description="Includes hidden subcommands in Group.to_help_dict even when include_hidden=False.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="            if command.hidden and not include_hidden:",
                    replacement="            if False and command.hidden and not include_hidden:",
                    description="Disable hidden command filtering.",
                )
            ],
        ),
        MutationSpec(
            mutation_id="mut_raw_callable_default",
            description="Passes raw callable/Enum defaults directly into to_help_dict, crashing json.dumps.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor='                    "default": _json_safe_value(raw_default),',
                    replacement='                    "default": raw_default,',
                    description="Skip _json_safe_value normalization.",
                )
            ],
        ),
    ]

    return FeatureBlueprint(
        task_id="click-help-json-schema",
        title="Machine-Readable CLI Schema Export (to_help_dict & --help-json)",
        subsystem="cli-introspection-and-serialization",
        variation_axis="Recursive JSON schema export, sentinel/callable normalization, and eager CLI flag",
        difficulty="medium",
        target_files=["src/click/core.py"],
        tags=["python", "click", "json", "introspection", "schema"],
        instruction_md=instruction,
        edits=edits,
        test_filename="test_feature_help_json_schema.py",
        test_code=test_code,
        fail_to_pass_tests=fail_to_pass,
        regression_test_files=regression_files,
        mutations=mutations,
    )


def _task_05_dotenv_context(profile: RepoProfile) -> FeatureBlueprint:
    regression_files = [
        "tests/test_context.py",
        "tests/test_defaults.py",
        "tests/test_utils/test__expand_args.py",
    ]
    instruction = """# Feature Request: Scoped `.env` File Parsing & Non-Mutating Context Precedence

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
     - Support single-quoted (`'...'`) and double-quoted (`"..."`, unescaping `\\n`, `\\t`, `\\"`, `\\\\`) values.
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
"""

    edits = [
        FileEdit(
            rel_path="src/click/utils.py",
            anchor="def __getattr__(name: str) -> object:",
            replacement="""def parse_dotenv(text: str) -> dict[str, str]:
    \"\"\"Parse ``.env`` text into a key/value dictionary without mutating ``os.environ``.\"\"\"
    parsed: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        if "=" not in line:
            continue
        key, raw_val = line.split("=", 1)
        key = key.strip()
        if not key:
            continue
        val = raw_val.strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            inner = val[1:-1]
            inner = (
                inner.replace("\\\\n", "\\n")
                .replace("\\\\t", "\\t")
                .replace('\\\\"', '"')
                .replace("\\\\\\\\", "\\\\")
            )
            val = inner
        elif len(val) >= 2 and val[0] == "'" and val[-1] == "'":
            val = val[1:-1]
        else:
            for idx, ch in enumerate(val):
                if ch == "#" and idx > 0 and val[idx - 1].isspace():
                    val = val[:idx].rstrip()
                    break
        parsed[key] = val
    return parsed


def load_dotenv(
    path: str | os.PathLike[str], *, strict: bool = False
) -> dict[str, str]:
    \"\"\"Read and parse a ``.env`` file into a dictionary.\"\"\"
    from .exceptions import FileError

    fs_path = os.fspath(path)
    try:
        with open(fs_path, encoding="utf-8") as f:
            return parse_dotenv(f.read())
    except OSError as exc:
        if strict:
            raise FileError(fs_path, hint=exc.strerror or str(exc)) from exc
        return {}


def __getattr__(name: str) -> object:""",
            description="Implement parse_dotenv and load_dotenv in click.utils.",
        ),
        FileEdit(
            rel_path="src/click/__init__.py",
            anchor="from .utils import open_file as open_file",
            replacement="""from .utils import load_dotenv as load_dotenv
from .utils import open_file as open_file
from .utils import parse_dotenv as parse_dotenv""",
            description="Export load_dotenv and parse_dotenv at top-level click package.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        color: bool | None = None,
        show_default: bool | None = None,
    ) -> None:""",
            replacement="""        color: bool | None = None,
        show_default: bool | None = None,
        env_file: str | os.PathLike[str] | cabc.Sequence[str | os.PathLike[str]] | None = None,
        env_file_strict: bool = False,
    ) -> None:""",
            description="Add env_file and env_file_strict kwargs to Context.__init__.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        self._param_default_explicit = {}
        self._exit_stack = ExitStack()""",
            replacement="""        self._param_default_explicit = {}
        self._exit_stack = ExitStack()
        self.env_file = env_file
        self.env_file_strict = env_file_strict
        self._env_file_vars: dict[str, str] = (
            dict(parent._env_file_vars) if parent is not None else {}
        )
        if env_file is not None:
            from .utils import load_dotenv

            paths = (
                [env_file]
                if isinstance(env_file, (str, os.PathLike))
                else list(env_file)
            )
            for p in paths:
                self._env_file_vars.update(load_dotenv(p, strict=env_file_strict))""",
            description="Load scoped _env_file_vars on Context without mutating os.environ.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""    @t.overload
    def lookup_default(
        self, name: str, call: t.Literal[True] = True
    ) -> t.Any | None: ...""",
            replacement="""    def get_envvar(self, name: str) -> str | None:
        \"\"\"Resolve an environment variable from ``os.environ`` then ``_env_file_vars``.\"\"\"
        rv = os.environ.get(name)
        if rv:
            return rv
        rv = self._env_file_vars.get(name)
        if rv:
            return rv
        return None

    @t.overload
    def lookup_default(
        self, name: str, call: t.Literal[True] = True
    ) -> t.Any | None: ...""",
            description="Add Context.get_envvar lookup with OS-first precedence.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if isinstance(self.envvar, str):
            rv = os.environ.get(self.envvar)

            if rv:
                return rv
        else:
            for envvar in self.envvar:
                rv = os.environ.get(envvar)""",
            replacement="""        if isinstance(self.envvar, str):
            rv = ctx.get_envvar(self.envvar)

            if rv:
                return rv
        else:
            for envvar in self.envvar:
                rv = ctx.get_envvar(envvar)""",
            description="Use ctx.get_envvar in Parameter.resolve_envvar_value.",
        ),
        FileEdit(
            rel_path="src/click/core.py",
            anchor="""        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
            envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
            rv = os.environ.get(envvar)

            if rv:
                return rv""",
            replacement="""        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
            envvar = f"{ctx.auto_envvar_prefix}_{self.name.upper()}"
            rv = ctx.get_envvar(envvar)

            if rv:
                return rv""",
            description="Use ctx.get_envvar for auto_envvar_prefix in Option.resolve_envvar_value.",
        ),
    ]

    test_code = r'''import os
import pytest
import click


def test_parse_dotenv_handles_comments_quotes_and_exports():
    content = r"""
    # Comment line
    PLAIN=hello
    export EXPORTED = world
    DOUBLE="line1\nline2"
    SINGLE='keep # literal'
    INLINE=8080 # server port
    EMPTY_LINE_BELOW=yes

    INVALID_LINE_NO_EQUALS
    """
    parsed = click.parse_dotenv(content)
    assert parsed == {
        "PLAIN": "hello",
        "EXPORTED": "world",
        "DOUBLE": "line1\nline2",
        "SINGLE": "keep # literal",
        "INLINE": "8080",
        "EMPTY_LINE_BELOW": "yes",
    }


def test_context_env_file_does_not_mutate_os_environ_and_respects_precedence(
    runner, tmp_path, monkeypatch
):
    env_path = tmp_path / ".env"
    env_path.write_text("APP_HOST=dotenv.local\nAPP_PORT=9000\n", encoding="utf-8")
    monkeypatch.delenv("APP_HOST", raising=False)
    monkeypatch.setenv("APP_PORT", "7000")

    sources = {}

    @click.command(context_settings={"env_file": env_path, "auto_envvar_prefix": "APP"})
    @click.option("--host", envvar="APP_HOST", default="default.local")
    @click.option("--port", type=int, default=8000)
    @click.pass_context
    def serve(ctx, host, port):
        sources["host"] = ctx.get_parameter_source("host")
        sources["port"] = ctx.get_parameter_source("port")
        click.echo(f"{host}:{port}")

    res = runner.invoke(serve, [])
    assert res.exit_code == 0
    assert res.output.strip() == "dotenv.local:7000"
    assert "APP_HOST" not in os.environ
    assert sources["host"] == click.ParameterSource.ENVIRONMENT
    assert sources["port"] == click.ParameterSource.ENVIRONMENT

    cli_override = runner.invoke(serve, ["--host", "cli.local"])
    assert cli_override.exit_code == 0
    assert cli_override.output.strip() == "cli.local:7000"


def test_env_file_beats_default_map_and_subcommands_inherit(runner, tmp_path):
    base_env = tmp_path / "base.env"
    local_env = tmp_path / "local.env"
    base_env.write_text("SVC_MODE=staging\nSVC_RETRIES=2\n", encoding="utf-8")
    local_env.write_text("SVC_MODE=production\n", encoding="utf-8")

    @click.group(context_settings={"env_file": [base_env, local_env], "auto_envvar_prefix": "SVC"})
    def cli():
        pass

    @cli.command()
    @click.option("--mode", envvar="SVC_MODE", default="dev")
    @click.option("--retries", envvar="SVC_RETRIES", type=int, default=1)
    def run(mode, retries):
        click.echo(f"{mode}:{retries}")

    res = runner.invoke(cli, ["run"], default_map={"run": {"mode": "from-map"}})
    assert res.exit_code == 0
    assert res.output.strip() == "production:2"


def test_env_file_strict_raises_file_error_when_missing(tmp_path):
    missing = tmp_path / "nonexistent.env"
    assert click.load_dotenv(missing, strict=False) == {}
    with pytest.raises(click.FileError):
        click.load_dotenv(missing, strict=True)

    @click.command(context_settings={"env_file": missing, "env_file_strict": True})
    def cmd():
        pass

    with pytest.raises(click.FileError):
        cmd.make_context("cmd", [])
'''

    fail_to_pass = [
        f"tests/{name}"
        for name in [
            "test_feature_dotenv_context.py::test_parse_dotenv_handles_comments_quotes_and_exports",
            "test_feature_dotenv_context.py::test_context_env_file_does_not_mutate_os_environ_and_respects_precedence",
            "test_feature_dotenv_context.py::test_env_file_beats_default_map_and_subcommands_inherit",
            "test_feature_dotenv_context.py::test_env_file_strict_raises_file_error_when_missing",
        ]
    ]

    mutations = [
        MutationSpec(
            mutation_id="mut_dotenv_overrides_os_env",
            description="Reads _env_file_vars before os.environ, inverting precedence.",
            edits=[
                FileEdit(
                    rel_path="src/click/core.py",
                    anchor="""    def get_envvar(self, name: str) -> str | None:
        \"\"\"Resolve an environment variable from ``os.environ`` then ``_env_file_vars``.\"\"\"
        rv = os.environ.get(name)
        if rv:
            return rv
        rv = self._env_file_vars.get(name)
        if rv:
            return rv
        return None""",
                    replacement="""    def get_envvar(self, name: str) -> str | None:
        \"\"\"Resolve an environment variable from ``os.environ`` then ``_env_file_vars``.\"\"\"
        rv = self._env_file_vars.get(name)
        if rv:
            return rv
        rv = os.environ.get(name)
        if rv:
            return rv
        return None""",
                    description="Invert OS env vs .env precedence.",
                )
            ],
        ),
        MutationSpec(
            mutation_id="mut_ignore_strict_flag",
            description="Ignores strict=True in load_dotenv when file is missing.",
            edits=[
                FileEdit(
                    rel_path="src/click/utils.py",
                    anchor="""    except OSError as exc:
        if strict:""",
                    replacement="""    except OSError as exc:
        if False and strict:""",
                    description="Ignore strict=True on missing dotenv file.",
                )
            ],
        ),
    ]

    return FeatureBlueprint(
        task_id="click-dotenv-context",
        title="Scoped .env File Parsing & Non-Mutating Context Precedence",
        subsystem="environment-and-config-resolution",
        variation_axis="Non-mutating dotenv parser, Context inheritance, and 5-tier parameter precedence",
        difficulty="medium",
        target_files=["src/click/core.py", "src/click/utils.py", "src/click/__init__.py"],
        tags=["python", "click", "dotenv", "envvar", "configuration"],
        instruction_md=instruction,
        edits=edits,
        test_filename="test_feature_dotenv_context.py",
        test_code=test_code,
        fail_to_pass_tests=fail_to_pass,
        regression_test_files=regression_files,
        mutations=mutations,
    )


def generate_feature_blueprints(
    profile: RepoProfile,
    llm_config: LLMConfig | None = None,
) -> tuple[list[FeatureBlueprint], dict[str, str]]:
    """Synthesize 5 orthogonal feature blueprints grounded in `RepoProfile`.

    When an LLM API key is configured, the planner also enriches task metadata
    with a live LLM variation audit; otherwise it runs 100% deterministically.
    """
    blueprints = [
        _task_01_option_constraints(profile),
        _task_02_command_aliases(profile),
        _task_03_secret_redaction(profile),
        _task_04_help_json_schema(profile),
        _task_05_dotenv_context(profile),
    ]

    # Ground every blueprint's edit anchors against the real checked-out repo files.
    repo_root = profile.repo_path
    from pathlib import Path

    for bp in blueprints:
        for edit in bp.edits:
            target = Path(repo_root) / edit.rel_path
            text = target.read_text(encoding="utf-8")
            if edit.anchor not in text:
                raise RuntimeError(
                    f"AST/Anchor grounding failed for {bp.task_id} in {edit.rel_path}: "
                    f"anchor not found at commit {profile.base_commit}"
                )

    synthesis_meta = {
        "mode": "deterministic-ast" if not llm_config or not llm_config.api_key else f"llm-assisted:{llm_config.provider}",
        "model": llm_config.model if llm_config else "local-ast-grounded",
        "base_commit": profile.base_commit,
    }

    if llm_config and llm_config.api_key:
        try:
            prompt = (
                "Review these 5 Click feature tasks and return JSON {\"verified\": true, \"notes\": \"...\"}: "
                + ", ".join(f"{b.task_id} ({b.subsystem})" for b in blueprints)
            )
            llm_resp = query_llm_json(prompt, llm_config)
            if llm_resp:
                synthesis_meta["llm_audit"] = str(llm_resp)
        except Exception as exc:
            synthesis_meta["llm_fallback_reason"] = type(exc).__name__

    return blueprints, synthesis_meta
