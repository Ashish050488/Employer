# Group Options into Named Sections in `--help` Output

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
