# OSCC Gene Explorer

Dashboard + cited RAG chatbot for the 54-gene OSCC panel (post-chemotherapy status), the in-vitro DTX/MTX paper and the HNSCC review, plus AI explanations for the Drug prediction tab.

## Setup (Windows, from this folder)
```
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
cd frontend && npm install && cd ..
copy .env.example .env        # then put your GEMINI_API_KEY in .env
```

## Build the data (already generated; re-run if the xlsx/PDFs change)
```
.venv\Scripts\python backend\ingest\build_genes.py
.venv\Scripts\python backend\ingest\build_corpus.py
.venv\Scripts\python -m backend.ingest.build_index     # needs the API key: embeddings + FAISS index
.venv\Scripts\python -m backend.ingest.build_faiss     # FAISS index only, from existing vectors.npy (no API calls)
```

Paper-level questions (aim, methods, results, limitations, authors, review topics) are answered from section summaries in
`backend/ingest/paper_summaries.py`. To correct one, edit that file, then run `build_corpus.py` and `build_index` (only new or
changed passages are re-embedded). `backend/rag/paper_topics.py` decides which sections a question pulls in; the model can also
fetch any section itself. The RT-PCR primer table is parsed from the PDF into `backend/data/primers.json`. Every passage has its
own citation label, so a citation popup shows exactly that text. The summaries should be checked by the team against the PDFs.

## Run
```
.venv\Scripts\python -m uvicorn backend.main:app --port 8000     # terminal 1
cd frontend && npm run dev                                       # terminal 2 -> http://localhost:5173
```
The Drug prediction tab calls a separate prediction server (not in this repo). Set its URL in `frontend\.env.local`:
`VITE_PREDICTION_API=https://...` (default `http://localhost:8001`).

Optional settings in `.env`: `GEMINI_CHAT_MODEL` (default `gemini-3.5-flash-lite`), `GEMINI_SEARCH_MODEL` (web concept
lookups, default `gemini-2.5-flash`), `GEMINI_EMBED_MODEL` (default `gemini-embedding-001`; changing it needs
`build_index` again), `GEMINI_THINKING_BUDGET` (default 512).

## Test
```
.venv\Scripts\python -m pytest tests -q
```

## Deploy
Vercel (free): `vercel.json` builds the React app as static files and runs the FastAPI backend from `api/index.py` as a Python function (runtime deps in the root `requirements.txt`). Set `GEMINI_API_KEY` in the Vercel project's Environment Variables.

## How it works
- `data/raw/`: the original xlsx and PDFs, kept locally and not committed; only needed to rebuild `backend/data/`.
- `backend/ingest/`: builds `genes.json` (sheet + Fig. 6 values), `corpus.jsonl` (gene cards, paper passages, review Table 3), `vectors.npy` (Gemini embeddings) and the FAISS index.
- `backend/rag/`: hybrid retrieval, structured tools for counts/filters, guardrails, streamed answers with `[citation]` labels.
  - **Keyword search**: BM25 over all passages.
  - **Semantic search**: the question is embedded with Gemini and searched in a **FAISS** index (`vector_index.py`): `IndexFlatIP` over L2-normalised vectors, i.e. exact cosine similarity. `faiss_meta.json` records the embedding model, size and a fingerprint of the corpus; a stale or missing index falls back to the same exact search in NumPy, and `/api/health` reports which one is in use.
  - The two rankings are merged with reciprocal rank fusion, and gene symbols named in the question are pinned to the top.
  - **Answer modes**: Simple (plain language, no numbers, jargon explained) and Technical (values, evidence tiers, tables, caveats) differ in prompt, structure, retrieval depth and length.
  - **Web concepts**: `explain_concept` looks up general terms (e.g. apoptosis) with Gemini's Google Search grounding, cited as Tier W, never used for study results.
  - **Drug prediction insights** (`insights.py`): ranks, ties and gene lists are computed in code, and the model only explains them; patient IDs are never sent to the model.
- `frontend/`: React dashboard (Overview, Gene table, Expression response, Pathways, Network, Drug study, Drug prediction, Literature, Chatbot, About).

## Data caveats (also shown in the app)
- Fig. 6 fold changes were read from bar labels in the figure; confirm against your raw data.
- Sheet 2 conflicts with Fig. 6 for BRCA1, XPC, MSH2, PTEN (both drugs) and SLC7A5, SLC10A1 (drug-dependent).
- Pathway tags, gene groups and the pro-survival/pro-death class are app-curated for navigation, not from the papers.
- Research use only; not medical advice.
