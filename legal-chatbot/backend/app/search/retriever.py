"""Find the sections that answer a question."""

import json
import re

from app.config import settings
from app.ingest.chunk import chunk_section
from app.models import Retrieval, Section, Source
from app.search.references import ReferenceFinder
from app.search.store import LawStore, load_sections

MAX_SOURCE_CHARS = 4500


class Retriever:
    def __init__(self, sections: list[Section] | None = None, store: LawStore | None = None):
        self.sections = {s.id: s for s in (sections or load_sections())}
        self.store = store or LawStore()
        self.references = ReferenceFinder()
        self.glossary = json.loads((settings.resources_dir / "glossary.json").read_text("utf-8"))

    def search(self, query: str, top_k: int | None = None) -> Retrieval:
        # 1. Sections the person named, such as "Article 21", always come first.
        named, notes = self.references.find(query)
        named = [ref for ref in named if ref.section_id in self.sections]

        # 2. Then the best matches from Qdrant. Several pieces can belong to one section.
        pieces, similarity = self.store.search(self.add_legal_terms(query))
        best_piece: dict[str, int] = {}
        for piece in pieces:
            best_piece.setdefault(piece["section_id"], piece["chunk"])

        ids = list(dict.fromkeys([ref.section_id for ref in named] + list(best_piece)))
        sources = []
        for n, section_id in enumerate(ids[: top_k or settings.top_k], start=1):
            section = self.sections[section_id]
            sources.append(
                Source(
                    n=n,
                    section_id=section_id,
                    label=section.label,
                    title=section.title,
                    text=excerpt(section, best_piece.get(section_id, 0)),
                    source_url=section.source_url,
                )
            )
        confident = bool(named) or similarity >= settings.min_similarity
        return Retrieval(sources, notes, confident)

    def add_legal_terms(self, query: str) -> str:
        """Acts never say "FIR" or "cheque bounce", so add the words that they do use."""
        text = query.lower()
        terms = [legal for everyday, legal in self.glossary.items()
                 if re.search(rf"\b{everyday}\b", text)]
        return " ".join([query, *dict.fromkeys(terms)])


def excerpt(section: Section, chunk_index: int) -> str:
    """The whole section when it fits, otherwise the part around the best match."""
    if len(section.text) <= MAX_SOURCE_CHARS:
        return section.text
    words_before = chunk_section(section)[chunk_index].start_word
    position = len(" ".join(section.text.split()[:words_before]))
    start = max(0, position - MAX_SOURCE_CHARS // 4)
    end = start + MAX_SOURCE_CHARS
    before = "… " if start else ""
    after = " …" if end < len(section.text) else ""
    return before + section.text[start:end] + after
