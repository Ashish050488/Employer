# Emulate a Fixed Terminal Size in `click.testing.CliRunner`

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
