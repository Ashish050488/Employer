"""Task novelty and deduplication checks against upstream code and prior tasks."""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

_STOPWORDS = frozenset({
    "a", "an", "and", "as", "at", "by", "click", "command", "for", "from",
    "in", "into", "is", "of", "on", "or", "support", "the", "to", "with",
})


def tokenize(text: str) -> set[str]:
    """Normalize text into a set of meaningful lowercase tokens."""
    words = re.findall(r"[a-z0-9_]+", text.lower())
    return {word for word in words if len(word) > 2 and word not in _STOPWORDS}


def jaccard_similarity(left: str, right: str) -> float:
    """Compute Jaccard similarity over meaningful word tokens."""
    left_tokens = tokenize(left)
    right_tokens = tokenize(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


@dataclass(frozen=True)
class NoveltyCheckResult:
    """Result of checking a proposed task against upstream and existing tasks."""

    accepted: bool
    reason: str
    max_similarity: float = 0.0


def load_existing_task_descriptions(tasks_dir: Path) -> dict[str, str]:
    """Return ``{slug: instruction_text}`` for tasks already generated on disk."""
    if not tasks_dir.exists():
        return {}
    existing: dict[str, str] = {}
    for child in sorted(tasks_dir.iterdir()):
        instruction_file = child / "instruction.md"
        if child.is_dir() and instruction_file.is_file():
            existing[child.name] = instruction_file.read_text(encoding="utf-8")
    return existing


def check_task_novelty(
    *,
    slug: str,
    title: str,
    description: str,
    proposed_symbols: Iterable[str],
    exported_symbols: Iterable[str],
    recent_commits: Iterable[str],
    existing_tasks: Mapping[str, str],
    upstream_marker_hits: Mapping[str, list[str]] | None = None,
    similarity_threshold: float = 0.55,
) -> NoveltyCheckResult:
    """Verify the proposed feature does not duplicate upstream code or prior tasks.

    ``upstream_marker_hits`` maps a distinctive identifier of the feature to the
    upstream refs (newest tags / main) whose source already contains it.
    """
    exported_lower = {symbol.lower() for symbol in exported_symbols}
    for symbol in proposed_symbols:
        if symbol.lower() in exported_lower:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Symbol {symbol!r} already exists in upstream exports.",
            )

    for marker, refs in (upstream_marker_hits or {}).items():
        if refs:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Upstream already contains {marker!r} in {', '.join(refs)}.",
            )

    for commit_message in recent_commits:
        similarity = jaccard_similarity(title, commit_message)
        if similarity >= 0.7:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Proposed task closely matches upstream commit {commit_message!r}.",
                max_similarity=similarity,
            )

    if slug in existing_tasks:
        return NoveltyCheckResult(
            accepted=False,
            reason=f"Task slug {slug!r} already exists in output directory.",
            max_similarity=1.0,
        )

    candidate_text = f"{title}\n{description}"
    max_similarity = 0.0
    for existing_slug, existing_text in existing_tasks.items():
        similarity = jaccard_similarity(candidate_text, existing_text)
        max_similarity = max(max_similarity, similarity)
        if similarity >= similarity_threshold:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Too similar ({similarity:.2f}) to existing task {existing_slug!r}.",
                max_similarity=similarity,
            )

    return NoveltyCheckResult(
        accepted=True,
        reason="Novel feature verified against upstream source, exports, commits, and prior tasks.",
        max_similarity=max_similarity,
    )
