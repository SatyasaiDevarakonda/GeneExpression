"""Embed corpus chunks (only new or changed ones are sent to Gemini; the rest are reused) with Gemini embeddings (GEMINI_EMBED_MODEL, default gemini-embedding-001) ->
backend/data/vectors.npy, then build the FAISS index from them (faiss.index + faiss_meta.json). Needs GEMINI_API_KEY.

Run:  .venv/Scripts/python -m backend.ingest.build_index
"""
import hashlib
import json
import sys

import numpy as np

from backend.rag import gemini_client as mc
from backend.rag import store, vector_index
from backend.rag.store import DATA

if not mc.available():
    sys.exit("GEMINI_API_KEY is not set in .env; the app still works in BM25-only mode.")

chunks = store.corpus()
texts = [f"{c['title']}\n{c['text']}" for c in chunks]
hashes = [hashlib.sha256(t.encode("utf-8")).hexdigest() for t in texts]

HASHES = DATA / "vector_hashes.json"  # which text each row of vectors.npy was made from
cache = {}
if HASHES.exists() and vector_index.VECTORS_FILE.exists():
    old = json.loads(HASHES.read_text(encoding="utf-8"))
    old_vectors = np.load(vector_index.VECTORS_FILE)
    if old.get("embed_model") == mc.EMBED_MODEL and len(old["hashes"]) == len(old_vectors):
        cache = dict(zip(old["hashes"], old_vectors))

todo = [i for i, h in enumerate(hashes) if h not in cache]
print(f"{len(chunks)} chunks: reusing {len(chunks) - len(todo)} embeddings, requesting {len(todo)}")
for i, vec in zip(todo, mc.embed([texts[i] for i in todo]) if todo else []):
    cache[hashes[i]] = np.array(vec, dtype=np.float32)
arr = np.array([cache[h] for h in hashes], dtype=np.float32)
np.save(DATA / "vectors.npy", arr)
HASHES.write_text(json.dumps({"embed_model": mc.EMBED_MODEL, "hashes": hashes}), encoding="utf-8")
print("saved vectors.npy", arr.shape)

meta = vector_index.build(arr, embed_model=mc.EMBED_MODEL)
print(f"saved faiss.index ({meta['index_type']}, {meta['count']} x {meta['dimension']})")
