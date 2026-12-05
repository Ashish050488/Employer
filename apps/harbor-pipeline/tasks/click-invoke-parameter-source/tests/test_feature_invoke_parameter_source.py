import pytest

import click
from click.core import ParameterSource


def _source_names(ctx):
    return {name: ctx.get_parameter_source(name).name for name in sorted(ctx.params)}


def _build_target():
    @click.command()
    @click.option("--jobs", type=int, default=1)
    @click.option("--target", default="all")
    @click.option("--verbose", is_flag=True)
    @click.pass_context
    def build(ctx, jobs, target, verbose):
        click.echo(f"jobs={jobs} target={target} verbose={verbose}")
        return _source_names(ctx)

    return build


def test_parameter_source_enum_has_invoke_member():
    assert [member.name for member in ParameterSource] == [
        "PROMPT", "COMMANDLINE", "INVOKE", "ENVIRONMENT", "DEFAULT_MAP", "DEFAULT"
    ]
    assert click.ParameterSource.INVOKE is ParameterSource.INVOKE
    assert ParameterSource.COMMANDLINE < ParameterSource.INVOKE < ParameterSource.ENVIRONMENT
    assert ParameterSource.INVOKE < ParameterSource.DEFAULT_MAP


def test_invoke_records_invoke_default_and_default_map_sources(runner):
    build = _build_target()

    @click.command()
    @click.pass_context
    def cli(ctx):
        return ctx.invoke(build, jobs=8)

    result = runner.invoke(cli, [], standalone_mode=False)
    assert result.exception is None, result.output
    assert "jobs=8 target=all verbose=False" in result.output
    assert result.return_value == {"jobs": "INVOKE", "target": "DEFAULT", "verbose": "DEFAULT"}

    mapped = runner.invoke(
        cli, [], standalone_mode=False, default_map={"build": {"target": "docs"}}
    )
    assert mapped.exception is None, mapped.output
    assert "jobs=8 target=docs verbose=False" in mapped.output
    assert mapped.return_value == {"jobs": "INVOKE", "target": "DEFAULT_MAP", "verbose": "DEFAULT"}


def test_forward_keeps_sources_of_copied_values(runner):
    build = _build_target()

    @click.command()
    @click.option("--jobs", type=int, default=1, envvar="RELEASE_JOBS")
    @click.option("--target", default="all")
    @click.pass_context
    def release(ctx, jobs, target):
        return ctx.forward(build)

    result = runner.invoke(
        release, ["--target", "docs"], standalone_mode=False, env={"RELEASE_JOBS": "3"}
    )
    assert result.exception is None, result.output
    assert "jobs=3 target=docs verbose=False" in result.output
    assert result.return_value == {
        "jobs": "ENVIRONMENT", "target": "COMMANDLINE", "verbose": "DEFAULT"
    }

    defaults = runner.invoke(release, [], standalone_mode=False)
    assert defaults.return_value == {"jobs": "DEFAULT", "target": "DEFAULT", "verbose": "DEFAULT"}


def test_forward_explicit_kwargs_and_nested_invoke(runner):
    build = _build_target()

    @click.command()
    @click.option("--jobs", type=int, default=1)
    @click.option("--target", default="all")
    @click.pass_context
    def release(ctx, jobs, target):
        return ctx.forward(build, target="site", verbose=True)

    @click.command()
    @click.pass_context
    def cli(ctx):
        return ctx.invoke(release, jobs=5)

    direct = runner.invoke(release, ["--target", "docs"], standalone_mode=False)
    assert direct.return_value == {"jobs": "DEFAULT", "target": "INVOKE", "verbose": "INVOKE"}
    assert "target=site verbose=True" in direct.output

    nested = runner.invoke(cli, [], standalone_mode=False)
    assert nested.exception is None, nested.output
    assert "jobs=5 target=site verbose=True" in nested.output
    assert nested.return_value == {"jobs": "INVOKE", "target": "INVOKE", "verbose": "INVOKE"}


def test_forward_without_recorded_source_and_extra_keywords():
    @click.command()
    @click.option("--jobs", type=int, default=1)
    @click.pass_context
    def build(ctx, jobs, **extra):
        return _source_names(ctx)

    @click.command()
    def parent():
        pass

    ctx = click.Context(parent)
    ctx.params.update(jobs=2, label="nightly")
    ctx.set_parameter_source("jobs", ParameterSource.ENVIRONMENT)
    with ctx:
        assert ctx.forward(build) == {"jobs": "ENVIRONMENT", "label": "INVOKE"}
        assert ctx.invoke(build, note="x") == {"jobs": "DEFAULT", "note": "INVOKE"}
    assert ctx.get_parameter_source("label") is None
    assert ctx.get_parameter_source("note") is None


def test_callback_invoke_and_calling_context_are_unchanged(runner):
    build = _build_target()

    def helper(value):
        return value * 2

    @click.command()
    @click.option("--jobs", type=int, default=1)
    @click.pass_context
    def cli(ctx, jobs):
        doubled = ctx.invoke(helper, value=jobs)
        ctx.invoke(build, jobs=9, target="x")
        return {
            "doubled": doubled,
            "value": ctx.get_parameter_source("value"),
            "jobs": ctx.get_parameter_source("jobs"),
            "target": ctx.get_parameter_source("target"),
        }

    result = runner.invoke(cli, ["--jobs", "4"], standalone_mode=False)
    assert result.exception is None, result.output
    assert result.return_value == {
        "doubled": 8,
        "value": None,
        "jobs": ParameterSource.COMMANDLINE,
        "target": None,
    }

    no_callback = click.Command("empty", callback=None)
    ctx = click.Context(cli)
    ctx.params["jobs"] = 1
    with ctx:
        with pytest.raises(TypeError):
            ctx.invoke(no_callback)
        with pytest.raises(TypeError):
            ctx.forward(no_callback)
