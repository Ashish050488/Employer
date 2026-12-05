import click


def test_mutually_exclusive_flags_reject_both(runner):
    @click.command()
    @click.option("--json", "as_json", is_flag=True, mutually_exclusive=["as_yaml"])
    @click.option("--yaml", "as_yaml", is_flag=True)
    def cli(as_json, as_yaml):
        click.echo(f"json={as_json} yaml={as_yaml}")

    assert runner.invoke(cli, ["--json"]).exit_code == 0
    assert runner.invoke(cli, ["--yaml"]).exit_code == 0
    assert runner.invoke(cli, []).exit_code == 0

    conflict = runner.invoke(cli, ["--json", "--yaml"])
    assert conflict.exit_code == 2
    assert "mutually exclusive" in conflict.output
    assert "--json" in conflict.output
    assert "--yaml" in conflict.output


def test_mutually_exclusive_accepts_flag_string_and_ignores_default(runner):
    @click.command()
    @click.option("--format", default="text")
    @click.option("--raw", is_flag=True, mutually_exclusive=["--format"])
    def cli(format, raw):
        click.echo(f"{format}:{raw}")

    ok_default = runner.invoke(cli, ["--raw"])
    assert ok_default.exit_code == 0
    assert ok_default.output.strip() == "text:True"

    conflict = runner.invoke(cli, ["--raw", "--format", "csv"])
    assert conflict.exit_code == 2
    assert "mutually exclusive" in conflict.output


def test_mutually_exclusive_detects_envvar_conflict(runner):
    @click.command()
    @click.option("--token", envvar="APP_TOKEN", mutually_exclusive=["--key-file"])
    @click.option("--key-file")
    def cli(token, key_file):
        click.echo("ok")

    ok = runner.invoke(cli, [], env={"APP_TOKEN": "secret"})
    assert ok.exit_code == 0

    conflict = runner.invoke(
        cli, ["--key-file", "/tmp/k"], env={"APP_TOKEN": "secret"}
    )
    assert conflict.exit_code == 2
    assert "mutually exclusive" in conflict.output


def test_mutually_exclusive_resilient_parsing_does_not_fail():
    @click.command()
    @click.option("--a", is_flag=True, mutually_exclusive=["b"])
    @click.option("--b", is_flag=True)
    def cli(a, b):
        pass

    with cli.make_context("cli", ["--a", "--b"], resilient_parsing=True) as ctx:
        assert ctx.params["a"] is True
        assert ctx.params["b"] is True


def test_mutually_exclusive_resolves_kebab_short_and_secondary_references(runner):
    @click.command()
    @click.option("--yaml-out", is_flag=True)
    @click.option("-q", "--quiet", is_flag=True)
    @click.option("--color/--no-color", default=None)
    @click.option("--verbose", is_flag=True, mutually_exclusive=["yaml-out", "-q", "--no-color"])
    def cli(yaml_out, quiet, color, verbose):
        click.echo("ok")

    assert runner.invoke(cli, ["--verbose"]).exit_code == 0
    assert runner.invoke(cli, ["--quiet", "--yaml-out", "--no-color"]).exit_code == 0

    for conflicting in (["--yaml-out"], ["-q"], ["--quiet"], ["--no-color"]):
        result = runner.invoke(cli, ["--verbose", *conflicting])
        assert result.exit_code == 2, conflicting
        assert "mutually exclusive" in result.output


def test_mutually_exclusive_prompt_and_default_map_sources(runner):
    @click.command()
    @click.option("--name", prompt=True, mutually_exclusive=["--anonymous"])
    @click.option("--anonymous", is_flag=True)
    def cli(name, anonymous):
        click.echo(f"name={name} anonymous={anonymous}")

    prompted = runner.invoke(cli, ["--anonymous"], input="bob\n")
    assert prompted.exit_code == 2
    assert "mutually exclusive" in prompted.output

    assert runner.invoke(cli, ["--name", "bob"]).exit_code == 0

    @click.command()
    @click.option("--format", default="text")
    @click.option("--raw", is_flag=True, mutually_exclusive=["format"])
    def mapped(format, raw):
        click.echo(f"{format}:{raw}")

    from_map = runner.invoke(mapped, ["--raw"], default_map={"format": "csv"})
    assert from_map.exit_code == 0, from_map.output
    assert from_map.output.strip() == "csv:True"


def test_mutually_exclusive_attribute_and_ignored_references(runner):
    option = click.Option(["--a"], mutually_exclusive=["b", "--c"])
    assert option.mutually_exclusive == ("b", "--c")
    assert click.Option(["--plain"]).mutually_exclusive == ()
    assert "mutually_exclusive" not in option.to_info_dict()

    @click.command()
    @click.option("--a", is_flag=True, mutually_exclusive=["--a", "missing", "--nope"])
    @click.option("--b", is_flag=True)
    def cli(a, b):
        click.echo(f"a={a} b={b}")

    result = runner.invoke(cli, ["--a", "--b"])
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "a=True b=True"
