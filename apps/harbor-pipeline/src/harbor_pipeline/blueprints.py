"""Deterministic, verified feature blueprints for pallets/click 8.5.1.

Each blueprint defines:
- A self-contained requirement spec (``instruction_md``)
- Exact worktree edits producing a clean reference solution patch
- Standalone pytest feature tests verified to fail on base and pass on solution
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass(frozen=True)
class TaskBlueprint:
    """Complete specification and reference implementation recipe for a Click task."""

    slug: str
    title: str
    category: str
    difficulty: str
    description: str
    proposed_symbols: list[str]
    instruction_md: str
    test_filename: str
    test_code: str
    test_node_ids: list[str]
    apply_solution: Callable[[Path], None]


def _replace_once(file_path: Path, target: str, replacement: str) -> None:
    text = file_path.read_text(encoding="utf-8")
    if target not in text:
        raise RuntimeError(f"Anchor not found in {file_path}: {target[:80]!r}")
    if text.count(target) != 1:
        raise RuntimeError(f"Anchor matched multiple times in {file_path}: {target[:80]!r}")
    file_path.write_text(text.replace(target, replacement, 1), encoding="utf-8")


# ---------------------------------------------------------------------------
# Blueprint 1: Duration parameter type (click.Duration / click.DURATION)
# ---------------------------------------------------------------------------

def _apply_duration_solution(repo_dir: Path) -> None:
    types_py = repo_dir / "src" / "click" / "types.py"
    init_py = repo_dir / "src" / "click" / "__init__.py"

    _replace_once(
        types_py,
        "from datetime import datetime\n",
        "from datetime import datetime\nfrom datetime import timedelta\n",
    )

    duration_code = '''

class Duration(ParamType[timedelta]):
    """Parse human-readable duration strings into :class:`datetime.timedelta`.

    Supported units are ``ms`` (milliseconds), ``s`` (seconds), ``m`` (minutes),
    ``h`` (hours), ``d`` (days), and ``w`` (weeks). Composite expressions such as
    ``"1h30m"`` or ``"2d 4h"`` are summed together.

    :param min_seconds: Minimum accepted duration in seconds (inclusive).
    :param max_seconds: Maximum accepted duration in seconds (inclusive).
    :param allow_negative: Allow a leading ``-`` sign for negative durations.
    """

    name = "duration"

    _UNIT_SECONDS: dict[str, float] = {
        "ms": 0.001,
        "s": 1.0,
        "m": 60.0,
        "h": 3600.0,
        "d": 86400.0,
        "w": 604800.0,
    }
    _TOKEN_RE = None

    def __init__(
        self,
        min_seconds: float | None = None,
        max_seconds: float | None = None,
        allow_negative: bool = False,
    ) -> None:
        if (
            min_seconds is not None
            and max_seconds is not None
            and min_seconds > max_seconds
        ):
            raise ValueError("'min_seconds' cannot be greater than 'max_seconds'.")
        self.min_seconds = min_seconds
        self.max_seconds = max_seconds
        self.allow_negative = allow_negative

    def to_info_dict(self) -> dict[str, t.Any]:
        info = super().to_info_dict()
        info["min_seconds"] = self.min_seconds
        info["max_seconds"] = self.max_seconds
        info["allow_negative"] = self.allow_negative
        return info

    def get_metavar(self, param: Parameter, ctx: Context) -> str:
        return "DURATION"

    def convert(
        self, value: t.Any, param: Parameter | None, ctx: Context | None
    ) -> timedelta:
        import re

        if isinstance(value, timedelta):
            result = value
        elif isinstance(value, str):
            raw = value.strip().lower()
            if not raw:
                self.fail(f"{value!r} is not a valid duration.", param, ctx)

            sign = 1
            if raw[0] in "+-":
                if raw[0] == "-" and not self.allow_negative:
                    self.fail(
                        f"Negative duration {value!r} is not allowed.", param, ctx
                    )
                if raw[0] == "-":
                    sign = -1
                raw = raw[1:].strip()

            if not raw:
                self.fail(f"{value!r} is not a valid duration.", param, ctx)

            token_re = re.compile(r"(\\d+(?:\\.\\d+)?)\\s*(ms|s|m|h|d|w)")
            pos = 0
            total_seconds = 0.0
            matched = False

            for match in token_re.finditer(raw):
                between = raw[pos:match.start()]
                if between.strip():
                    self.fail(f"{value!r} is not a valid duration.", param, ctx)
                amount = float(match.group(1))
                unit = match.group(2)
                total_seconds += amount * self._UNIT_SECONDS[unit]
                pos = match.end()
                matched = True

            if not matched or raw[pos:].strip():
                self.fail(f"{value!r} is not a valid duration.", param, ctx)

            result = timedelta(seconds=sign * total_seconds)
        else:
            self.fail(f"{value!r} is not a valid duration.", param, ctx)

        seconds = result.total_seconds()
        if self.min_seconds is not None and seconds < self.min_seconds:
            self.fail(
                f"Duration {value!r} is shorter than minimum {self.min_seconds}s.",
                param,
                ctx,
            )
        if self.max_seconds is not None and seconds > self.max_seconds:
            self.fail(
                f"Duration {value!r} exceeds maximum {self.max_seconds}s.",
                param,
                ctx,
            )
        return result

    def shell_complete(
        self, ctx: Context, param: Parameter, incomplete: str
    ) -> list[CompletionItem]:
        from click.shell_completion import CompletionItem

        suggestions = ["500ms", "5s", "30s", "5m", "1h", "24h"]
        return [CompletionItem(item) for item in suggestions if item.startswith(incomplete)]

    def __repr__(self) -> str:
        return "Duration"
'''

    _replace_once(
        types_py,
        "class DateTime(ParamType[datetime]):",
        duration_code.lstrip("\n") + "\n\nclass DateTime(ParamType[datetime]):",
    )
    _replace_once(
        types_py,
        "UUID: t.Final[UUIDParameterType] = UUIDParameterType()\n",
        "UUID: t.Final[UUIDParameterType] = UUIDParameterType()\n\n#: A duration parameter.\nDURATION: t.Final[Duration] = Duration()\n",
    )
    _replace_once(
        init_py,
        "from .types import DateTime as DateTime\n",
        "from .types import DateTime as DateTime\nfrom .types import Duration as Duration\nfrom .types import DURATION as DURATION\n",
    )


DURATION_INSTRUCTION = """# Add `click.Duration` and `click.DURATION` Parameter Type

