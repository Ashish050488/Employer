import os
import shutil

import pytest

import click
from click import formatting
from click.testing import CliRunner

LONG_HELP = (
    "Synchronise every configured remote mirror with the upstream source and report "
    "what changed along the way, including skipped and failed mirrors."
)


def _build_help_cli():
    @click.command()
    @click.option("--mirror", help=LONG_HELP)
    @click.option("--verbose", is_flag=True, help="Print every file that was copied.")
    def cli(mirror, verbose):
        """Keep remote copies of repositories in sync with their upstream source tree."""

    return cli


def _build_probe_cli():
    @click.command()
    def probe():
        size = shutil.get_terminal_size()
        with_fallback = shutil.get_terminal_size((10, 5))
        click.echo(f"{type(size).__name__} {size.columns}x{size.lines}")
        click.echo(f"{with_fallback.columns}x{with_fallback.lines}")
        click.echo(f"{os.environ.get('COLUMNS')} {os.environ.get('LINES')}")

    return probe


def test_terminal_size_lays_out_help_for_columns():
    cli = _build_help_cli()

    narrow = CliRunner(terminal_size=(50, 20)).invoke(cli, ["--help"])
    assert narrow.exit_code == 0, narrow.output
    assert narrow.output == CliRunner().invoke(cli, ["--help"], terminal_width=50).output
    assert max(len(line) for line in narrow.output.splitlines()) <= 50

    wide = CliRunner(terminal_size=(200, 20)).invoke(cli, ["--help"])
    assert wide.output == CliRunner().invoke(cli, ["--help"], terminal_width=200).output
    assert any(len(line) > 80 for line in wide.output.splitlines())

    default = CliRunner().invoke(cli, ["--help"])
    assert default.output == CliRunner().invoke(cli, ["--help"], terminal_width=80).output
    assert default.output not in (narrow.output, wide.output)

    explicit = CliRunner(terminal_size=(200, 20)).invoke(cli, ["--help"], terminal_width=50)
    assert explicit.output == narrow.output


def test_terminal_size_patches_shutil_and_environment(monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    monkeypatch.delenv("LINES", raising=False)

    result = CliRunner(terminal_size=(132, 43)).invoke(_build_probe_cli())
    assert result.exit_code == 0, result.output
    assert result.output.splitlines() == ["terminal_size 132x43", "132x43", "132 43"]


def test_invoke_override_and_explicit_env_precedence(monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    monkeypatch.delenv("LINES", raising=False)
    probe = _build_probe_cli()
    runner = CliRunner(terminal_size=(100, 30))

    per_call = runner.invoke(probe, terminal_size=(60, 10))
    assert per_call.exit_code == 0, per_call.output
    assert per_call.output.splitlines()[0] == "terminal_size 60x10"
    assert per_call.output.splitlines()[2] == "60 10"

    assert runner.invoke(probe).output.splitlines()[0] == "terminal_size 100x30"

    call_env = runner.invoke(probe, env={"COLUMNS": "77"})
    assert call_env.output.splitlines() == ["terminal_size 100x30", "100x30", "77 30"]

    runner_env = CliRunner(env={"LINES": "99"}, terminal_size=(100, 30)).invoke(probe)
    assert runner_env.output.splitlines()[2] == "100 99"

    unsized = CliRunner().invoke(probe, terminal_size=(70, 7))
    assert unsized.output.splitlines()[0] == "terminal_size 70x7"


def test_terminal_size_is_restored_and_default_is_untouched(monkeypatch):
    monkeypatch.delenv("COLUMNS", raising=False)
    monkeypatch.setenv("LINES", "11")
    original = shutil.get_terminal_size
    forced_width = formatting.FORCED_WIDTH

    @click.command()
    def failing():
        raise RuntimeError("boom")

    runner = CliRunner(terminal_size=(40, 12))
    result = runner.invoke(failing)
    assert isinstance(result.exception, RuntimeError)
    assert shutil.get_terminal_size is original
    assert "COLUMNS" not in os.environ
    assert os.environ["LINES"] == "11"
    assert formatting.FORCED_WIDTH == forced_width

    with runner.isolation():
        assert shutil.get_terminal_size().columns == 40
        assert os.environ["LINES"] == "12"
    with runner.isolation(terminal_size=(33, 9)):
        assert tuple(shutil.get_terminal_size()) == (33, 9)
    assert shutil.get_terminal_size is original
    assert os.environ["LINES"] == "11"

    plain = CliRunner()
    assert plain.terminal_size is None
    with plain.isolation():
        assert shutil.get_terminal_size is original
        assert "COLUMNS" not in os.environ
        assert os.environ["LINES"] == "11"


def test_terminal_size_validation():
    assert CliRunner(terminal_size=[80, 24]).terminal_size == (80, 24)
    assert isinstance(CliRunner(terminal_size=[80, 24]).terminal_size, tuple)
    assert CliRunner(terminal_size=(1, 1)).terminal_size == (1, 1)

    for bad_value in [(0, 24), (80, 0), (80, -1), (80,), (80, 24, 1), (True, 24),
                      (80, False), (80.0, 24), ("80", "24"), "80x24", 80]:
        with pytest.raises(ValueError):
            CliRunner(terminal_size=bad_value)

    @click.command()
    def cli():
        click.echo("ran")

    runner = CliRunner()
    for bad_value in [(0, 0), (80,), "wide"]:
        with pytest.raises(ValueError):
            runner.invoke(cli, terminal_size=bad_value)
