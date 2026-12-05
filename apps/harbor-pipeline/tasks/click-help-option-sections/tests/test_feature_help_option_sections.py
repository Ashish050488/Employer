import pytest

import click


def _build_cli():
    @click.command()
    @click.option("--verbose", is_flag=True, help="Chatty output.")
    @click.option("--host", help_section="Network", help="Server host.")
    @click.option("--user", help_section="Authentication", help="User name.")
    @click.option("--port", type=int, help_section="Network", help="Server port.")
    @click.option("--secret-tunnel", hidden=True, help_section="Network")
    @click.option("--debug-dump", hidden=True, help_section="Internals")
    def cli(verbose, host, user, port, secret_tunnel, debug_dump):
        pass

    return cli


def test_help_sections_render_in_declaration_order(runner):
    result = runner.invoke(_build_cli(), ["--help"])
    assert result.exit_code == 0, result.output
    output = result.output

    options_index = output.index("Options:")
    network_index = output.index("Network:")
    authentication_index = output.index("Authentication:")
    assert options_index < network_index < authentication_index

    options_block = output[options_index:network_index]
    assert "--verbose" in options_block
    assert "--help" in options_block
    assert "--host" not in options_block

    network_block = output[network_index:authentication_index]
    assert network_block.index("--host") < network_block.index("--port")
    assert "--user" not in network_block

    assert "--user" in output[authentication_index:]


def test_help_sections_skip_hidden_options(runner):
    output = runner.invoke(_build_cli(), ["--help"]).output
    assert "--secret-tunnel" not in output
    assert "--debug-dump" not in output
    assert "Internals:" not in output


def test_help_sections_all_sectioned_keeps_help_in_options(runner):
    @click.command()
    @click.option("--name", help_section="Identity")
    def cli(name):
        pass

    output = runner.invoke(cli, ["--help"]).output
    options_index = output.index("Options:")
    identity_index = output.index("Identity:")
    assert options_index < identity_index
    assert "--help" in output[options_index:identity_index]
    assert "--name" in output[identity_index:]


def test_help_sections_render_before_group_commands(runner):
    @click.group()
    @click.option("--profile", help_section="Configuration")
    def cli(profile):
        pass

    @cli.command()
    def deploy():
        pass

    output = runner.invoke(cli, ["--help"]).output
    assert output.index("Options:") < output.index("Configuration:") < output.index("Commands:")


def test_help_section_validation_and_info_dict():
    option = click.Option(["--level"], help_section="Logging")
    assert option.help_section == "Logging"
    assert "help_section" not in option.to_info_dict()
    assert click.Option(["--plain"]).help_section is None

    for bad_value in ["", "   ", 5, ["Network"]]:
        with pytest.raises(ValueError):
            click.Option(["--broken"], help_section=bad_value)
