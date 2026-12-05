# Add `click.Duration` and `click.DURATION` Parameter Type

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