Implement a `Duration` `ParamType` class and a default `DURATION` singleton in `click` that parses human-readable duration strings into `datetime.timedelta` objects.

## Requirements

1. **Public API & Exports**
   - Define `Duration(ParamType[timedelta])` in `click.types` with `name = "duration"`.
   - Export both `Duration` and `DURATION = Duration()` from `click.types` and top-level `click`.
2. **Constructor Parameters**
   - `min_seconds: float | None = None`
   - `max_seconds: float | None = None`
   - `allow_negative: bool = False`
   - Raise `ValueError` if both `min_seconds` and `max_seconds` are provided and `min_seconds > max_seconds`.
3. **Supported Input & Conversion**
   - If `value` is already a `datetime.timedelta`, validate bounds and return it.
   - Parse strings (case-insensitive, surrounding whitespace ignored) composed of one or more `<number><unit>` tokens separated by optional whitespace, where `<number>` is an integer or decimal float and `<unit>` is one of:
     - `ms` (milliseconds)
     - `s` (seconds)
     - `m` (minutes)
     - `h` (hours)
     - `d` (days)
     - `w` (weeks)
   - Example valid inputs: `"500ms"`, `"10s"`, `"1.5h"`, `"1h30m"`, `"2d 4h"`.
   - Support leading `+` (and leading `-` only when `allow_negative=True`). Reject negative values when `allow_negative=False` via `self.fail(...)` (`BadParameter`).
   - Reject empty strings, unknown units, trailing garbage, or non-string/non-timedelta values via `self.fail(...)`.
   - Enforce `min_seconds` and `max_seconds` (inclusive) against `result.total_seconds()`, calling `self.fail(...)` when out of bounds.
4. **Click Integration**
   - `get_metavar` returns `"DURATION"`.
   - `to_info_dict` includes `"min_seconds"`, `"max_seconds"`, and `"allow_negative"`.
   - Implement `shell_complete` returning `CompletionItem` suggestions filtered by `incomplete`.
