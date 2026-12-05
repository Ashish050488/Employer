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
    novelty_markers: tuple[str, ...]
    test_code: str
    apply_solution: Callable[[Path], None]


def _replace_once(file_path: Path, target: str, replacement: str) -> None:
    text = file_path.read_text(encoding="utf-8")
    if target not in text:
        raise RuntimeError(f"Anchor not found in {file_path}: {target[:80]!r}")
    if text.count(target) != 1:
        raise RuntimeError(f"Anchor matched multiple times in {file_path}: {target[:80]!r}")
    file_path.write_text(text.replace(target, replacement, 1), encoding="utf-8", newline="\n")


def _replace_exactly(file_path: Path, target: str, replacement: str, expected_count: int) -> None:
    """Replace every occurrence of ``target`` after asserting how many there are."""
    text = file_path.read_text(encoding="utf-8")
    actual_count = text.count(target)
    if actual_count != expected_count:
        raise RuntimeError(
            f"Anchor expected {expected_count} times in {file_path}, found {actual_count}: "
            f"{target[:80]!r}"
        )
    file_path.write_text(text.replace(target, replacement), encoding="utf-8", newline="\n")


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
   - Support a single leading `+` (and a leading `-` only when `allow_negative=True`). The sign applies to the whole expression, so `"-1m30s"` is minus 90 seconds. Reject a leading `-` when `allow_negative=False` via `self.fail(...)` (`click.BadParameter`; exit code `2` on the command line).
   - Reject empty strings, unknown units, trailing garbage, or values that are neither `str` nor `timedelta` (for example the integer `5`) via `self.fail(...)`.
   - Enforce `min_seconds` and `max_seconds` (inclusive) against `result.total_seconds()`, calling `self.fail(...)` when out of bounds. This also applies to `timedelta` values passed in directly.
4. **Click Integration**
   - `get_metavar` returns `"DURATION"`.
   - `to_info_dict` includes `"min_seconds"`, `"max_seconds"`, and `"allow_negative"` (in addition to the keys every `ParamType` already reports, such as `"name"`).
   - `shell_complete(ctx, param, incomplete)` returns one `click.shell_completion.CompletionItem` for each of the fixed suggestions `500ms`, `5s`, `30s`, `5m`, `1h`, `24h` (in that order) whose text starts with `incomplete`.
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
   - Add `mutually_exclusive: Sequence[str] | None = None` to `Option.__init__` (and therefore `@click.option(...)`) and store it on the option as `self.mutually_exclusive`, always as a `tuple[str, ...]` (`()` when `None` is given).
   - `Option.to_info_dict()` output must stay unchanged (do not add new keys); existing tooling compares it exactly.
   - Each entry in `mutually_exclusive` identifies another option of the same command by its Python parameter `name` (e.g. `"yaml_out"`), the same name in kebab-case (`"yaml-out"`), or any of its CLI flag strings, including short flags and the secondary flags of a boolean switch (e.g. `"--yaml"`, `"-y"`, or `"--no-color"` for `--color/--no-color`).
   - A reference identifies the whole option: using **any** of that option's flags on the command line counts as providing it.
   - References that match no parameter of the command, or that refer to the declaring option itself, are ignored.
2. **Validation Semantics**
   - Validate mutually exclusive options in `Command.parse_args(ctx, args)` after all parameters are processed (and skip validation during `ctx.resilient_parsing`).
   - An option counts as provided only when its `ParameterSource` is `COMMANDLINE`, `ENVIRONMENT`, or `PROMPT`.
   - Options taking their `DEFAULT` or `DEFAULT_MAP` value must **not** trigger a conflict.
   - Symmetric declaration is not required: declaring `mutually_exclusive=["json"]` on `--yaml` must reject invocations where both `--yaml` and `--json` are supplied, regardless of argument order.
   - When a conflict is detected, raise `click.UsageError` (exit code `2` via `CliRunner`). The message must contain the words `mutually exclusive` and name both options by their first declared flag (`option.opts[0]`), for example `Illegal usage: '--yaml' is mutually exclusive with '--json'.`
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

    prompted = runner.invoke(cli, ["--anonymous"], input="bob\\n")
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
   - All checks run before anything is registered: a call that raises leaves the group unchanged (the command and none of its aliases are added).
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
'''


# ---------------------------------------------------------------------------
# Blueprint 4: Grouped option sections in --help output (formatting)
# ---------------------------------------------------------------------------

def _apply_help_sections_solution(repo_dir: Path) -> None:
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        **attrs: t.Any,\n",
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n"
        "        help_section: str | None = None,\n        **attrs: t.Any,\n",
    )
    _replace_once(
        core_py,
        "        self.show_envvar = show_envvar\n",
        "        self.show_envvar = show_envvar\n\n"
        "        if help_section is not None and (\n"
        "            not isinstance(help_section, str) or not help_section.strip()\n"
        "        ):\n"
        "            raise ValueError(\"'help_section' must be a non-empty string or None.\")\n"
        "        self.help_section = help_section\n",
    )
    _replace_once(
        core_py,
        '''        opts = []
        for param in self.get_params(ctx):
            rv = param.get_help_record(ctx)
            if rv is not None and not isinstance(param, Argument):
                opts.append(rv)

        if opts:
            with formatter.section(_("Options")):
                formatter.write_dl(opts)
