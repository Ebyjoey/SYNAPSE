"""RAG: ingest markdown policies, chunk by section, embed, store in ChromaDB, retrieve with citations."""

import logging
from functools import lru_cache

import chromadb
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.preprocessing import normalize

from app.config import get_settings

log = logging.getLogger("synapse.rag")


def chunk_documents(max_chars: int = 800, overlap: int = 100) -> list[dict]:
    chunks = []
    for doc in sorted((get_settings().data_dir / "policies").glob("*.md")):
        title, *sections = doc.read_text().split("\n## ")
        for n, section in enumerate(sections):
            heading, _, body = section.partition("\n")
            body = body.strip()
            for k, start in enumerate(range(0, max(len(body), 1), max_chars - overlap)):
                chunks.append(
                    {
                        "id": f"{doc.stem}#{n}.{k}",
                        "source": doc.stem,
                        "title": title.lstrip("# ").strip(),
                        "section": heading.strip(),
                        "text": body[start : start + max_chars],
                    }
                )
                if start + max_chars >= len(body):
                    break
    return chunks


class Embedder:
    """Sentence Transformers when the model is available; otherwise a clearly named TF-IDF fallback."""

    def __init__(self, corpus: list[str]):
        backend = get_settings().embedding_backend
        self.name = "tfidf-lsa-fallback"
        if backend in ("auto", "sentence-transformers"):
            try:
                from sentence_transformers import SentenceTransformer

                self.model = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
                self.name = "all-MiniLM-L6-v2"
                return
            except Exception as exc:  # no network or model cache
                if backend == "sentence-transformers":
                    raise
                log.warning("Sentence Transformers unavailable, using TF-IDF fallback: %s", type(exc).__name__)
        self.tfidf = TfidfVectorizer(stop_words="english", ngram_range=(1, 2), sublinear_tf=True)
        matrix = self.tfidf.fit_transform(corpus)
        self.svd = TruncatedSVD(n_components=min(64, len(corpus) - 1), random_state=0).fit(matrix)

    def __call__(self, texts: list[str]) -> list[list[float]]:
        if hasattr(self, "model"):
            return self.model.encode(texts, normalize_embeddings=True).tolist()
        return normalize(self.svd.transform(self.tfidf.transform(texts))).tolist()


class PolicyStore:
    def __init__(self):
        self.chunks = chunk_documents()
        texts = [f"{c['title']}. {c['section']}. {c['text']}" for c in self.chunks]
        self.embed = Embedder(texts)
        client = chromadb.EphemeralClient(chromadb.Settings(anonymized_telemetry=False))
        if "policies" in [c.name for c in client.list_collections()]:
            client.delete_collection("policies")
        self.collection = client.create_collection("policies", metadata={"hnsw:space": "cosine"})
        self.collection.add(
            ids=[c["id"] for c in self.chunks],
            embeddings=self.embed(texts),
            documents=texts,
            metadatas=self.chunks,
        )
        # Similarity below this is treated as "no sufficient evidence".
        self.min_similarity = 0.25 if self.embed.name.startswith("all-") else 0.12

    def search(self, query: str, k: int = 4) -> list[dict]:
        res = self.collection.query(query_embeddings=self.embed([query]), n_results=k)
        hits = [
            {**meta, "similarity": round(1 - dist, 3)}
            for meta, dist in zip(res["metadatas"][0], res["distances"][0], strict=True)
        ]
        return [h for h in hits if h["similarity"] >= self.min_similarity]


@lru_cache(maxsize=1)
def get_store() -> PolicyStore:
    return PolicyStore()
