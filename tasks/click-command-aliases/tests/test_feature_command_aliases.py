import pytest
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
