"""Dense vector index for semantic search, backed by FAISS.

The index is built offline (backend/ingest/build_faiss.py) and shipped as files in backend/data/:
  faiss.index       IndexFlatIP over L2-normalised float32 vectors, so inner product = cosine similarity (exact search)
  faiss_meta.json   what the index was built from: embedding model, dimension, chunk count and a corpus fingerprint

At runtime the index is loaded once per process. If FAISS is not installed, or the index is missing or does not match
the current corpus, search falls back to the same exact cosine search in NumPy over vectors.npy, so results stay
correct either way. status() reports which backend is in use (shown by /api/health).
"""
import hashlib
import json
import os
from datetime import datetime, timezone
from functools import lru_cache

import numpy as np

from . import store
from .store import DATA

try:
    import faiss
except ImportError:  # optional at runtime: NumPy fallback below
    faiss = None

INDEX_FILE = DATA / "faiss.index"
META_FILE = DATA / "faiss_meta.json"
VECTORS_FILE = DATA / "vectors.npy"
INDEX_TYPE = "IndexFlatIP"


def corpus_fingerprint() -> str:
    """Changes whenever a chunk is added, removed, reordered or edited, so a stale index is never used."""
    h = hashlib.sha256()
    for c in store.corpus():
        h.update(f"{c['id']}\x1f{c['title']}\x1f{c['text']}\x1e".encode("utf-8"))
    return h.hexdigest()


def _normalise(v: np.ndarray) -> np.ndarray:
    v = np.ascontiguousarray(v, dtype=np.float32)
    norms = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(norms == 0, 1, norms)


def build(vectors: np.ndarray, embed_model: str) -> dict:
    """Writes faiss.index and faiss_meta.json from one vector per corpus chunk (in corpus order)."""
    if faiss is None:
        raise RuntimeError("faiss-cpu is not installed: pip install -r backend/requirements.txt")
    vectors = np.asarray(vectors)
    if vectors.ndim != 2 or len(vectors) != len(store.corpus()):
        raise ValueError(f"expected one vector per chunk ({len(store.corpus())}), got shape {vectors.shape}")
    index = faiss.IndexFlatIP(vectors.shape[1])
    index.add(_normalise(vectors))
    faiss.write_index(index, str(INDEX_FILE))
    meta = {
        "backend": "faiss", "faiss_version": faiss.__version__, "index_type": INDEX_TYPE, "metric": "cosine",
        "dimension": int(vectors.shape[1]), "count": int(index.ntotal), "embed_model": embed_model,
        "corpus_sha256": corpus_fingerprint(), "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    META_FILE.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    _load.cache_clear()
    return meta


def _faiss_problem() -> str | None:
    """Why the shipped FAISS index cannot be used, or None if it can."""
    if faiss is None:
        return "faiss-cpu is not installed"
    if not INDEX_FILE.exists() or not META_FILE.exists():
        return "faiss.index / faiss_meta.json not built (run: python -m backend.ingest.build_faiss)"
    meta = json.loads(META_FILE.read_text(encoding="utf-8"))
    if meta.get("count") != len(store.corpus()) or meta.get("corpus_sha256") != corpus_fingerprint():
        return "index is stale: the corpus changed since it was built (rebuild it)"
    return None


@lru_cache(maxsize=1)
def _load() -> dict | None:
    problem = _faiss_problem()
    if problem is None:
        faiss.omp_set_num_threads(1)  # a few hundred vectors: threads only add overhead, esp. in serverless
        index = faiss.read_index(str(INDEX_FILE))
        meta = json.loads(META_FILE.read_text(encoding="utf-8"))
        if index.ntotal == meta["count"] and index.d == meta["dimension"]:
            return {"backend": "faiss", "index": index, "dimension": index.d, "count": index.ntotal, "meta": meta}
        problem = "faiss.index does not match faiss_meta.json (rebuild it)"
    if VECTORS_FILE.exists():  # same exact cosine search, without FAISS
        v = np.load(VECTORS_FILE)
        if v.ndim == 2 and len(v) == len(store.corpus()):
            return {"backend": "numpy", "matrix": _normalise(v), "dimension": v.shape[1], "count": len(v),
                    "fallback_reason": problem}
    return None


def ready() -> bool:
    return _load() is not None


def dimension() -> int | None:
    s = _load()
    return s["dimension"] if s else None


def search(query_vec, k: int = 30) -> tuple[np.ndarray, np.ndarray]:
    """Top-k chunk positions and their cosine similarities, best first. Empty if no index or a size mismatch."""
    s = _load()
    q = np.asarray(query_vec, dtype=np.float32).reshape(-1) if query_vec is not None else None
    if s is None or q is None or q.shape != (s["dimension"],):
        return np.array([], dtype=np.int64), np.array([], dtype=np.float32)
    q = _normalise(q)
    k = min(k, s["count"])
    if s["backend"] == "faiss":
        sims, ids = s["index"].search(q.reshape(1, -1), k)
        return ids[0], sims[0]
    sims = s["matrix"] @ q
    ids = np.argsort(-sims, kind="stable")[:k]
    return ids, sims[ids]


def status() -> dict:
    s = _load()
    if s is None:
        return {"backend": None, "reason": _faiss_problem() or "no vectors.npy"}
    out = {"backend": s["backend"], "dimension": s["dimension"], "vectors": s["count"]}
    if s["backend"] == "faiss":
        m = s["meta"]
        out.update(index_type=m["index_type"], metric=m["metric"], faiss_version=m["faiss_version"],
                   embed_model=m["embed_model"], built_at=m["built_at"])
    else:
        out["fallback_reason"] = s["fallback_reason"]
    return out


def embed_model_mismatch(current_model: str) -> str | None:
    """Query vectors from a different embedding model are not comparable with the index, even at the same size."""
    s = _load()
    if s and s["backend"] == "faiss" and s["meta"].get("embed_model") not in (None, current_model):
        return f"index built with {s['meta']['embed_model']}, but GEMINI_EMBED_MODEL is {current_model}"
    return None


if os.getenv("FAISS_DISABLE") == "1":  # lets tests and comparisons force the NumPy path
    faiss = None
