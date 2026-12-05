import pytest

import click


def test_group_command_and_subgroup_aliases(runner):
    @click.group()
    @click.pass_context
    def cli(ctx):
        click.echo(f"sub={ctx.invoked_subcommand}")

    @cli.command(aliases=["co", "switch"])
    @click.argument("branch")
    def checkout(branch):
        click.echo(f"checkout:{branch}")

    @cli.group(aliases=["cfg"])
    def config():
        pass

    @config.command(aliases=["ls"])
    def list_items():
        click.echo("items")

    for argv in [
        ["checkout", "main"],
        ["co", "main"],
        ["switch", "main"],
    ]:
        res = runner.invoke(cli, argv)
        assert res.exit_code == 0, res.output
        assert "sub=checkout" in res.output
        assert "checkout:main" in res.output

    sub_res = runner.invoke(cli, ["cfg", "ls"])
    assert sub_res.exit_code == 0, sub_res.output
    assert "items" in sub_res.output


def test_add_command_aliases_and_help_listing(runner):
    @click.group()
    def cli():
        pass

    @click.command()
    def status():
        click.echo("clean")

    cli.add_command(status, aliases=["st", "stat"])

    assert runner.invoke(cli, ["st"]).output.strip() == "clean"
    assert runner.invoke(cli, ["stat"]).output.strip() == "clean"

    help_res = runner.invoke(cli, ["--help"])
    assert help_res.exit_code == 0
    assert "status" in help_res.output
    assert "\n  st " not in help_res.output
    assert "\n  stat " not in help_res.output


def test_group_alias_conflicts_raise_value_error():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["rm"])
    def remove():
        pass

    @click.command()
    def other():
        pass

    with pytest.raises(ValueError):
        cli.add_command(other, aliases=["rm"])
    assert "other" not in cli.commands

    with pytest.raises(ValueError):
        cli.add_command(other, aliases=["remove"])

    with pytest.raises(ValueError):
        cli.add_command(other, name="rm")

    with pytest.raises(ValueError):
        cli.add_command(other, aliases=["other"])
    assert "other" not in cli.commands

    with pytest.raises(ValueError):
        cli.add_command(other, aliases=["fresh", "rm"])
    assert "other" not in cli.commands
    ctx = click.Context(cli)
    assert cli.get_command(ctx, "fresh") is None


def test_get_command_and_list_commands_with_aliases():
    @click.group()
    def cli():
        pass

    @cli.command(aliases=["st"])
    def status():
        pass

    @cli.command()
    def log():
        pass

    ctx = click.Context(cli)
    assert cli.get_command(ctx, "st") is status
    assert cli.get_command(ctx, "status") is status
    assert cli.get_command(ctx, "missing") is None
    assert cli.list_commands(ctx) == ["log", "status"]

    name, command, rest = cli.resolve_command(ctx, ["st", "--flag"])
    assert name == "status"
    assert command is status
    assert rest == ["--flag"]
