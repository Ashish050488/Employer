# Add Subcommand Aliases to `click.Group`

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