''',
        '''        opts = []
        sections: dict[str, list[tuple[str, str]]] = {}
        for param in self.get_params(ctx):
            rv = param.get_help_record(ctx)
            if rv is None or isinstance(param, Argument):
                continue
            section_name = getattr(param, "help_section", None)
            if section_name:
                sections.setdefault(section_name, []).append(rv)
            else:
                opts.append(rv)

        if opts:
            with formatter.section(_("Options")):
                formatter.write_dl(opts)

        for section_name, records in sections.items():
            with formatter.section(section_name):
                formatter.write_dl(records)
''',
    )


HELP_SECTIONS_INSTRUCTION = """# Group Options into Named Sections in `--help` Output

Large command-line tools are hard to read when every option is listed under a single
`Options:` heading. Add a way to group options into named help sections.

## Requirements

1. **Option Parameter**
   - Add `help_section: str | None = None` to `click.Option.__init__` (and therefore to
     `@click.option(...)`). Store it on the option as `self.help_section`.
   - Passing an empty or whitespace-only string (or a non-string value) must raise
     `ValueError` when the option is constructed.
   - `Option.to_info_dict()` output must stay unchanged (do not add new keys); existing
     tooling compares it exactly.
2. **Help Rendering (`Command.format_options`)**
   - Options without a `help_section` (including the automatic `--help` option) stay in
     the regular `Options:` section, which is rendered first.
   - Every distinct `help_section` value is rendered as its own section whose heading is
     the section name followed by a colon (for example `Network:`), after `Options:`.
   - Sections appear in the order in which their first visible option is declared on
     the command (the order of `command.params`, which for decorators is top to bottom);
     options inside a section keep their declaration order.
   - Hidden options never appear, and a section whose options are all hidden must not
     produce a heading.
   - If every visible option has a section, the plain `Options:` section still contains
     `--help`.
   - For a `click.Group`, all option sections are rendered before the `Commands:` section.
3. **Compatibility**
   - Commands that do not use `help_section` must render exactly as before.
"""

HELP_SECTIONS_TESTS = '''import pytest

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
'''


# ---------------------------------------------------------------------------
# Blueprint 5: Bounded retries for interactive prompts (termui)
# ---------------------------------------------------------------------------

def _apply_prompt_max_attempts_solution(repo_dir: Path) -> None:
    termui_py = repo_dir / "src" / "click" / "termui.py"
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_exactly(
        termui_py,
        "    err: bool = False,\n    show_choices: bool = True,\n)",
        "    err: bool = False,\n    show_choices: bool = True,\n    max_attempts: int | None = None,\n)",
        expected_count=3,
    )
    _replace_once(
        termui_py,
        "    if value_proc is None:\n        value_proc = convert_type(type, default)\n",
        "    failed_attempts = _validate_max_attempts(max_attempts)\n\n"
        "    def register_failed_attempt() -> None:\n"
        "        failed_attempts[0] += 1\n"
        "        if max_attempts is not None and failed_attempts[0] >= max_attempts:\n"
        '            echo(_("Error: Too many invalid attempts."), err=err)\n'
        "            raise Abort()\n\n"
        "    if value_proc is None:\n        value_proc = convert_type(type, default)\n",
    )
    _replace_once(
        termui_py,
        '            echo(_("Error: {message}").format(message=message), err=err)\n            continue\n',
        '            echo(_("Error: {message}").format(message=message), err=err)\n'
        "            register_failed_attempt()\n            continue\n",
    )
    _replace_once(
        termui_py,
        '        echo(_("Error: The two entered values do not match."), err=err)\n',
        '        echo(_("Error: The two entered values do not match."), err=err)\n'
        "        register_failed_attempt()\n",
    )
    _replace_once(
        termui_py,
        "    show_default: bool = True,\n    err: bool = False,\n) -> bool:\n",
        "    show_default: bool = True,\n    err: bool = False,\n    max_attempts: int | None = None,\n) -> bool:\n",
    )
    _replace_once(
        termui_py,
        "    prompt = _build_prompt(\n        text,\n        prompt_suffix,\n        show_default,\n"
        '        "y/n" if default is None',
        "    failed_attempts = _validate_max_attempts(max_attempts)\n"
        "    prompt = _build_prompt(\n        text,\n        prompt_suffix,\n        show_default,\n"
        '        "y/n" if default is None',
    )
    _replace_once(
        termui_py,
        '            echo(_("Error: invalid input"), err=err)\n            continue\n',
        '            echo(_("Error: invalid input"), err=err)\n'
        "            failed_attempts[0] += 1\n"
        "            if max_attempts is not None and failed_attempts[0] >= max_attempts:\n"
        '                echo(_("Error: Too many invalid attempts."), err=err)\n'
        "                raise Abort()\n"
        "            continue\n",
    )
    _replace_once(
        termui_py,
        "@t.overload\ndef prompt(\n    text: str,\n    default: str | None = None,\n",
        "def _validate_max_attempts(max_attempts: int | None) -> list[int]:\n"
        "    if max_attempts is not None and (\n"
        "        isinstance(max_attempts, bool)\n"
        "        or not isinstance(max_attempts, int)\n"
        "        or max_attempts < 1\n"
        "    ):\n"
        "        raise ValueError(\"'max_attempts' must be a positive integer or None.\")\n"
        "    return [0]\n\n\n"
        "@t.overload\ndef prompt(\n    text: str,\n    default: str | None = None,\n",
    )

    _replace_once(
        core_py,
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        **attrs: t.Any,\n",
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n"
        "        prompt_max_attempts: int | None = None,\n        **attrs: t.Any,\n",
    )
    _replace_once(
        core_py,
        "        self.show_envvar = show_envvar\n",
        "        self.show_envvar = show_envvar\n        self.prompt_max_attempts = prompt_max_attempts\n",
    )
    _replace_once(
        core_py,
        "            return confirm(self.prompt, default)\n",
        "            return confirm(\n"
        "                self.prompt, default, max_attempts=self.prompt_max_attempts\n"
        "            )\n",
    )
    _replace_once(
        core_py,
        "            confirmation_prompt=self.confirmation_prompt,\n"
        "            value_proc=lambda x: self.process_value(ctx, x),\n",
        "            confirmation_prompt=self.confirmation_prompt,\n"
        "            value_proc=lambda x: self.process_value(ctx, x),\n"
        "            max_attempts=self.prompt_max_attempts,\n",
    )


PROMPT_MAX_ATTEMPTS_INSTRUCTION = """# Bound the Number of Invalid Answers Accepted by Interactive Prompts

`click.prompt()` and `click.confirm()` currently re-ask forever when the user types an
invalid value. Unattended scripts and kiosks need a way to give up after a fixed number
of invalid answers.

## Requirements

1. **`click.prompt(..., max_attempts=None)`**
   - Add a keyword parameter `max_attempts: int | None = None`.
   - `None` keeps today's behaviour (unlimited retries).
   - Each answer that fails type conversion / `value_proc` counts as one failed attempt.
     The usual `Error: ...` message for that answer is still printed.
   - When `confirmation_prompt` is enabled, a confirmation that does not match also
     counts as one failed attempt (after the usual mismatch error message).
   - Empty input that is re-asked because there is no default does **not** count.
   - When the number of failed attempts reaches `max_attempts`, print
     `Error: Too many invalid attempts.` (to the same stream as other prompt errors) and
     raise `click.Abort`. Inside a command this surfaces as exit code `1` with
     `Aborted!`.
2. **`click.confirm(..., max_attempts=None)`**
   - Same parameter and semantics: each answer that is not a recognised yes/no answer
     counts as a failed attempt.
3. **Validation**
   - `max_attempts` must be `None` or an integer `>= 1` (booleans are rejected). Any
     other value raises `ValueError` as soon as `prompt()` / `confirm()` is called,
     before any input is read.
4. **Options**
   - Add `prompt_max_attempts: int | None = None` to `click.Option` and store it as
     `self.prompt_max_attempts`. When the option prompts (including the yes/no
     confirmation used for boolean flags) the value is forwarded as `max_attempts`.
   - `Option.to_info_dict()` output must stay unchanged (do not add new keys); existing
     tooling compares it exactly.
"""

PROMPT_MAX_ATTEMPTS_TESTS = '''import pytest

