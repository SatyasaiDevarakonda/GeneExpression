"""Hybrid retrieval: BM25 + (optional) dense vectors from Gemini embeddings (gemini-embedding-001) searched with a
FAISS index (vector_index.py), fused with reciprocal rank fusion.
Gene symbols mentioned in the query pin the matching gene cards to the top, so "ERCC1" or "CAS3" always hits."""
import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np

from . import gemini_client as mc
from . import paper_topics, store, vector_index

TOKEN = re.compile(r"[a-z0-9]+")
STOP = set("the of and in to a is are for on with by as at from that this it be or an which what how do does did "
           "gene genes after was were has have can".split())
# prose -> symbol hints so "p53" or "caspase 3" reach the right card
HINTS = {"p53": "tp53", "p21": "cdkn1a", "her2": "erbb2", "vegf": "vegfa", "osteopontin": "spp1", "interleukin": "il6",
         "caspase-3": "casp3", "caspase-9": "casp9", "caspase": "casp3 casp9", "c-myc": "myc", "erk": "mapk1",
         "jnk": "mapk8", "bcl-2": "bcl2", "igf1r": "igifr", "casp3": "cas3", "casp9": "cas9", "cas3": "casp3",
         "cas9": "casp9", "igifr": "igf1r", "docetaxel": "dtx docetaxel", "methotrexate": "mtx methotrexate"}


def tokens(text: str) -> list[str]:
    return [t for t in TOKEN.findall(text.lower()) if t not in STOP]


class BM25:
    def __init__(self, docs: list[list[str]], k1=1.4, b=0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = np.array([len(d) for d in docs], dtype=float)
        self.avg = self.len.mean()
        df = Counter(t for d in docs for t in set(d))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def scores(self, query: list[str]) -> np.ndarray:
        s = np.zeros(len(self.tf))
        for t in set(query):
            idf = self.idf.get(t)
            if not idf:
                continue
            for i, tf in enumerate(self.tf):
                f = tf.get(t)
                if f:
                    s[i] += idf * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
        return s


@lru_cache(maxsize=1)
def _bm25():
    return BM25([tokens(c["title"] + " " + c["text"]) for c in store.corpus()])


def dense_ready() -> bool:
    """True when semantic search can run: an index matching the corpus, built with the current embedding model."""
    return vector_index.ready() and vector_index.embed_model_mismatch(mc.EMBED_MODEL) is None


def query_symbols(query: str) -> list[str]:
    found = []
    for tok in re.findall(r"[A-Za-z0-9\-]+", query):
        g = store.find_gene(tok)
        if g and g["symbol"] not in found:
            found.append(g["symbol"])
    return found


def search(query: str, k: int = 6, query_vec=None) -> dict:
    """Returns {"hits": [chunk+score], "confidence": "high"|"low", "symbols": [...]}."""
    corpus = store.corpus()
    syms = query_symbols(query)
    q = tokens(query)
    for t in list(q):
        if t in HINTS:
            q += tokens(HINTS[t])

    bm = _bm25().scores(q)
    rankings = [np.argsort(-bm)[:30]]
    best_dense = None
    if query_vec is not None and dense_ready():
        ids, sims = vector_index.search(query_vec, k=30)  # FAISS, or the NumPy fallback; empty on a size mismatch
        if len(ids):
            best_dense = float(sims[0])
            rankings.append(ids)

    fused: dict[int, float] = {}
    for r in rankings:
        for rank, i in enumerate(r):
            fused[int(i)] = fused.get(int(i), 0.0) + 1.0 / (60 + rank)
    # pin gene cards for symbols named in the query
    for i, c in enumerate(corpus):
        if c["source"] == "Gene card" and c["title"] in syms:
            fused[i] = fused.get(i, 0.0) + 1.0
    # measured genes: pin the Fig. 6 table, and the sheet-vs-paper check when that gene is in conflict
    for i, c in enumerate(corpus):
        if c["title"].startswith("Fig. 6") and any(store.find_gene(s)["measured_in_paper"] for s in syms):
            fused[i] = fused.get(i, 0.0) + 0.5
        if c["source"] == "Data check" and any(store.find_gene(s)["sheet_paper_conflict"] for s in syms):
            fused[i] = fused.get(i, 0.0) + 0.5
    # other chunks that mention a queried symbol get a smaller boost
    for i, c in enumerate(corpus):
        if syms and set(syms) & set(c["genes"]):
            fused[i] = fused.get(i, 0.0) + 0.01

    # whole-paper and procedure questions: pin the complete section(s), in the order paper_topics lists them
    pins = paper_topics.sections_for(query)
    by_key = {c["key"]: i for i, c in enumerate(corpus) if c.get("key")}
    pinned = [by_key[key] for key in pins if key in by_key]
    for pos, i in enumerate(pinned):
        fused[i] = 10.0 - 0.01 * pos
    if pinned:
        k = max(k, len(pinned) + 2)  # keep room for the supporting passages

    order = sorted(fused, key=fused.get, reverse=True)[:k]
    hits = [{**corpus[i], "score": round(fused[i], 4)} for i in order]

    top_bm = float(bm.max()) if len(bm) else 0.0
    confident = bool(syms) or bool(pinned) or top_bm >= 6.0 or (best_dense is not None and best_dense >= 0.62)
    return {"hits": hits, "confidence": "high" if confident else "low", "symbols": syms}
