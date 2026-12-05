"""Pydantic schemas that every LLM response must satisfy before it is used."""

from __future__ import annotations

import re
from pathlib import PurePosixPath
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

TASK_CATEGORIES = (
    "types",
    "parsing",
    "routing",
    "formatting",
    "termui",
    "testing",
    "environment",
    "completion",
    "context",
)
TaskCategory = Literal[
    "types",
    "parsing",
    "routing",
    "formatting",
    "termui",
    "testing",
    "environment",
    "completion",
    "context",
]
SLUG_PATTERN = re.compile(r"^click-[a-z0-9]+(?:-[a-z0-9]+)*$")
EDITABLE_ROOT = "src/click/"


def validate_source_path(path: str) -> str:
    """Only allow relative POSIX paths to ``.py`` files under ``src/click/``."""
    normalized = path.replace("\\", "/").strip()
    pure_path = PurePosixPath(normalized)
    if pure_path.is_absolute() or ".." in pure_path.parts:
        raise ValueError(f"path must be relative and stay inside the repository: {path!r}")
    if not normalized.startswith(EDITABLE_ROOT) or not normalized.endswith(".py"):
        raise ValueError(f"path must be a .py file under {EDITABLE_ROOT}: {path!r}")
    return normalized


class TaskProposal(BaseModel):
    """First LLM step: a feature proposal and its requirement document."""

    slug: str
    title: str = Field(min_length=5, max_length=120)
    category: TaskCategory
    difficulty: Literal["easy", "medium", "hard"]
    description: str = Field(min_length=10, max_length=400)
    proposed_symbols: list[str] = Field(default_factory=list)
    proposed_parameters: list[str] = Field(
        default_factory=list,
        description="New keyword parameter / attribute names introduced by the feature.",
    )
    target_files: list[str] = Field(min_length=1, max_length=3)
    instruction_md: str = Field(min_length=200)

    @field_validator("slug")
    @classmethod
    def check_slug(cls, value: str) -> str:
        if not SLUG_PATTERN.match(value):
            raise ValueError("slug must be kebab-case and start with 'click-'")
        return value

    @field_validator("target_files")
    @classmethod
    def check_target_files(cls, value: list[str]) -> list[str]:
        return [validate_source_path(path) for path in value]

    @field_validator("instruction_md")
    @classmethod
    def check_instruction(cls, value: str) -> str:
        lowered = value.lower()
        for leaked_word in ("fail_to_pass", "solution.patch", "test_feature_"):
            if leaked_word in lowered:
                raise ValueError(f"instruction_md must not mention {leaked_word!r}")
        return value


class FileEdit(BaseModel):
    """One search/replace edit, or a whole new file when ``create`` is true."""

    path: str
    search: str = ""
    replace: str
    create: bool = False

    @field_validator("path")
    @classmethod
    def check_path(cls, value: str) -> str:
        return validate_source_path(value)

    @model_validator(mode="after")
    def check_search(self) -> "FileEdit":
        if not self.create and not self.search:
            raise ValueError("search must be non-empty unless create is true")
        if self.create and self.search:
            raise ValueError("search must be empty when create is true")
        return self


class ImplementationPayload(BaseModel):
    """Second LLM step (and every repair step): code edits plus feature tests."""

    edits: list[FileEdit] = Field(min_length=1, max_length=20)
    test_code: str = Field(min_length=50)
    # Accepted but ignored: the pipeline always names the file test_feature_<slug>.py.
    test_filename: str | None = None

    @field_validator("test_code")
    @classmethod
    def check_test_code(cls, value: str) -> str:
        if "def test_" not in value:
            raise ValueError("test_code must define at least one pytest test function")
        try:
            compile(value, "test_feature.py", "exec")
        except SyntaxError as error:
            raise ValueError(f"test_code is not valid Python: {error}") from error
        return value
