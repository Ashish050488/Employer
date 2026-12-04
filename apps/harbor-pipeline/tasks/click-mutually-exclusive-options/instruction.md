# Add `mutually_exclusive` Option Constraint Support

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