import click


def test_prompt_aborts_after_max_attempts(runner):
    @click.command()
    def cli():
        value = click.prompt("Port", type=int, max_attempts=2)
        click.echo(f"port={value}")

    result = runner.invoke(cli, input="abc\\nxyz\\n42\\n")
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

    result = runner.invoke(cli, input="\\n\\nabc\\n\\n7\\n")
    assert result.exit_code == 0, result.output
    assert "port=7" in result.output
    assert "Too many invalid attempts." not in result.output


def test_prompt_confirmation_mismatch_counts_as_attempt(runner):
    @click.command()
    def cli():
        value = click.prompt("Password", confirmation_prompt=True, max_attempts=2)
        click.echo(f"value={value}")

    result = runner.invoke(cli, input="one\\ntwo\\nthree\\nfour\\n")
    assert result.exit_code == 1
    assert result.output.count("The two entered values do not match.") == 2
    assert "Too many invalid attempts." in result.output


def test_confirm_max_attempts(runner):
    @click.command()
    def cli():
        answer = click.confirm("Continue?", max_attempts=2)
        click.echo(f"answer={answer}")

    aborted = runner.invoke(cli, input="maybe\\nperhaps\\ny\\n")
    assert aborted.exit_code == 1
    assert aborted.output.count("Error: invalid input") == 2
    assert "Too many invalid attempts." in aborted.output

    accepted = runner.invoke(cli, input="maybe\\ny\\n")
    assert accepted.exit_code == 0
    assert "answer=True" in accepted.output


