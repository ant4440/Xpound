"""Search local reference books for relevant passages.

Books live in ``backend/reference_books`` as Markdown or plain text files.
The AI can call :func:`search_reference_books` as a tool, and draft generation
uses :func:`reference_context` to add only relevant excerpts.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

DEFAULT_REFERENCE_BOOKS_DIR = Path(__file__).resolve().parents[2] / "reference_books"
SUPPORTED_SUFFIXES = {".md", ".txt"}
MAX_PASSAGE_CHARS = 1400

STOP_WORDS = {
    "a", "about", "after", "again", "all", "also", "am", "an", "and", "any",
    "are", "as", "at", "be", "because", "been", "before", "being", "book",
    "books", "but", "by", "can", "could", "did", "do", "does", "doing", "for",
    "from", "had", "has", "have", "having", "he", "her", "here", "hers", "him",
    "his", "how", "i", "if", "in", "into", "is", "it", "its", "just", "know",
    "like", "me", "more", "most", "my", "no", "not", "of", "on", "one", "only",
    "or", "other", "our", "out", "over", "please", "read", "reference", "say",
    "says", "she", "should", "so", "some", "such", "tell", "than", "that",
    "the", "their", "them", "then", "there", "these", "they", "this", "those",
    "to", "too", "under", "up", "use", "very", "was", "we", "were", "what",
    "when", "where", "which", "who", "whom", "why", "will", "with", "would",
    "you", "your", "yours",
}


@dataclass(frozen=True)
class ReferencePassage:
    """One searchable section or paragraph from a reference book."""

    book: str
    section: str
    text: str
    score: float = 0.0

    def as_dict(self) -> dict[str, object]:
        return {
            "book": self.book,
            "section": self.section,
            "text": self.text,
            "score": round(self.score, 2),
        }


def reference_books_dir() -> Path:
    """Return the folder that holds the local reference books."""
    configured = os.environ.get("REFERENCE_BOOKS_DIR", "").strip()
    return Path(configured).expanduser() if configured else DEFAULT_REFERENCE_BOOKS_DIR


def _tokenize(text: str) -> list[str]:
    cleaned = text.lower().replace("'", "").replace("\u2019", "")
    words = re.findall(r"[a-z0-9]+", cleaned)
    tokens: list[str] = []
    for word in words:
        if word in STOP_WORDS:
            continue
        if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]
        tokens.append(word)
    return tokens


def _book_title(path: Path) -> str:
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return path.stem.replace("_", " ").replace("-", " ").title()


def _split_long_text(text: str) -> list[str]:
    """Split a long paragraph into sentence-aligned chunks."""
    if len(text) <= MAX_PASSAGE_CHARS:
        return [text] if text else []
    sentences = re.split(r"(?<=[.!?])\s+", text)
    chunks: list[str] = []
    current = ""
    for sentence in sentences:
        if current and len(current) + len(sentence) + 1 > MAX_PASSAGE_CHARS:
            chunks.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        chunks.append(current)
    return chunks


def _load_passages(path: Path) -> list[ReferencePassage]:
    """Read a Markdown or text file and split it into headed paragraphs."""
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []

    title = _book_title(path)
    section = title
    paragraphs: list[str] = []
    passages: list[ReferencePassage] = []

    def flush() -> None:
        if not paragraphs:
            return
        combined = "\n\n".join(paragraphs)
        for chunk in _split_long_text(combined):
            passages.append(ReferencePassage(book=title, section=section, text=chunk))
        paragraphs.clear()

    for line in content.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+?)\s*#*$", line)
        if heading:
            flush()
            section = heading.group(1).strip()
            continue
        if line.strip():
            paragraphs.append(line.strip())
        elif paragraphs:
            # Keep paragraphs separate inside a section so matches stay focused.
            flush()

    flush()
    return passages


def _all_passages() -> list[ReferencePassage]:
    folder = reference_books_dir()
    if not folder.is_dir():
        return []
    passages: list[ReferencePassage] = []
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES:
            passages.extend(_load_passages(path))
    return passages


def search_reference_books(query: str, limit: int = 4) -> list[ReferencePassage]:
    """Return the passages that best match ``query``, strongest first."""
    terms = list(dict.fromkeys(_tokenize(query)))
    if not terms:
        return []
    try:
        limit = max(1, min(int(limit), 8))
    except (TypeError, ValueError):
        limit = 4

    phrase = " ".join(query.lower().replace("\u2019", "'").split())
    scored: list[ReferencePassage] = []
    for passage in _all_passages():
        searchable = f"{passage.section}\n{passage.text}"
        haystack = searchable.lower()
        tokens = _tokenize(searchable)
        if not tokens:
            continue
        counts: dict[str, int] = {}
        for token in tokens:
            counts[token] = counts.get(token, 0) + 1

        score = 0.0
        for term in terms:
            count = counts.get(term, 0)
            if count:
                # Cap repeats so one long paragraph cannot dominate.
                score += min(count, 4) * (1.0 + min(len(term), 10) / 20.0)
        if len(phrase) > 4 and phrase in haystack:
            score += 6.0
        if score > 0:
            scored.append(
                ReferencePassage(
                    book=passage.book,
                    section=passage.section,
                    text=passage.text,
                    score=score,
                )
            )

    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:limit]


def reference_context(query: str, limit: int = 2, max_chars: int = 3200) -> str:
    """Return formatted excerpts for draft prompts, or an empty string."""
    passages = search_reference_books(query, limit=limit)
    if not passages or passages[0].score < 2.0:
        return ""
    blocks: list[str] = []
    used = 0
    for passage in passages:
        if passage.score < 2.0:
            continue
        block = f"[{passage.book} - {passage.section}]\n{passage.text}"
        if blocks and used + len(block) + 2 > max_chars:
            break
        blocks.append(block)
        used += len(block) + 2
    return "\n\n".join(blocks)
