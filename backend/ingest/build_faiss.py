"""Build the FAISS index (backend/data/faiss.index + faiss_meta.json) from the existing embeddings in vectors.npy.
Makes no API calls. Re-run after build_corpus.py + build_index.py, i.e. whenever the corpus or embeddings change.

Run:  .venv/Scripts/python -m backend.ingest.build_faiss
"""
import sys

import numpy as np

from backend.rag import gemini_client as mc
from backend.rag import vector_index

if not vector_index.VECTORS_FILE.exists():
    sys.exit("backend/data/vectors.npy is missing: run  python -m backend.ingest.build_index  first (needs GEMINI_API_KEY).")

vectors = np.load(vector_index.VECTORS_FILE)
try:
    # vectors.npy stores no model name; it is assumed to come from the current GEMINI_EMBED_MODEL setting
    meta = vector_index.build(vectors, embed_model=mc.EMBED_MODEL)
except (RuntimeError, ValueError) as e:
    sys.exit(f"Could not build the FAISS index: {e}")

print(f"FAISS {meta['faiss_version']} {meta['index_type']} ({meta['metric']}): {meta['count']} vectors x "
      f"{meta['dimension']} dims, embed model {meta['embed_model']}")
print(f"wrote {vector_index.INDEX_FILE.name} and {vector_index.META_FILE.name} in backend/data/")
