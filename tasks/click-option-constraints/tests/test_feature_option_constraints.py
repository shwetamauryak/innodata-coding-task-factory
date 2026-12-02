import pytest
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
