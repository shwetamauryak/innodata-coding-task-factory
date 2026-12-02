import os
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