def test_option_prompt_max_attempts_and_validation(runner):
    @click.command()
    @click.option("--count", type=int, prompt=True, prompt_max_attempts=3)
    @click.option("--force", is_flag=True, prompt=True, prompt_max_attempts=1)
    def cli(count, force):
        click.echo(f"count={count} force={force}")

    exhausted = runner.invoke(cli, input="a\\nb\\nc\\n")
    assert exhausted.exit_code == 1
    assert exhausted.output.count("is not a valid integer") == 3
    assert "Too many invalid attempts." in exhausted.output

    flag_exhausted = runner.invoke(cli, input="5\\nnope\\n")
    assert flag_exhausted.exit_code == 1
    assert "Too many invalid attempts." in flag_exhausted.output

    ok = runner.invoke(cli, input="x\\n5\\ny\\n")
    assert ok.exit_code == 0, ok.output
    assert "count=5 force=True" in ok.output

    for bad_value in [0, -1, True, 1.5]:
        with pytest.raises(ValueError):
            click.prompt("Value", max_attempts=bad_value)
        with pytest.raises(ValueError):
            click.confirm("Value?", max_attempts=bad_value)
'''


# ---------------------------------------------------------------------------
# Blueprint 6: Read option values from files named by <ENVVAR>_FILE (environment)
# ---------------------------------------------------------------------------

def _apply_envvar_file_solution(repo_dir: Path) -> None:
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n        **attrs: t.Any,\n",
        "        show_envvar: bool = False,\n        deprecated: bool | str = False,\n"
        "        envvar_file: bool = False,\n        **attrs: t.Any,\n",
    )
    _replace_once(
        core_py,
        "        self.show_envvar = show_envvar\n",
        "        self.show_envvar = show_envvar\n        self.envvar_file = envvar_file\n",
    )
    _replace_once(
        core_py,
        "        rv = super().resolve_envvar_value(ctx)\n\n        if rv is not None:\n            return rv\n\n"
        "        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:\n",
        "        if self.envvar_file:\n"
        "            return self._resolve_envvar_or_file_value(ctx)\n\n"
        "        rv = super().resolve_envvar_value(ctx)\n\n        if rv is not None:\n            return rv\n\n"
        "        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:\n",
    )
    _replace_once(
        core_py,
        "    def value_from_envvar(self, ctx: Context) -> t.Any:\n"
        '        """For :class:`Option`, this method processes',
        '''    def _candidate_envvar_names(self, ctx: Context) -> list[str]:
        names: list[str] = []
        if self.envvar:
            if isinstance(self.envvar, str):
                names.append(self.envvar)
            else:
                names.extend(self.envvar)
        if self.allow_from_autoenv and ctx.auto_envvar_prefix is not None and self.name:
            names.append(f"{ctx.auto_envvar_prefix}_{self.name.upper()}")
        return names

    def _resolve_envvar_or_file_value(self, ctx: Context) -> str | None:
        for name in self._candidate_envvar_names(ctx):
            direct_value = os.environ.get(name)
            if direct_value:
                return direct_value

            file_variable = f"{name}_FILE"
            file_path = os.environ.get(file_variable)
            if not file_path:
                continue

            try:
                with open(file_path, encoding="utf-8") as file_handle:
                    content = file_handle.read()
            except OSError as error:
                raise BadParameter(
                    _(
                        "Could not read file {path!r} named by environment"
                        " variable {variable}: {error}"
                    ).format(path=file_path, variable=file_variable, error=error),
                    ctx=ctx,
                    param=self,
                ) from error

            if content.endswith("\\r\\n"):
                content = content[:-2]
            elif content.endswith("\\n"):
                content = content[:-1]

            if content:
                return content

        return None

    def value_from_envvar(self, ctx: Context) -> t.Any:
        """For :class:`Option`, this method processes''',
    )


ENVVAR_FILE_INSTRUCTION = """# Load Option Values from Files Named by `<ENVVAR>_FILE`

Container platforms (Docker secrets, Kubernetes) commonly mount secrets as files and
expose the *path* through an environment variable such as `DATABASE_PASSWORD_FILE`.
Add opt-in support for this convention to `click.Option`.

## Requirements

1. **Option Parameter**
   - Add `envvar_file: bool = False` to `click.Option.__init__` (and `@click.option`).
     Store it as `self.envvar_file`. `Option.to_info_dict()` output must stay unchanged
     (do not add new keys); existing tooling compares it exactly.
   - When `envvar_file` is `False`, environment variable handling is unchanged.
2. **Resolution Rules (when `envvar_file=True`)**
   - Candidate environment variable names are, in order: the option's `envvar` value(s)
     (a single string or a sequence), followed by the automatic
     `<auto_envvar_prefix>_<NAME>` variable (option name upper-cased) when auto env vars
     apply to the option.
   - For each candidate `NAME`, in order:
     - if `NAME` is set to a non-empty value, that value is used;
     - otherwise (`NAME` unset or empty), if `NAME_FILE` is set to a non-empty path, the
       file is read as UTF-8 text, exactly one trailing line ending (`\\n` or `\\r\\n`)
       is removed (further line endings are kept), and the result is used unless it is
       empty (an empty file is treated like an unset variable and resolution continues
       with the next candidate).
   - The first candidate that yields a value wins, so a file named by an earlier
     candidate's `NAME_FILE` takes precedence over a later candidate's direct value.
   - A value read from a file is reported as `ParameterSource.ENVIRONMENT` and goes
     through the option's normal type conversion.
   - If `NAME_FILE` points to a file that cannot be read, fail with `click.BadParameter`
     (exit code `2`) whose message contains the name of the `NAME_FILE` variable.
   - Values given on the command line still take precedence over all environment input.
