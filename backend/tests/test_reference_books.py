from app.services.ai import SYSTEM_PROMPT, build_system_prompt
from app.services.reference_books import reference_books_dir, search_reference_books


def test_book_is_stored_in_its_own_reference_folder() -> None:
    book = reference_books_dir() / "cant_hurt_me.md"

    assert book.is_file()
    assert "David Goggins" in book.read_text(encoding="utf-8")


def test_search_finds_named_book_concepts() -> None:
    results = search_reference_books("Cookie Jar and 40% Rule", limit=3)

    assert results
    assert all(result.book == "Can't Hurt Me: Master Your Mind and Defy the Odds" for result in results)
    assert any("Cookie Jar" in result.text or "40%" in result.text for result in results)


def test_search_ignores_unrelated_queries() -> None:
    assert search_reference_books("neighborhood book swap") == []


def test_draft_prompt_includes_relevant_book_excerpts() -> None:
    prompt = build_system_prompt("Write about the 40% Rule and the Cookie Jar")

    assert "Relevant reference excerpts" in prompt
    assert "Can't Hurt Me" in prompt
    assert "40%" in prompt


def test_draft_prompt_skips_unrelated_book_excerpts() -> None:
    prompt = build_system_prompt("A neighborhood book swap")

    assert prompt == SYSTEM_PROMPT
