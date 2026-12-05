# Add `mutually_exclusive` Option Constraint Support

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