"""

ENVVAR_FILE_TESTS = '''import click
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
    secret_file.write_bytes(b"s3cret value\\n")

    result = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(secret_file)})
    assert result.exit_code == 0, result.output
    assert result.output.strip() == "token=s3cret value source=ENVIRONMENT"

    crlf_file = tmp_path / "crlf.txt"
    crlf_file.write_bytes(b"line-one\\r\\n")
    crlf = runner.invoke(_build_cli(), [], env={"APP_TOKEN_FILE": str(crlf_file)})
    assert "token=line-one source=ENVIRONMENT" in crlf.output


def test_envvar_file_precedence_rules(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_text("from-file\\n", encoding="utf-8")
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
    port_file.write_text("8080\\n", encoding="utf-8")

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
    secret_file.write_bytes(b"abc\\n\\n")

    @click.command()
    @click.option("--token", envvar=["FIRST_TOKEN", "SECOND_TOKEN"], envvar_file=True)
    def cli(token):
        click.echo(f"token={token!r}")

    empty_direct = runner.invoke(
        cli, [], env={"FIRST_TOKEN": "", "FIRST_TOKEN_FILE": str(secret_file)}
    )
    assert empty_direct.exit_code == 0, empty_direct.output
    assert "token='abc\\\\n'" in empty_direct.output

    first_wins = runner.invoke(
        cli, [], env={"FIRST_TOKEN_FILE": str(secret_file), "SECOND_TOKEN": "second"}
    )
    assert "token='abc\\\\n'" in first_wins.output

    second_only = runner.invoke(cli, [], env={"SECOND_TOKEN": "second"})
    assert "token='second'" in second_only.output


def test_envvar_file_is_opt_in(runner, tmp_path):
    secret_file = tmp_path / "token.txt"
    secret_file.write_text("ignored\\n", encoding="utf-8")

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
'''


# ---------------------------------------------------------------------------
# Blueprint 7: Emulated terminal size for CliRunner (testing)
# ---------------------------------------------------------------------------

def _apply_runner_terminal_size_solution(repo_dir: Path) -> None:
    testing_py = repo_dir / "src" / "click" / "testing.py"

    _replace_once(
        testing_py,
        "class EchoingStdin:\n",
        '''def _check_terminal_size(terminal_size: t.Any) -> tuple[int, int] | None:
    """Validate a ``(columns, lines)`` pair and return it as a tuple."""
    if terminal_size is None:
        return None

    message = (
        "'terminal_size' must be None or a (columns, lines) pair of positive integers."
    )

    try:
        columns, lines = terminal_size
    except (TypeError, ValueError):
        raise ValueError(message) from None

    for size in (columns, lines):
        if isinstance(size, bool) or not isinstance(size, int) or size < 1:
            raise ValueError(message)

    return columns, lines


class EchoingStdin:
''',
    )
    _replace_once(
        testing_py,
        '        capture: CaptureMode = "sys",\n    ) -> None:\n',
        '        capture: CaptureMode = "sys",\n'
        "        terminal_size: tuple[int, int] | None = None,\n"
        "    ) -> None:\n",
    )
    _replace_once(
        testing_py,
        "        self.capture = capture\n",
        "        self.capture = capture\n"
        "        self.terminal_size = _check_terminal_size(terminal_size)\n",
    )
    _replace_once(
        testing_py,
        "        color: bool = False,\n    ) -> cabc.Generator[tuple[io.BytesIO, io.BytesIO, io.BytesIO]]:\n",
        "        color: bool = False,\n"
        "        terminal_size: tuple[int, int] | None = None,\n"
        "    ) -> cabc.Generator[tuple[io.BytesIO, io.BytesIO, io.BytesIO]]:\n",
    )
    _replace_once(
        testing_py,
        "        bytes_input = make_input_stream(input, self.charset)\n        echo_input = None\n",
        "        import shutil\n\n"
        "        size = _check_terminal_size(terminal_size)\n"
        "        if size is None:\n"
        "            size = self.terminal_size\n\n"
        "        bytes_input = make_input_stream(input, self.charset)\n        echo_input = None\n",
    )
    _replace_once(
        testing_py,
        "        formatting.FORCED_WIDTH = 80\n\n        env = self.make_env(env)\n",
        "        formatting.FORCED_WIDTH = 80 if size is None else size[0]\n\n"
        "        env = self.make_env(env)\n\n"
        "        old_get_terminal_size = shutil.get_terminal_size\n\n"
        "        if size is not None:\n"
        '            env = {"COLUMNS": str(size[0]), "LINES": str(size[1]), **env}\n'
        "            fixed_size = os.terminal_size(size)\n\n"
        "            def get_fixed_terminal_size(\n"
        "                fallback: tuple[int, int] = (80, 24),\n"
        "            ) -> os.terminal_size:\n"
        "                return fixed_size\n\n"
        "            shutil.get_terminal_size = get_fixed_terminal_size\n",
    )
    _replace_once(
        testing_py,
        "            formatting.FORCED_WIDTH = old_forced_width\n",
        "            formatting.FORCED_WIDTH = old_forced_width\n"
        "            shutil.get_terminal_size = old_get_terminal_size\n",
    )
    _replace_once(
        testing_py,
        "        color: bool = False,\n        **extra: t.Any,\n    ) -> Result:\n",
        "        color: bool = False,\n"
        "        terminal_size: tuple[int, int] | None = None,\n"
        "        **extra: t.Any,\n    ) -> Result:\n",
    )
    _replace_once(
        testing_py,
        "        exc_info = None\n        if catch_exceptions is None:\n",
        "        _check_terminal_size(terminal_size)\n"
        "        exc_info = None\n        if catch_exceptions is None:\n",
    )
    _replace_once(
        testing_py,
        "        with self.isolation(input=input, env=env, color=color) as outstreams:\n",
        "        with self.isolation(\n"
        "            input=input, env=env, color=color, terminal_size=terminal_size\n"
        "        ) as outstreams:\n",
    )


RUNNER_TERMINAL_SIZE_INSTRUCTION = """# Emulate a Fixed Terminal Size in `click.testing.CliRunner`

