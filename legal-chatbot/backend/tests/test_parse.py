from app.ingest.chunk import MAX_WORDS, chunk_section
from app.ingest.parse import parse_act
from tests.conftest import section


def test_splits_act_into_sections(act_pdf, act):
    sections, _ = parse_act(act_pdf, act)
    assert [s.number for s in sections] == ["1", "2", "2A", "3"]
    assert sections[2].title == "Extra definitions which run on to a second line"


def test_keeps_text_and_drops_footnotes_headings_and_schedules(act_pdf, act):
    sections, _ = parse_act(act_pdf, act)
    everything = " ".join(s.text for s in sections)
    assert "\n(2) It extends" in sections[0].text
    assert "Small theft" in sections[3].text
    for noise in ("Subs. by", "CHAPTER II", "Form of complaint"):
        assert noise not in everything


def test_reports_sections_missing_against_the_contents_page(act_pdf, act):
    _, report = parse_act(act_pdf, act)
    assert report == {"sections": 4, "in_contents": 5, "missing": ["4"]}


def test_source_links_open_the_right_page(act_pdf, act):
    sections, _ = parse_act(act_pdf, act)
    assert sections[0].source_url.endswith("#page=2")


def test_long_sections_make_overlapping_labelled_chunks():
    words = [f"w{i}" for i in range(400)]
    chunks = chunk_section(section("x", "Some Act", "9", "Long", " ".join(words)))
    assert all(c.text.startswith("Some Act. Section 9: Long.") for c in chunks)
    assert all(len(c.text.split("\n", 1)[1].split()) <= MAX_WORDS for c in chunks)
    covered = {w for c in chunks for w in c.text.split("\n", 1)[1].split()}
    assert covered == set(words)
