"""Turn the JSON a pipeline command prints at the end of its stdout into a compact result summary."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

MAXIMUM_OUTPUT_ITEMS = 50
GENERATED_TASK_KEYS = ("slug", "title", "category", "mode", "lint_errors")


def extract_output_summary(stdout_lines: Iterable[str]) -> Any:
    """Find the last top-level JSON document in stdout and reduce it to small scalar facts."""
    lines = list(stdout_lines)
    for start_index in range(len(lines)):
        if not lines[start_index].startswith(("{", "[")):
            continue
        try:
            parsed_document = json.loads("\n".join(lines[start_index:]))
        except ValueError:
            continue
        return _reduce_document(parsed_document)
    return None


def _reduce_document(parsed_document: Any) -> Any:
    if isinstance(parsed_document, list):
        return [
            {_to_camel_case(key): entry.get(key) for key in GENERATED_TASK_KEYS if key in entry}
            if isinstance(entry, dict)
            else entry
            for entry in parsed_document[:MAXIMUM_OUTPUT_ITEMS]
        ]
    if isinstance(parsed_document, dict):
        return {
            _to_camel_case(key): field_value
            for key, field_value in parsed_document.items()
            if isinstance(field_value, (str, int, float, bool)) or field_value is None
        }
    return parsed_document


def _to_camel_case(snake_case_name: str) -> str:
    first_word, *remaining_words = snake_case_name.split("_")
    return first_word + "".join(word.capitalize() for word in remaining_words)
