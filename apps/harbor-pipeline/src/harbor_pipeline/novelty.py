"""Task novelty and deduplication checks against upstream code and prior tasks."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path


_STOPWORDS = {
    "a", "an", "and", "as", "at", "by", "click", "command", "for", "from",
    "in", "into", "is", "of", "on", "or", "support", "the", "to", "with",
}


def tokenize(text: str) -> set[str]:
    """Normalize text into a set of meaningful lowercase tokens."""
    words = re.findall(r"[a-z0-9_]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in _STOPWORDS}


def jaccard_similarity(left: str, right: str) -> float:
    """Compute Jaccard similarity over meaningful word tokens."""
    a = tokenize(left)
    b = tokenize(right)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


@dataclass(frozen=True)
class NoveltyCheckResult:
    """Result of checking a proposed task against upstream and existing tasks."""

    accepted: bool
    reason: str
    max_similarity: float = 0.0


def load_existing_task_descriptions(tasks_dir: Path) -> list[tuple[str, str]]:
    """Return (slug, instruction_text) pairs for tasks already generated on disk."""
    if not tasks_dir.exists():
        return []
    existing: list[tuple[str, str]] = []
    for child in sorted(tasks_dir.iterdir()):
        instr = child / "instruction.md"
        if child.is_dir() and instr.is_file():
            existing.append((child.name, instr.read_text(encoding="utf-8")))
    return existing


def check_task_novelty(
    *,
    slug: str,
    title: str,
    description: str,
    proposed_symbols: list[str],
    exported_symbols: list[str],
    recent_commits: list[str],
    existing_tasks: list[tuple[str, str]],
    similarity_threshold: float = 0.55,
) -> NoveltyCheckResult:
    """Verify the proposed feature does not duplicate upstream symbols/commits or prior tasks."""
    exported_lower = {s.lower() for s in exported_symbols}
    for sym in proposed_symbols:
        if sym.lower() in exported_lower:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Symbol {sym!r} already exists in upstream exports.",
            )

    candidate_text = f"{title}\n{description}"
    for commit_msg in recent_commits:
        sim = jaccard_similarity(title, commit_msg)
        if sim >= 0.7:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Proposed task closely matches upstream commit {commit_msg!r}.",
                max_similarity=sim,
            )

    max_sim = 0.0
    for existing_slug, existing_text in existing_tasks:
        if slug == existing_slug:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Task slug {slug!r} already exists in output directory.",
                max_similarity=1.0,
            )
        sim = jaccard_similarity(candidate_text, existing_text)
        max_sim = max(max_sim, sim)
        if sim >= similarity_threshold:
            return NoveltyCheckResult(
                accepted=False,
                reason=f"Too similar ({sim:.2f}) to existing task {existing_slug!r}.",
                max_similarity=sim,
            )

    return NoveltyCheckResult(
        accepted=True,
        reason="Novel feature verified against upstream exports, commits, and prior tasks.",
        max_similarity=max_sim,
    )
