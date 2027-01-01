import pytest

from app.ingest.chunk import chunk_section
from app.search.references import ReferenceFinder
from app.search.retriever import MAX_SOURCE_CHARS, excerpt
from tests.conftest import section


@pytest.mark.parametrize("query, expected", [
    ("what is section 420 IPC", "bns:318"),
    ("IPC 302 punishment", "bns:103"),
    ("section 498-A of the Indian Penal Code", "bns:85"),
    ("explain Article 21", "constitution:21"),
    ("section 6(1) of the RTI Act", "rti:6"),
    ("BNS section 303", "bns:303"),
    ("section 66C of the Information Technology Act, 2000", "it:66C"),
    ("crpc 154", "bnss:173"),
    ("65B evidence act", "bsa:63"),
    ("section 138 NI Act", "ni:138"),
])
def test_finds_named_sections(query, expected):
    refs, _ = ReferenceFinder().find(query)
    assert [r.section_id for r in refs] == [expected]


@pytest.mark.parametrize("query", [
    "Consumer Protection Act, 2019 complaint", "my landlord kept 500 rupees",
])
def test_does_not_invent_references(query):
    assert ReferenceFinder().find(query) == ([], [])


def test_explains_old_sections_with_no_successor():
    refs, notes = ReferenceFinder().find("is 124A IPC still law?")
    assert refs == []
    assert "sedition" in notes[0]


def test_finds_sections_from_plain_words(retriever):
    found = retriever.search("someone takes my movable property dishonestly")
    assert found.sources[0].section_id == "bns:303"
    assert found.confident


def test_named_section_comes_first(retriever):
    found = retriever.search("what does IPC 420 say about murder")
    assert found.sources[0].section_id == "bns:318"
    assert "is now BNS section 318(4)" in found.notes[0]
    assert [s.n for s in found.sources] == [1, 2, 3, 4, 5]


def test_unrelated_questions_are_not_confident(retriever):
    assert not retriever.search("best pizza near Mysuru palace").confident


def test_long_sections_are_cut_around_the_match():
    words = [f"word{i}" for i in range(2000)]
    long = section("x", "Some Act", "9", "Long", " ".join(words))
    last = excerpt(long, len(chunk_section(long)) - 1)
    assert last.startswith("… ") and last.endswith("word1999")
    assert len(last) <= MAX_SOURCE_CHARS + 4


def test_everyday_words_bring_in_legal_terms(retriever):
    assert "cognizable" in retriever.add_legal_terms("Police refused my FIR")
    assert retriever.add_legal_terms("my firm was robust") == "my firm was robust"
