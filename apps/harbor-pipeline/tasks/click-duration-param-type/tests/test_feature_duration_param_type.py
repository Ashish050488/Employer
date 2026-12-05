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

    for bad in ["", "abc", "10x", "5s foo", "-1s", "h", "++5s"]:
        res = runner.invoke(cli, ["--t", bad])
        assert res.exit_code == 2, bad

    for bad_value in [5, 1.5, None]:
        with pytest.raises(click.BadParameter):
            click.DURATION.convert(bad_value, None, None)


def test_duration_case_whitespace_and_plus_sign():
    dtype = click.Duration()
    assert dtype.convert("  1H30M  ", None, None) == timedelta(seconds=5400)
    assert dtype.convert("+10s", None, None) == timedelta(seconds=10)
    assert dtype.convert("1.5h", None, None) == timedelta(seconds=5400)
    assert dtype.convert("2W", None, None) == timedelta(weeks=2)


def test_duration_bounds_apply_to_timedelta_and_are_inclusive():
    dtype = click.Duration(min_seconds=1.0, max_seconds=60.0)
    assert dtype.convert("1s", None, None) == timedelta(seconds=1)
    assert dtype.convert("60s", None, None) == timedelta(seconds=60)
    with pytest.raises(click.BadParameter):
        dtype.convert(timedelta(minutes=5), None, None)
    with pytest.raises(click.BadParameter):
        dtype.convert(timedelta(milliseconds=10), None, None)
    assert click.types.Duration is click.Duration
    assert click.types.DURATION is click.DURATION
    assert isinstance(click.DURATION, click.ParamType)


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
    assert [c.value for c in completions] == ["500ms", "5s", "5m"]
    assert [c.value for c in dtype.shell_complete(ctx, param, "")] == [
        "500ms", "5s", "30s", "5m", "1h", "24h"
    ]
    assert dtype.shell_complete(ctx, param, "9") == []