Output that depends on the terminal size is hard to test with `CliRunner`: help pages
are always laid out for 80 columns, and code that asks `shutil.get_terminal_size()`
sees whatever terminal happens to run the test suite. Passing `terminal_width` to each
`invoke()` call only reaches the help formatter. Add a runner-level setting that makes
an invocation behave as if it ran in a terminal of a chosen size.

## Requirements

1. **`CliRunner(..., terminal_size=None)`**
   - Add a keyword parameter `terminal_size: tuple[int, int] | None = None` to
     `CliRunner.__init__`, meaning `(columns, lines)`. Store it as
     `self.terminal_size`, always as a `tuple` (a list such as `[80, 24]` becomes
     `(80, 24)`), or `None`.
   - A value other than `None` must be a pair of exactly two `int` values, each `>= 1`.
     Booleans, floats, strings and pairs of the wrong length are rejected. An invalid
     value raises `ValueError` from the constructor.
2. **Per-call override**
   - `CliRunner.invoke(...)` and `CliRunner.isolation(...)` accept the same keyword
     `terminal_size` (default `None`). When it is not `None` it replaces the runner's
     value for that call only; when it is `None` the runner's value is used.
   - `invoke()` validates it the same way and raises `ValueError` directly (the error
     is not captured into the `Result`). The keyword is never forwarded to
     `Command.main()`.
3. **Effect while the isolation is active** (only when an effective size
   `(columns, lines)` is set)
   - `shutil.get_terminal_size()` returns `os.terminal_size((columns, lines))`, with or
     without a `fallback` argument. The function is looked up as an attribute of the
     `shutil` module, so code that calls `shutil.get_terminal_size()` sees the size.
   - The environment variables `COLUMNS` and `LINES` are set to `str(columns)` and
     `str(lines)`. A value for `COLUMNS` or `LINES` given explicitly through the
     runner's `env` or the call's `env` wins over these defaults.
   - Help pages are laid out for `columns` instead of the runner's usual fixed 80
     columns: the output is identical to invoking the same command with the context
     setting `terminal_width=columns` on a runner without `terminal_size`. A
     `terminal_width` given to the context explicitly still takes precedence.
4. **Restoration and defaults**
   - When the isolation ends, normally or because the command raised, the original
     `shutil.get_terminal_size`, the previous values (or absence) of `COLUMNS` and
     `LINES`, and the help formatter width are all restored.
   - With no effective size, behaviour is unchanged: help is laid out for 80 columns,
     `shutil.get_terminal_size` is not replaced, and `COLUMNS`/`LINES` are not set.
