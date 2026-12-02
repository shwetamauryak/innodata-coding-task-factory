import click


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
