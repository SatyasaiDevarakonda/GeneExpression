"""Embed every corpus chunk with Gemini embeddings (GEMINI_EMBED_MODEL, default gemini-embedding-001) ->
backend/data/vectors.npy, then build the FAISS index from them (faiss.index + faiss_meta.json). Needs GEMINI_API_KEY.

Run:  .venv/Scripts/python -m backend.ingest.build_index
"""
import sys

import numpy as np

from backend.rag import gemini_client as mc
from backend.rag import store, vector_index
from backend.rag.store import DATA

if not mc.available():
    sys.exit("GEMINI_API_KEY is not set in .env; the app still works in BM25-only mode.")

chunks = store.corpus()
vecs = mc.embed([f"{c['title']}\n{c['text']}" for c in chunks])
arr = np.array(vecs, dtype=np.float32)
np.save(DATA / "vectors.npy", arr)
print("saved vectors.npy", arr.shape)

meta = vector_index.build(arr, embed_model=mc.EMBED_MODEL)
print(f"saved faiss.index ({meta['index_type']}, {meta['count']} x {meta['dimension']})")
