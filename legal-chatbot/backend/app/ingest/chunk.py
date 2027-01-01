from app.models import Chunk, Section

MAX_WORDS = 170  # the embedding model reads at most 256 tokens
OVERLAP = 30


def chunk_section(section: Section) -> list[Chunk]:
    """Split a section into overlapping windows, each labelled with where it came from."""
    header = f"{section.act_name}. {section.unit} {section.number}: {section.title}."
    words = section.text.split()
    chunks, start = [], 0
    while True:
        window = words[start : start + MAX_WORDS]
        chunks.append(Chunk(section.id, len(chunks), start, f"{header}\n{' '.join(window)}"))
        if start + MAX_WORDS >= len(words):
            return chunks
        start += MAX_WORDS - OVERLAP
