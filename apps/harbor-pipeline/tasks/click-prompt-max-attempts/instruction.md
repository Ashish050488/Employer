# Bound the Number of Invalid Answers Accepted by Interactive Prompts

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
