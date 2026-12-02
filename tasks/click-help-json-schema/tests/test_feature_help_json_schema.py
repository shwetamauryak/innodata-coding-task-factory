import enum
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