"""

RUNNER_TERMINAL_SIZE_TESTS = '''import os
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
'''


# ---------------------------------------------------------------------------
# Blueprint 8: Parameter sources for Context.invoke / Context.forward (context)
# ---------------------------------------------------------------------------

def _apply_invoke_parameter_source_solution(repo_dir: Path) -> None:
    core_py = repo_dir / "src" / "click" / "core.py"

    _replace_once(
        core_py,
        '    COMMANDLINE = enum.auto()\n    """The value was provided by the command line args."""\n',
        '    COMMANDLINE = enum.auto()\n    """The value was provided by the command line args."""\n'
        "    INVOKE = enum.auto()\n"
        '    """The value was passed by code through :meth:`Context.invoke` or\n'
        '    :meth:`Context.forward`."""\n',
    )

    invoke_body_old = '''        if isinstance(callback, Command):
            other_cmd = callback

            if other_cmd.callback is None:
                raise TypeError(
                    "The given command does not have a callback that can be invoked."
                )
            else:
                callback = t.cast("t.Callable[..., V]", other_cmd.callback)

            ctx = self._make_sub_context(other_cmd)

            for param in other_cmd.params:
                if param.name not in kwargs and param.expose_value:
                    default_value = param.get_default(ctx)
                    # We explicitly hide the :attr:`UNSET` value to the user, as we
                    # choose to make it an implementation detail. And because ``invoke``
                    # has been designed as part of Click public API, we return ``None``
                    # instead.
                    if default_value is UNSET:
                        default_value = None
                    kwargs[param.name] = param.type_cast_value(ctx, default_value)

            # Track all kwargs as params, so that forward() will pass
            # them on in subsequent calls.
            ctx.params.update(kwargs)
        else:
            ctx = self

        with augment_usage_errors(self), ctx:
            return callback(*args, **kwargs)
'''
    invoke_body_new = '''        if isinstance(callback, Command):
            return self._invoke_command(callback, args, kwargs, {})

        with augment_usage_errors(self), self:
            return callback(*args, **kwargs)

    def _invoke_command(
        self,
        other_cmd: Command,
        args: tuple[t.Any, ...],
        kwargs: dict[str, t.Any],
        inherited_sources: cabc.Mapping[str, ParameterSource],
    ) -> t.Any:
        """Invoke ``other_cmd`` in a new sub-context and record where each of
        its parameter values came from.
        """
        if other_cmd.callback is None:
            raise TypeError(
                "The given command does not have a callback that can be invoked."
            )

        callback = other_cmd.callback
        ctx = self._make_sub_context(other_cmd)

        for name in kwargs:
            ctx.set_parameter_source(
                name, inherited_sources.get(name, ParameterSource.INVOKE)
            )

        for param in other_cmd.params:
            if param.name not in kwargs and param.expose_value:
                if ctx._default_map_has(param.name):
                    ctx.set_parameter_source(param.name, ParameterSource.DEFAULT_MAP)
                else:
                    ctx.set_parameter_source(param.name, ParameterSource.DEFAULT)

                default_value = param.get_default(ctx)
                # We explicitly hide the :attr:`UNSET` value to the user, as we
                # choose to make it an implementation detail. And because ``invoke``
                # has been designed as part of Click public API, we return ``None``
                # instead.
                if default_value is UNSET:
                    default_value = None
                kwargs[param.name] = param.type_cast_value(ctx, default_value)

        # Track all kwargs as params, so that forward() will pass
        # them on in subsequent calls.
        ctx.params.update(kwargs)

        with augment_usage_errors(self), ctx:
            return callback(*args, **kwargs)
'''
    _replace_once(core_py, invoke_body_old, invoke_body_new)

    forward_old = '''        for param in self.params:
            if param not in kwargs:
                kwargs[param] = self.params[param]

        return self.invoke(cmd, *args, **kwargs)
'''
    forward_new = '''        inherited_sources: dict[str, ParameterSource] = {}

        for param in self.params:
            if param not in kwargs:
                kwargs[param] = self.params[param]
                source = self.get_parameter_source(param)

                if source is not None:
                    inherited_sources[param] = source

        return self._invoke_command(cmd, args, kwargs, inherited_sources)
'''
    _replace_once(core_py, forward_old, forward_new)


INVOKE_PARAMETER_SOURCE_INSTRUCTION = """# Record Parameter Sources for Commands Run with `Context.invoke` and `Context.forward`

Commands often branch on *where* a value came from, for example
`ctx.get_parameter_source("force")` to tell an explicit `--force` from its default.
When the same command is reused programmatically through `ctx.invoke(other_command, ...)`
or `ctx.forward(other_command)`, the new context records no sources at all, so
`get_parameter_source()` returns `None` for every parameter. Extend Click so that
programmatic invocation records a meaningful source for every value.

## Requirements

1. **New `ParameterSource` member**
   - Add `ParameterSource.INVOKE`, meaning "the value was passed by code through
     `Context.invoke` or `Context.forward`". It is available as
     `click.ParameterSource.INVOKE` and `click.core.ParameterSource.INVOKE`.
   - Members keep the "most explicit first" ordering, with `INVOKE` placed directly
     after `COMMANDLINE`: iterating the enum yields `PROMPT`, `COMMANDLINE`, `INVOKE`,
     `ENVIRONMENT`, `DEFAULT_MAP`, `DEFAULT`. Comparisons follow this order (for
     example `ParameterSource.INVOKE < ParameterSource.DEFAULT_MAP`).
2. **`ctx.invoke(command, *args, **kwargs)` with a `click.Command`**
   - In the new sub-context created for `command`, `get_parameter_source(name)` reports:
     - `INVOKE` for every name passed as a keyword argument (whether or not it is a
       parameter of `command`);
     - for each parameter of `command` (with `expose_value=True`) that was not passed and
       is therefore filled in from its default: `DEFAULT_MAP` if the sub-context's
       `default_map` provides the value, otherwise `DEFAULT`.
   - The returned value and the values passed to the callback are unchanged.
3. **`ctx.forward(command, *args, **kwargs)`**
   - Values that `forward` copies from the current context's `params` keep the source
     the current context records for that name (for example `COMMANDLINE`,
     `ENVIRONMENT`, `DEFAULT`, or `INVOKE` if the current context was itself invoked).
     If the current context records no source for a copied name, `INVOKE` is used.
   - Keyword arguments passed to `forward` explicitly override copied values and are
     reported as `INVOKE`.
   - Parameters of `command` that are neither copied nor passed follow the default rules
     of requirement 2.
4. **Unchanged behaviour**
   - `ctx.invoke(callback_function, ...)` with a plain callable (not a `Command`) does
     not record any parameter sources.
   - The calling context's own parameter sources are never modified by `invoke` or
     `forward`.
   - Invoking or forwarding to a `Command` whose `callback` is `None` still raises
     `TypeError`.
   - Normal command-line parsing keeps reporting `PROMPT`, `COMMANDLINE`,
     `ENVIRONMENT`, `DEFAULT_MAP` and `DEFAULT` exactly as before.
"""