"""

DURATION_TESTS = '''from datetime import timedelta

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
'''


# ---------------------------------------------------------------------------
# Blueprint 2: Mutually exclusive options (Option(..., mutually_exclusive=...))
# ---------------------------------------------------------------------------

def _apply_mutually_exclusive_solution(repo_dir: Path) -> None:
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n",
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        mutually_exclusive: cabc.Sequence[str] | None = None,\n",
    )
    _replace_once(
        core_py,
        "    show_envvar: bool\n",
        "    show_envvar: bool\n    mutually_exclusive: tuple[str, ...]\n",
    )
    _replace_once(
        core_py,
        "        self.show_envvar = show_envvar\n",
        "        self.show_envvar = show_envvar\n        self.mutually_exclusive = tuple(mutually_exclusive or ())\n",
    )

    validation_block = '''        for param in iter_params_for_processing(param_order, self.get_params(ctx)):
            _, args = param.handle_parse_result(ctx, opts, args)

        if not ctx.resilient_parsing:
            self._validate_mutually_exclusive(ctx)
'''
    _replace_once(
        core_py,
        "        for param in iter_params_for_processing(param_order, self.get_params(ctx)):\n            _, args = param.handle_parse_result(ctx, opts, args)\n",
        validation_block,
    )

    helper_method = '''    def _validate_mutually_exclusive(self, ctx: Context) -> None:
        params = [p for p in self.get_params(ctx) if p.name]
        by_name = {p.name: p for p in params if p.name}
        explicit_sources = {
            ParameterSource.COMMANDLINE,
            ParameterSource.ENVIRONMENT,
            ParameterSource.PROMPT,
        }

        def _resolve_peer(ref: str) -> Parameter | None:
            if ref in by_name:
                return by_name[ref]
            normalized = ref.lstrip("-").replace("-", "_")
            if normalized in by_name:
                return by_name[normalized]
            for candidate in params:
                if ref in candidate.opts or ref in candidate.secondary_opts:
                    return candidate
            return None

        def _display_opt(param: Parameter) -> str:
            return param.opts[0] if param.opts else (param.name or "option")

        for param in params:
            conflicts = getattr(param, "mutually_exclusive", ())
            if not conflicts or not param.name:
                continue
            src = ctx.get_parameter_source(param.name)
            if src not in explicit_sources:
                continue
            for ref in conflicts:
                peer = _resolve_peer(ref)
                if peer is None or peer is param or not peer.name:
                    continue
                peer_src = ctx.get_parameter_source(peer.name)
                if peer_src in explicit_sources:
                    raise UsageError(
                        f"Illegal usage: {_display_opt(param)!r} is mutually exclusive "
                        f"with {_display_opt(peer)!r}.",
                        ctx=ctx,
                    )

    def invoke(self, ctx: Context) -> t.Any:'''

    _replace_once(
        core_py,
        "        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args\n\n    def invoke(self, ctx: Context) -> t.Any:",
        "        ctx._opt_prefixes.update(parser._opt_prefixes)\n        return args\n\n" + helper_method,
    )


MUTUALLY_EXCLUSIVE_INSTRUCTION = """# Add `mutually_exclusive` Option Constraint Support

Extend `click.Option` (and `@click.option(...)`) with a `mutually_exclusive` parameter so commands automatically reject conflicting options.

## Requirements

1. **Option Parameter**
   - Add `mutually_exclusive: Sequence[str] | None = None` to `Option.__init__` and store it on the option as `self.mutually_exclusive` (as a `tuple[str, ...]`).
   - Each entry in `mutually_exclusive` may identify the conflicting option either by its Python parameter `name` (e.g. `"yaml_out"`), kebab-case name (`"yaml-out"`), or CLI flag string (e.g. `"--yaml"` or `"-y"`).
2. **Validation Semantics**
   - Validate mutually exclusive options in `Command.parse_args(ctx, args)` after all parameters are processed (and skip validation during `ctx.resilient_parsing`).
   - An option counts as provided only when its `ParameterSource` is `COMMANDLINE`, `ENVIRONMENT`, or `PROMPT`.
   - Options taking their `DEFAULT` or `DEFAULT_MAP` value must **not** trigger a conflict.
   - Symmetric declaration is not required: declaring `mutually_exclusive=["json"]` on `--yaml` must reject invocations where both `--yaml` and `--json` are supplied, regardless of argument order.
   - When a conflict is detected, raise `click.UsageError` (exit code `2` via `CliRunner`) with a message naming both conflicting options (e.g., `Illegal usage: '--yaml' is mutually exclusive with '--json'.`).
