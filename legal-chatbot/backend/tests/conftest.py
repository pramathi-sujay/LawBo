import re
from zlib import crc32

import pymupdf
import pytest
from qdrant_client import QdrantClient

from app.ingest.chunk import chunk_section
from app.models import Section
from app.search.retriever import Retriever
from app.search.store import VECTOR_SIZE, LawStore

ACT = {"id": "bns", "name": "Bharatiya Nyaya Sanhita, 2023", "url": "https://example.test/bns.pdf"}


@pytest.fixture
def act():
    return ACT


def write(page, font, y, text, size):
    writer = pymupdf.TextWriter(page.rect)
    writer.append((60, y), text, font=font, fontsize=size)
    writer.write_text(page)


@pytest.fixture
def act_pdf(tmp_path):
    """A tiny Act laid out like the India Code PDFs, with the traps they contain."""
    contents = [
        "THE SAMPLE ACT", "ARRANGEMENT OF SECTIONS", "1. Short title.", "2. Definitions.",
        "2A. Extra definitions.", "3. Punishment for theft.", "4. Lost section.",
    ]
    body = [
        "BE it enacted by Parliament as follows:—", "CHAPTER I",
        "1. Short title.—(1) This Act may be called the Sample Act.",
        "(2) It extends to the whole of India.",
        "2. Definitions.—In this Act,—", "(a) “court” means a civil court;",
        "2A. Extra definitions which run on to a", "second line.—In this Act “day” means a day.",
        "CHAPTER II", "OF THEFT",
        "3. Punishment for theft.—Whoever commits theft shall be punished as follows:",
        "1. Small theft.—a fine.",
        "Illustration", "A takes a ring. A commits theft.",
        "THE SCHEDULE", "Form of complaint",
    ]
    doc = pymupdf.open()
    font = pymupdf.Font("helv")
    for rows in (contents, body):
        page = doc.new_page()
        for i, row in enumerate(rows):
            write(page, font, 60 + i * 18, row, 11)
        write(page, font, 780, "1. Subs. by Act 5 of 2020, for section 1.—", 7)
    path = tmp_path / "act.pdf"
    doc.save(path)
    return path


def section(act_id, name, number, title, text, unit="Section"):
    return Section(act_id, name, unit, number, title, text, 1, "https://example.test")


@pytest.fixture
def corpus():
    bns, bnss = "Bharatiya Nyaya Sanhita, 2023", "Bharatiya Nagarik Suraksha Sanhita, 2023"
    return [
        section("bns", bns, "103", "Punishment for murder",
                "Whoever commits murder shall be punished with death or imprisonment for life."),
        section("bns", bns, "303", "Theft",
                "Whoever dishonestly takes movable property out of the possession of any person."),
        section("bns", bns, "318", "Cheating",
                "Whoever deceives any person and dishonestly induces delivery of property."),
        section("bnss", bnss, "173", "Information in cognizable cases",
                "Information of an offence given to an officer in charge of a police station."),
        section("constitution", "Constitution of India", "21",
                "Protection of life and personal liberty",
                "No person shall be deprived of his life or personal liberty.", "Article"),
    ]


def fake_embed(texts):
    """Stands in for the real embedding model: texts that share words get similar vectors."""
    vectors = []
    for text in texts:
        vector = [0.001] * VECTOR_SIZE
        for word in re.findall(r"[a-z]+", text.lower()):
            vector[crc32(word.encode()) % VECTOR_SIZE] += 1
        vectors.append(vector)
    return vectors


@pytest.fixture
def retriever(corpus):
    store = LawStore(QdrantClient(":memory:"), fake_embed)
    store.rebuild([chunk for s in corpus for chunk in chunk_section(s)])
    return Retriever(corpus, store)
