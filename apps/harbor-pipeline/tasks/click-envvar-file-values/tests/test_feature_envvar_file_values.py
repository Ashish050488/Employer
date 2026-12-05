import click
from click.core import ParameterSource


def _build_cli():
    @click.command()
    @click.option("--token", envvar="APP_TOKEN", envvar_file=True, default="none")
    @click.pass_context
    def cli(ctx, token):
        source = ctx.get_parameter_source("token")
        click.echo(f"token={token} source={source.name}")

    return cli


def test_envvar_file_reads_secret_and_strips_one_newline(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_bytes(b"s3cret value\n")

    result = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(secret_file)})
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "token=s3cret value source=ENVIRONMENT"

    crlf_file = tmp_path / "crlf.txt"
    crlf_file.write_bytes(b"line-one\r\n")
    crlf = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(crlf_file)})
    assert "token=line-one source=ENVIRONMENT" in crlf.output


def test_envvar_file_precedence_rules(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_text("from-file\n", encoding="utf-8")
    environment = {"APP_TOKEN": "from-variable", "APP_TOKEN_FILE": str(secret_file)}

    direct = runner.invoke(_build_cli(), [], env=environment)
    assert "token=from-variable" in direct.output

    command_line = runner.invoke(_build_cli(), ["--token", "from-cli"], env=environment)
    assert "token=from-cli source=COMMANDLINE" in command_line.output

    empty_file = tmp_path / "empty.txt"
    empty_file.write_text("", encoding="utf-8")
    empty = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(empty_file)})
    assert "token=none source=DEFAULT" in empty.output


def test_envvar_file_with_multiple_names_and_auto_prefix(runner, tmp_path):
    port_file = tmp_path / "port.txt"
    port_file.write_text("8080\n", encoding="utf-8")

    @click.command()
    @click.option("--port", type=int, envvar=["PRIMARY_PORT", "SECONDARY_PORT"], envvar_file=True)
    @click.option("--region", envvar_file=True)
    def cli(port, region):
        click.echo(f"port={port!r} region={region!r}")

    result = runner.invoke(
        cli,
        [],
        auto_envvar_prefix="SERVICE",
        env={
            "SECONDARY_PORT_FILE": str(port_file),
            "SERVICE_REGION_FILE": str(port_file),
        },
    )
    assert result.exit_code == 0, result.output
    assert "port=8080 region='8080'" in result.output


def test_envvar_file_unreadable_file_is_usage_error(runner, tmp_path):
    missing = tmp_path / "does-not-exist.txt"
    result = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(missing)})
    assert result.exit_code == 2
    assert "APP_TOKEN_FILE" in result.output


def test_envvar_file_empty_variable_extra_newlines_and_candidate_order(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_bytes(b"abc\n\n")

    @click.command()
    @click.option("--token", envvar=["FIRST_TOKEN", "SECOND_TOKEN"], envvar_file=True)
    def cli(token):
        click.echo(f"token={token!r}")

    empty_direct = runner.invoke(
        cli, [], env={"FIRST_TOKEN": "", "FIRST_TOKEN_FILE": str(secret_file)}
    )
    assert empty_direct.exit_code == 0, empty_direct.output
    assert "token='abc\\n'" in empty_direct.output

    first_wins = runner.invoke(
        cli, [], env={"FIRST_TOKEN_FILE": str(secret_file), "SECOND_TOKEN": "second"}
    )
    assert "token='abc\\n'" in first_wins.output

    second_only = runner.invoke(cli, [], env={"SECOND_TOKEN": "second"})
    assert "token='second'" in second_only.output


def test_envvar_file_is_opt_in(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_text("ignored\n", encoding="utf-8")

    @click.command()
    @click.option("--token", envvar="APP_TOKEN", default="none")
    def cli(token):
        click.echo(f"token={token}")

    result = runner.invoke(cli, [], env={"APP_TOKEN_FILE": str(secret_file)})
    assert result.output.strip() == "token=none"
    option = cli.params[0]
    assert option.envvar_file is False
    assert click.Option(["--x"], envvar_file=True).envvar_file is True
    assert "envvar_file" not in click.Option(["--x"], envvar_file=True).to_info_dict()