"""

MUTUALLY_EXCLUSIVE_TESTS = '''import click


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
'''


# ---------------------------------------------------------------------------
# Blueprint 3: Command Aliases on click.Group
# ---------------------------------------------------------------------------

def _apply_command_aliases_solution(repo_dir: Path) -> None:
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "        self.commands = commands\n",
        "        self.commands = commands\n        self._aliases: dict[str, str] = {}\n",
    )

    add_cmd_old = '''    def add_command(self, cmd: Command, name: str | None = None) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        self.commands[name] = cmd'''

    add_cmd_new = '''    def add_command(
        self,
        cmd: Command,
        name: str | None = None,
        aliases: cabc.Sequence[str] = (),
    ) -> None:
        """Registers another :class:`Command` with this group.  If the name
        is not provided, the name of the command is used.
        """
        name = name or cmd.name
        if name is None:
            raise TypeError("Command has no name.")
        _check_nested_chain(self, name, cmd, register=True)
        if name in self._aliases:
            raise ValueError(
                f"Command name {name!r} conflicts with an existing alias."
            )
        for alias in aliases:
            if alias == name or alias in self.commands:
                raise ValueError(
                    f"Alias {alias!r} conflicts with a command name."
                )
            existing = self._aliases.get(alias)
            if existing is not None and existing != name:
                raise ValueError(
                    f"Alias {alias!r} is already registered for command {existing!r}."
                )
        self.commands[name] = cmd
        for alias in aliases:
            self._aliases[alias] = name'''

    _replace_once(core_py, add_cmd_old, add_cmd_new)

    cmd_decorator_old = '''        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd)
            return cmd'''
    cmd_decorator_new = '''        aliases = tuple(kwargs.pop("aliases", ()) or ())

        def decorator(f: t.Callable[..., t.Any]) -> Command:
            cmd: Command = command(*args, **kwargs)(f)
            self.add_command(cmd, aliases=aliases)
            return cmd'''
    _replace_once(core_py, cmd_decorator_old, cmd_decorator_new)

    grp_decorator_old = '''        def decorator(f: t.Callable[..., t.Any]) -> Group:
            cmd: Group = group(*args, **kwargs)(f)
            self.add_command(cmd)
            return cmd'''
    grp_decorator_new = '''        aliases = tuple(kwargs.pop("aliases", ()) or ())

        def decorator(f: t.Callable[..., t.Any]) -> Group:
            cmd: Group = group(*args, **kwargs)(f)
            self.add_command(cmd, aliases=aliases)
            return cmd'''
    _replace_once(core_py, grp_decorator_old, grp_decorator_new)

    get_cmd_old = '''    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        """Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        """
        return self.commands.get(cmd_name)'''
    get_cmd_new = '''    def get_command(self, ctx: Context, cmd_name: str) -> Command | None:
        """Given a context and a command name, this returns a :class:`Command`
        object if it exists or returns ``None``.
        """
        if cmd_name in self.commands:
            return self.commands[cmd_name]
        canonical = self._aliases.get(cmd_name)
        if canonical is not None:
            return self.commands.get(canonical)
        return None'''
    _replace_once(core_py, get_cmd_old, get_cmd_new)

    resolve_old = '''        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
        return cmd_name if cmd else None, cmd, args[1:]'''
    resolve_new = '''        if cmd is None and not ctx.resilient_parsing:
            if _split_opt(cmd_name)[0]:
                self.parse_args(ctx, args)
            raise NoSuchCommand(cmd_name, possibilities=self.commands, ctx=ctx)
        resolved_name = self._aliases.get(cmd_name, cmd_name)
        return resolved_name if cmd else None, cmd, args[1:]'''
    _replace_once(core_py, resolve_old, resolve_new)


ALIASES_INSTRUCTION = """# Add Subcommand Aliases to `click.Group`

