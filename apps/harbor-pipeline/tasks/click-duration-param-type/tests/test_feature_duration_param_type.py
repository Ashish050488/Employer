from datetime import timedelta

import pytest

import click
from click.shell_completion import CompletionItem


def test_duration_basic_and_composite_units(runner):
    @click.command()
    @click.option("--timeout", type=click.DURATION)
    def cli(timeout):
        click.echo(f"{timeout.total_seconds()}")

    for raw, expected in [
        ("500ms", "0.5"),
        ("10s", "10.0"),
        ("2.5m", "150.0"),
        ("1h30m", "5400.0"),
        ("1d 2h", "93600.0"),
        ("1w", "604800.0"),
    ]:
        res = runner.invoke(cli, ["--timeout", raw])
        assert res.exit_code == 0, res.output
        assert res.output.strip() == expected


def test_duration_bounds_and_negative_handling(runner):
    @click.command()
    @click.option("--wait", type=click.Duration(min_seconds=1.0, max_seconds=60.0))
    def cli(wait):
        click.echo(wait.total_seconds())

    ok = runner.invoke(cli, ["--wait", "30s"])
    assert ok.exit_code == 0

    too_short = runner.invoke(cli, ["--wait", "500ms"])
    assert too_short.exit_code == 2

    too_long = runner.invoke(cli, ["--wait", "2m"])
    assert too_long.exit_code == 2

    neg = runner.invoke(cli, ["--wait", "-5s"])
    assert neg.exit_code == 2


def test_duration_allow_negative_and_passthrough():
    dtype = click.Duration(allow_negative=True)
    assert dtype.convert("-1m30s", None, None) == timedelta(seconds=-90)
    delta = timedelta(seconds=12)
    assert dtype.convert(delta, None, None) == delta


def test_duration_invalid_inputs_and_constructor_validation(runner):
    with pytest.raises(ValueError):
        click.Duration(min_seconds=10, max_seconds=5)

    @click.command()
    @click.option("--t", type=click.DURATION)
    def cli(t):
        pass

    for bad in ["", "abc", "10x", "5s foo", "-1s"]:
        res = runner.invoke(cli, ["--t", bad])
        assert res.exit_code == 2


def test_duration_metadata_and_shell_complete():
    dtype = click.Duration(min_seconds=0.5, max_seconds=10.0, allow_negative=False)
    info = dtype.to_info_dict()
    assert info["name"] == "duration"
    assert info["min_seconds"] == 0.5
    assert info["max_seconds"] == 10.0
    assert info["allow_negative"] is False

    @click.command()
    @click.option("--t", type=dtype)
    def cli(t):
        pass

    ctx = click.Context(cli)
    param = cli.params[0]
    assert dtype.get_metavar(param, ctx) == "DURATION"
    completions = dtype.shell_complete(ctx, param, "5")
    assert all(isinstance(c, CompletionItem) for c in completions)
    assert any(c.value == "5s" for c in completions)
