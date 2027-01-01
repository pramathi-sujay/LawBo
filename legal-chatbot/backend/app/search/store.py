"""Qdrant holds two vectors for every piece of law: one for meaning, one for keywords."""

import json
import re
from collections import Counter
from uuid import NAMESPACE_URL, uuid5
from zlib import crc32

from fastembed import TextEmbedding
from qdrant_client import QdrantClient, models

from app.config import settings
from app.models import Chunk, Section

COLLECTION = "indian_law"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"  # small, runs on any laptop
VECTOR_SIZE = 384
STOPWORDS = set(
    "a an and any are as at be by can do does for from get how i if in is it me my of on or "
    "shall should such that the there this to under was what when where which who will with "
    "you your act section law india indian".split()
)


def load_sections() -> list[Section]:
    with settings.sections_path.open(encoding="utf-8") as file:
        return [Section(**json.loads(line)) for line in file]


def keyword_vector(text: str) -> models.SparseVector:
    """Word counts as a sparse vector. Qdrant then gives rare words more weight (IDF)."""
    words = [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]
    stems = [re.sub(r"(ing|ed|es|s)$", "", w) if len(w) > 4 else w for w in words]
    counts = Counter(crc32(stem.encode()) for stem in stems)
    # count / (count + 1) stops a word repeated many times from taking over
    return models.SparseVector(indices=list(counts), values=[c / (c + 1) for c in counts.values()])


class LawStore:
    def __init__(self, client: QdrantClient | None = None, embed=None) -> None:
        if client is None and settings.qdrant_url:
            client = QdrantClient(settings.qdrant_url, api_key=settings.qdrant_api_key, timeout=30)
        self.client = client or QdrantClient(path=str(settings.data_dir / "qdrant"))
        self.embed = embed or self._load_embedder()

    @staticmethod
    def _load_embedder():
        model = TextEmbedding(
            EMBEDDING_MODEL, specific_model_path=settings.embedding_model_path or None
        )
        return lambda texts: [vector.tolist() for vector in model.embed(texts)]

    def rebuild(self, chunks: list[Chunk]) -> None:
        if self.client.collection_exists(COLLECTION):
            self.client.delete_collection(COLLECTION)
        self.client.create_collection(
            COLLECTION,
            vectors_config={
                "meaning": models.VectorParams(size=VECTOR_SIZE, distance=models.Distance.COSINE)
            },
            sparse_vectors_config={
                "keywords": models.SparseVectorParams(modifier=models.Modifier.IDF)
            },
        )
        for start in range(0, len(chunks), 128):
            batch = chunks[start : start + 128]
            vectors = self.embed([c.text for c in batch])
            points = [
                models.PointStruct(
                    id=str(uuid5(NAMESPACE_URL, chunk.id)),
                    vector={"meaning": vector, "keywords": keyword_vector(chunk.text)},
                    payload={"section_id": chunk.section_id, "chunk": chunk.index},
                )
                for chunk, vector in zip(batch, vectors, strict=True)
            ]
            self.client.upsert(COLLECTION, points)

    def search(self, query: str, limit: int = 30) -> tuple[list[dict], float]:
        """Search by meaning and by keywords, and let Qdrant merge both lists (RRF).

        Returns the best pieces and how close the nearest one is in meaning (0 to 1).
        """
        meaning, keywords = self.embed([query])[0], keyword_vector(query)
        merged = self.client.query_points(
            COLLECTION,
            prefetch=[
                models.Prefetch(query=meaning, using="meaning", limit=limit),
                models.Prefetch(query=keywords, using="keywords", limit=limit),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=limit,
        ).points
        nearest = self.client.query_points(
            COLLECTION, query=meaning, using="meaning", limit=1, with_payload=False
        ).points
        return [point.payload for point in merged], nearest[0].score if nearest else 0.0
