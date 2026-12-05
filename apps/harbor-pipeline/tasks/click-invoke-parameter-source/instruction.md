# Record Parameter Sources for Commands Run with `Context.invoke` and `Context.forward`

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