INVOKE_PARAMETER_SOURCE_TESTS = '''import pytest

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
'''


BLUEPRINTS: list[TaskBlueprint] = [
    TaskBlueprint(
        slug="click-duration-param-type",
        title="Add click.Duration and click.DURATION Parameter Type",
        category="types",
        difficulty="medium",
        description="Parse human-readable duration strings (ms, s, m, h, d, w) into timedelta with bounds and shell completion.",
        proposed_symbols=["Duration", "DURATION"],
        novelty_markers=("class Duration(", "DURATION:"),
        instruction_md=DURATION_INSTRUCTION,
        test_code=DURATION_TESTS,
        apply_solution=_apply_duration_solution,
    ),
    TaskBlueprint(
        slug="click-mutually-exclusive-options",
        title="Add mutually_exclusive Option Constraint Support",
        category="parsing",
        difficulty="medium",
        description="Support Option(..., mutually_exclusive=[...]) validation across CLI flags, envvars, and prompts.",
        proposed_symbols=[],
        novelty_markers=("mutually_exclusive",),
        instruction_md=MUTUALLY_EXCLUSIVE_INSTRUCTION,
        test_code=MUTUALLY_EXCLUSIVE_TESTS,
        apply_solution=_apply_mutually_exclusive_solution,
    ),
    TaskBlueprint(
        slug="click-group-command-aliases",
        title="Add Subcommand Aliases to click.Group",
        category="routing",
        difficulty="medium",
        description="Allow registering subcommand aliases on click.Group with canonical resolution and conflict checking.",
        proposed_symbols=[],
        novelty_markers=("aliases",),
        instruction_md=ALIASES_INSTRUCTION,
        test_code=ALIASES_TESTS,
        apply_solution=_apply_command_aliases_solution,
    ),
    TaskBlueprint(
        slug="click-help-option-sections",
        title="Group Options into Named Sections in --help Output",
        category="formatting",
        difficulty="medium",
        description="Render options with a help_section into their own titled help sections after Options, in declaration order.",
        proposed_symbols=[],
        novelty_markers=("help_section",),
        instruction_md=HELP_SECTIONS_INSTRUCTION,
        test_code=HELP_SECTIONS_TESTS,
        apply_solution=_apply_help_sections_solution,
    ),
    TaskBlueprint(
        slug="click-prompt-max-attempts",
        title="Bound the Number of Invalid Answers Accepted by Interactive Prompts",
        category="termui",
        difficulty="medium",
        description="Add max_attempts to click.prompt and click.confirm (and prompt_max_attempts to Option) that aborts after repeated invalid input.",
        proposed_symbols=[],
        novelty_markers=("max_attempts",),
        instruction_md=PROMPT_MAX_ATTEMPTS_INSTRUCTION,
        test_code=PROMPT_MAX_ATTEMPTS_TESTS,
        apply_solution=_apply_prompt_max_attempts_solution,
    ),
    TaskBlueprint(
        slug="click-envvar-file-values",
        title="Load Option Values from Files Named by ENVVAR_FILE",
        category="environment",
        difficulty="medium",
        description="Opt-in Option(envvar_file=True) reading secrets from files whose path is given by <NAME>_FILE environment variables.",
        proposed_symbols=[],
        novelty_markers=("envvar_file", '_FILE"'),
        instruction_md=ENVVAR_FILE_INSTRUCTION,
        test_code=ENVVAR_FILE_TESTS,
        apply_solution=_apply_envvar_file_solution,
    ),
    TaskBlueprint(
        slug="click-runner-terminal-size",
        title="Emulate a Fixed Terminal Size in CliRunner",
        category="testing",
        difficulty="medium",
        description="CliRunner(terminal_size=(columns, lines)) that patches shutil.get_terminal_size, COLUMNS/LINES and help width per runner or per invoke, then restores them.",
        proposed_symbols=[],
        novelty_markers=("self.terminal_size", "terminal_size: tuple"),
        instruction_md=RUNNER_TERMINAL_SIZE_INSTRUCTION,
        test_code=RUNNER_TERMINAL_SIZE_TESTS,
        apply_solution=_apply_runner_terminal_size_solution,
    ),
    TaskBlueprint(
        slug="click-invoke-parameter-source",
        title="Record Parameter Sources for Context.invoke and Context.forward",
        category="context",
        difficulty="medium",
        description="Add ParameterSource.INVOKE and record INVOKE, DEFAULT_MAP, DEFAULT or the forwarded source for every value in contexts created by ctx.invoke and ctx.forward.",
        proposed_symbols=[],
        novelty_markers=("ParameterSource.INVOKE", "INVOKE = enum"),
        instruction_md=INVOKE_PARAMETER_SOURCE_INSTRUCTION,
        test_code=INVOKE_PARAMETER_SOURCE_TESTS,
        apply_solution=_apply_invoke_parameter_source_solution,
    ),
]
