# Load Option Values from Files Named by `<ENVVAR>_FILE`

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
       file is read as UTF-8 text, exactly one trailing line ending (`\n` or `\r\n`)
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
