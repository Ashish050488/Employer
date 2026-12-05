import pytest

import click


def test_prompt_aborts_after_max_attempts(runner):
    @click.command()
    def cli():
        value = click.prompt("Port", type=int, max_attempts=2)
        click.echo(f"port={value}")

    result = runner.invoke(cli, input="abc\nxyz\n42\n")
    assert result.exit_code == 1
    assert result.output.count("is not a valid integer") == 2
    assert "Too many invalid attempts." in result.output
    assert "Aborted!" in result.output
    assert "port=" not in result.output


def test_prompt_succeeds_within_limit_and_ignores_empty_input(runner):
    @click.command()
    def cli():
        value = click.prompt("Port", type=int, max_attempts=2)
        click.echo(f"port={value}")

    result = runner.invoke(cli, input="\n\nabc\n\n7\n")
    assert result.exit_code == 0, result.output
    assert "port=7" in result.output
    assert "Too many invalid attempts." not in result.output


def test_prompt_confirmation_mismatch_counts_as_attempt(runner):
    @click.command()
    def cli():
        value = click.prompt("Password", confirmation_prompt=True, max_attempts=2)
        click.echo(f"value={value}")

    result = runner.invoke(cli, input="one\ntwo\nthree\nfour\n")
    assert result.exit_code == 1
    assert result.output.count("The two entered values do not match.") == 2
    assert "Too many invalid attempts." in result.output


def test_confirm_max_attempts(runner):
    @click.command()
    def cli():
        answer = click.confirm("Continue?", max_attempts=2)
        click.echo(f"answer={answer}")

    aborted = runner.invoke(cli, input="maybe\nperhaps\ny\n")
    assert aborted.exit_code == 1
    assert aborted.output.count("Error: invalid input") == 2
    assert "Too many invalid attempts." in aborted.output

    accepted = runner.invoke(cli, input="maybe\ny\n")
    assert accepted.exit_code == 0
    assert "answer=True" in accepted.output


def test_option_prompt_max_attempts_and_validation(runner):
    @click.command()
    @click.option("--count", type=int, prompt=True, prompt_max_attempts=3)
    @click.option("--force", is_flag=True, prompt=True, prompt_max_attempts=1)
    def cli(count, force):
        click.echo(f"count={count} force={force}")

    exhausted = runner.invoke(cli, input="a\nb\nc\n")
    assert exhausted.exit_code == 1
    assert exhausted.output.count("is not a valid integer") == 3
    assert "Too many invalid attempts." in exhausted.output

    flag_exhausted = runner.invoke(cli, input="5\nnope\n")
    assert flag_exhausted.exit_code == 1
    assert "Too many invalid attempts." in flag_exhausted.output

    ok = runner.invoke(cli, input="x\n5\ny\n")
    assert ok.exit_code == 0, ok.output
    assert "count=5 force=True" in ok.output

    for bad_value in [0, -1, True, 1.5]:
        with pytest.raises(ValueError):
            click.prompt("Value", max_attempts=bad_value)
        with pytest.raises(ValueError):
            click.confirm("Value?", max_attempts=bad_value)