Add support for registering command aliases on `click.Group` via `add_command`, `@group.command`, and `@group.group`.

## Requirements

1. **Registration API**
   - Update `Group.add_command(self, cmd, name=None, aliases=())` to accept an optional sequence of alias strings.
   - Support passing `aliases=[...]` to `@group.command(...)` and `@group.group(...)`.
   - Maintain a mapping of alias -> canonical command name on the `Group` instance.
2. **Conflict Detection**
   - Raise `ValueError` if an alias equals the target command's own name, collides with an existing command name, collides with an alias already registered for a different command, or if a new command is added whose name collides with an already registered alias.
3. **Resolution & Help Behavior**
   - `Group.get_command(ctx, cmd_name)` resolves both canonical names and registered aliases to the underlying `Command`.
   - `Group.resolve_command(ctx, args)` sets the returned command name (and therefore `ctx.invoked_subcommand`) to the **canonical** command name even when invoked via an alias.
   - `Group.list_commands(ctx)` continues to list only canonical command names (aliases must not appear as duplicate top-level entries in `--help`).
"""

ALIASES_TESTS = r'''import pytest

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

    with pytest.raises(ValueError):
        cli.add_command(other, aliases=["remove"])

    with pytest.raises(ValueError):
        cli.add_command(other, name="rm")
'''


BLUEPRINTS: list[TaskBlueprint] = [
    TaskBlueprint(
        slug="click-duration-param-type",
        title="Add click.Duration and click.DURATION Parameter Type",
        category="types",
        difficulty="medium",
        description="Parse human-readable duration strings (ms, s, m, h, d, w) into timedelta with bounds and shell completion.",
        proposed_symbols=["Duration", "DURATION"],
        instruction_md=DURATION_INSTRUCTION,
        test_filename="test_feature_duration.py",
        test_code=DURATION_TESTS,
        test_node_ids=[
            "tests/test_feature_duration.py::test_duration_basic_and_composite_units",
            "tests/test_feature_duration.py::test_duration_bounds_and_negative_handling",
            "tests/test_feature_duration.py::test_duration_allow_negative_and_passthrough",
            "tests/test_feature_duration.py::test_duration_invalid_inputs_and_constructor_validation",
            "tests/test_feature_duration.py::test_duration_metadata_and_shell_complete",
        ],
        apply_solution=_apply_duration_solution,
    ),
    TaskBlueprint(
        slug="click-mutually-exclusive-options",
        title="Add mutually_exclusive Option Constraint Support",
        category="parsing",
        difficulty="medium",
        description="Support Option(..., mutually_exclusive=[...]) validation across CLI flags, envvars, and prompts.",
        proposed_symbols=[],
        instruction_md=MUTUALLY_EXCLUSIVE_INSTRUCTION,
        test_filename="test_feature_mutually_exclusive.py",
        test_code=MUTUALLY_EXCLUSIVE_TESTS,
        test_node_ids=[
            "tests/test_feature_mutually_exclusive.py::test_mutually_exclusive_flags_reject_both",
            "tests/test_feature_mutually_exclusive.py::test_mutually_exclusive_accepts_flag_string_and_ignores_default",
            "tests/test_feature_mutually_exclusive.py::test_mutually_exclusive_detects_envvar_conflict",
            "tests/test_feature_mutually_exclusive.py::test_mutually_exclusive_resilient_parsing_does_not_fail",
        ],
        apply_solution=_apply_mutually_exclusive_solution,
    ),
    TaskBlueprint(
        slug="click-group-command-aliases",
        title="Add Subcommand Aliases to click.Group",
        category="routing",
        difficulty="medium",
        description="Allow registering subcommand aliases on click.Group with canonical resolution and conflict checking.",
        proposed_symbols=[],
        instruction_md=ALIASES_INSTRUCTION,
        test_filename="test_feature_command_aliases.py",
        test_code=ALIASES_TESTS,
        test_node_ids=[
            "tests/test_feature_command_aliases.py::test_group_command_and_subgroup_aliases",
            "tests/test_feature_command_aliases.py::test_add_command_aliases_and_help_listing",
            "tests/test_feature_command_aliases.py::test_group_alias_conflicts_raise_value_error",
        ],
        apply_solution=_apply_command_aliases_solution,
    ),
]
