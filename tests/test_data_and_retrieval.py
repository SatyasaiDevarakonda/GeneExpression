"""Data-integrity and retrieval checks. Run from repo root:  .venv/Scripts/python -m pytest tests -q
Needs no API key (BM25 path). Rebuild data first: backend/ingest/build_genes.py then build_corpus.py."""
import json

import openpyxl
import pytest

from backend.rag import chat, insights, retriever, store, tools

XLSX = "data/raw/OSCC_gene_list.xlsx"


def test_gene_count_and_status_match_sheet2():
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    sheet2 = {r[0].strip(): r[1].strip().lower() for r in wb["Gene status"].iter_rows(min_row=2, values_only=True) if r[0] and r[1]}
    genes = store.genes()
    assert len(genes) == 54 and len(sheet2) == 54
    for g in genes:
        expect = "up" if sheet2[g["raw_symbol"]] == "upregulate" else "down"
        assert g["status_after_chemo"] == expect, g["symbol"]
    assert sum(g["status_after_chemo"] == "up" for g in genes) == 12


def test_aliases_resolve():
    for alias, official in [("IGIFR", "IGF1R"), ("CAS9", "CASP9"), ("CAS3", "CASP3"), ("igf1r", "IGF1R")]:
        assert store.find_gene(alias)["symbol"] == official


def test_every_gene_has_card_pathway_and_group():
    cards = {c["title"] for c in store.corpus() if c["source"] == "Gene card"}
    for g in store.genes():
        assert g["symbol"] in cards and g["pathways"] and g["group"]


def test_fig6_values_spot_check():
    g = store.find_gene("BAX")
    assert [d["fold_change"] for d in g["drug_data"]] == [1.75, 6.73]
    assert store.find_gene("PTEN")["sheet_paper_conflict"]
    assert not store.find_gene("BAX")["sheet_paper_conflict"]
    assert sum(g["measured_in_paper"] for g in store.genes()) == 29


# (query, citation that must appear in top 3 hits)
GOLD = [
    ("What does ERCC1 do?", "Sheet: ERCC1"),
    ("CAS3 status after chemo", "Sheet: CASP3"),
    ("IGIFR expression", "Sheet: IGF1R"),
    ("TP53 mutation frequency in OSCC", "Sheet: TP53"),
    ("BRCA1 fold change docetaxel", "In-vitro paper Fig. 6"),
    ("docetaxel IC50 value", "In-vitro paper p.1 part 1"),
    ("which genes differ between sheet and paper", "Data check: sheet vs paper"),
    ("ABCB1 upregulated cisplatin resistance", "Review paper Table 3 row 4"),
    ("GSTM1 glutathione resistance", "Sheet: GSTM1"),
    ("osteopontin invasion", "Sheet: SPP1"),
]


@pytest.mark.parametrize("query,expected", GOLD)
def test_gold_retrieval(query, expected):
    cites = [h["citation"] for h in retriever.search(query, k=6)["hits"][:3]]
    assert expected in cites, cites


@pytest.mark.parametrize("query", ["best pizza recipe in Rome", "who won the football world cup"])
def test_out_of_scope_is_low_confidence(query):
    assert retriever.search(query)["confidence"] == "low"


def test_tools_counts_are_exact():
    assert tools.run("list_genes", {"status": "up"})["count"] == 12
    assert tools.run("list_genes", {"discrepancy_only": True})["count"] == 6
    assert tools.run("get_gene", {"symbol": "nope"})["error"]
    assert "Apoptosis" in tools.run("pathway_summary", {"name": "apopt"})["pathways"]


def test_medical_advice_is_refused_without_calling_model():
    out = "".join(e.get("text", "") for e in chat.answer("Which drug should I take for my cancer?"))
    assert "can't give" in out


def test_retrieval_only_mode_refuses_offtopic(monkeypatch):
    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: False)
    out = "".join(e.get("text", "") for e in chat.answer("best pizza recipe in Rome"))
    assert "not in the provided data" in out


def test_llm_path_tool_loop_and_streaming_with_fake_model(monkeypatch):
    """Exercises tool-call -> tool result -> streamed answer without a real API key."""
    seen = {}

    def fake_chat(msgs, tools=None, **kw):
        if not any(m["role"] == "tool" for m in msgs):
            return {"content": "", "tool_calls": [{"id": "t1", "function": {"name": "list_genes", "arguments": '{"status": "up"}'}}]}
        seen["tool_content"] = [m["content"] for m in msgs if m["role"] == "tool"][0]
        return {"content": None}  # model replies after tools; stream path takes over

    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: True)
    monkeypatch.setattr("backend.rag.gemini_client.chat", fake_chat)
    monkeypatch.setattr("backend.rag.gemini_client.chat_stream", lambda msgs, **kw: iter(["12 genes ", "[Sheet 2: gene status]"]))
    monkeypatch.setattr("backend.rag.retriever.dense_ready", lambda: False)
    events = list(chat.answer("how many genes go up?"))
    text = "".join(e.get("text", "") for e in events if e["type"] == "token")
    assert '"count": 12' in seen["tool_content"]
    assert "12 genes" in text and events[-1]["type"] == "done"
    assert any(e["type"] == "sources" and e.get("append") for e in events)  # tool genes offered as citable cards


def test_llm_failure_degrades_to_retrieval(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("network down")
    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: True)
    monkeypatch.setattr("backend.rag.gemini_client.chat", boom)
    events = list(chat.answer("What does ERCC1 do?"))
    assert any(e["type"] == "error" for e in events)
    assert "ERCC1" in "".join(e.get("text", "") for e in events if e["type"] == "token")


# ---------- modes, web concepts, prediction insights ----------

def _fake_llm(monkeypatch, seen, tool_call=None):
    """Fake Gemini: optionally one tool call, then a streamed answer. Records prompts and generation settings."""
    def fake_chat(msgs, tools=None, **kw):
        seen.setdefault("chat_kw", kw)
        seen["system"] = msgs[0]["content"]
        if tool_call and not any(m["role"] == "tool" for m in msgs):
            return {"content": "", "tool_calls": [{"id": "t1", "function": tool_call}]}
        seen["tools"] = [m["content"] for m in msgs if m["role"] == "tool"]
        seen["user"] = [m["content"] for m in msgs if m["role"] == "user"][-1]
        return {"content": None}

    def fake_stream(msgs, **kw):
        seen["stream_kw"] = kw
        seen["stream_msgs"] = msgs
        return iter(["Answer [Sheet: TP53]\n<<FOLLOWUPS>> a? | b?"])
    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: True)
    monkeypatch.setattr("backend.rag.gemini_client.chat", fake_chat)
    monkeypatch.setattr("backend.rag.gemini_client.chat_stream", fake_stream)
    monkeypatch.setattr("backend.rag.retriever.dense_ready", lambda: False)


def test_modes_differ_in_prompt_retrieval_and_budget(monkeypatch):
    out = {}
    for mode in ("simple", "technical"):
        seen = {}
        _fake_llm(monkeypatch, seen)
        events = list(chat.answer("What does TP53 do?", mode=mode))
        out[mode] = seen
        assert events[-1]["type"] == "done"
    assert "ANSWER STYLE = SIMPLE" in out["simple"]["system"] and "ANSWER STYLE = TECHNICAL" in out["technical"]["system"]
    assert "### Evidence" in out["technical"]["system"] and "Words used" in out["simple"]["system"]
    assert out["simple"]["stream_kw"]["max_tokens"] < out["technical"]["stream_kw"]["max_tokens"]
    assert chat.MODE_CFG["simple"]["k"] < chat.MODE_CFG["technical"]["k"]


def test_followups_are_stripped_from_history(monkeypatch):
    seen = {}
    _fake_llm(monkeypatch, seen)
    hist = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "Hello.\n<<FOLLOWUPS>> x? | y?"}]
    list(chat.answer("What does TP53 do?", history=hist))
    assert all("<<FOLLOWUPS>>" not in m["content"] for m in seen["stream_msgs"][1:-1])


def test_explain_concept_adds_web_sources(monkeypatch):
    tools._web_lookup.cache_clear()
    monkeypatch.setattr("backend.rag.gemini_client.web_search",
                        lambda prompt, **kw: {"text": "Apoptosis is programmed cell death.",
                                              "sources": [{"title": "wikipedia.org", "url": "https://example.org/a"}]})
    seen = {}
    _fake_llm(monkeypatch, seen, {"name": "explain_concept", "arguments": '{"term": "apoptosis"}'})
    events = list(chat.answer("I don't know what apoptosis is"))
    web = [s for e in events if e["type"] == "sources" for s in e["sources"] if s["tier"] == "W"]
    assert web and web[0]["label"] == "Web: wikipedia.org" and web[0]["url"] == "https://example.org/a"
    assert "programmed cell death" in seen["tools"][0]


def test_explain_concept_failure_is_not_cached(monkeypatch):
    tools._web_lookup.cache_clear()
    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: True)

    def boom(*a, **k):
        raise RuntimeError("quota")
    monkeypatch.setattr("backend.rag.gemini_client.web_search", boom)
    assert "error" in tools.explain_concept("ic50")
    monkeypatch.setattr("backend.rag.gemini_client.web_search", lambda p, **k: {"text": "ok", "sources": [{"title": "a", "url": "u"}]})
    assert tools.explain_concept("ic50")["general_explanation"] == "ok"


def test_il6_alias_and_dense_size_mismatch():
    assert store.find_gene("IL-6")["symbol"] == store.find_gene("IL6")["symbol"]
    assert retriever.search("TP53", query_vec=[0.1] * 7)["hits"]  # wrong-size vector is ignored, not a crash


SAMPLE = {"id": "HNC061", "total_genes": 24, "drugs": [
    {"drug": "Docetaxel", "positive": 3, "opposing": 1, "genes": [
        {"gene": "BAX", "status": "responding", "fold_change": 2.1}, {"gene": "TP53", "status": "responding", "fold_change": 1.8},
        {"gene": "PTEN", "status": "responding", "fold_change": 1.4}, {"gene": "ABCG2", "status": "opposing", "fold_change": 2.5}]},
    {"drug": "Cisplatin", "positive": 3, "opposing": 1, "genes": [
        {"gene": "BAX", "status": "responding", "fold_change": 1.5}, {"gene": "TP53", "status": "responding", "fold_change": 1.2},
        {"gene": "ABCG2", "status": "responding", "fold_change": 0.6}, {"gene": "PTEN", "status": "opposing", "fold_change": 0.7}]},
    {"drug": "Methotrexate", "positive": 1, "opposing": 3, "genes": [
        {"gene": "BAX", "status": "responding", "fold_change": 1.1}, {"gene": "TP53", "status": "opposing", "fold_change": 0.9},
        {"gene": "PTEN", "status": "opposing", "fold_change": 0.8}, {"gene": "IL-6", "status": "opposing", "fold_change": 1.9}]},
]}


def test_insight_facts_are_computed_not_guessed():
    f = insights.facts(SAMPLE)
    assert f["top"] == ["Docetaxel", "Cisplatin"] and f["tie_at_top"]
    assert [d["rank"] for d in f["ranked"]] == [1, 1, 2]
    assert f["responding_for_all_drugs"] == ["BAX"]
    assert "IL-6" not in f["genes_not_entered"] and "GSK3B" in f["genes_not_entered"]
    cohort = insights.facts(SAMPLE, cohort=[SAMPLE, {"drugs": [{"drug": "Methotrexate", "positive": 5, "genes": []}]}])
    assert cohort["cohort"]["times_ranked_first"] == {"Docetaxel": 1, "Cisplatin": 1, "Methotrexate": 1}


def test_insights_never_send_patient_id(monkeypatch):
    seen = {}
    _fake_llm(monkeypatch, seen)
    events = list(insights.explain(SAMPLE, mode="simple"))
    prompt = json.dumps(seen["stream_msgs"])
    assert "HNC061" not in prompt and "Prediction result" in prompt and "STYLE = SIMPLE" in prompt
    labels = [s["label"] for e in events if e["type"] == "sources" for s in e["sources"]]
    assert "Prediction result" in labels and "Sheet: BAX" in labels
    assert events[-1]["type"] == "done"


def test_chat_uses_page_context(monkeypatch):
    seen = {}
    _fake_llm(monkeypatch, seen)
    list(chat.answer("why is the top drug first?", page_context={"tab": "predict", "result": SAMPLE}))
    assert "[Prediction result]" in seen["user"] and "HNC061" not in seen["user"]


def test_explain_concept_refuses_panel_genes(monkeypatch):
    monkeypatch.setattr("backend.rag.gemini_client.available", lambda: True)
    monkeypatch.setattr("backend.rag.gemini_client.web_search", lambda *a, **k: pytest.fail("web called for a gene"))
    assert "get_gene" in tools.explain_concept("TP53")["error"]


def test_thought_signature_survives_the_tool_round_trip():
    from backend.rag import gemini_client as mc
    msg = mc._message_from_candidate({"content": {"parts": [
        {"functionCall": {"name": "study_overview", "args": {}}, "thoughtSignature": "abc"}]}})
    _, contents, _ = mc._to_gemini([{"role": "assistant", **msg}])
    assert contents[0]["parts"][0]["thoughtSignature"] == "abc"


def test_quota_error_is_explained():
    err = RuntimeError("x")
    err.response = type("R", (), {"status_code": 429})()
    assert "usage limit" in chat.llm_error_message(err)


# ---------- FAISS vector index ----------
import numpy as np  # noqa: E402

from backend.rag import vector_index  # noqa: E402


@pytest.fixture
def fresh_index():
    vector_index._load.cache_clear()
    yield
    vector_index._load.cache_clear()


def test_faiss_index_is_built_and_used(fresh_index):
    s = vector_index.status()
    assert s["backend"] == "faiss", s
    assert s["vectors"] == len(store.corpus()) and s["index_type"] == "IndexFlatIP" and s["metric"] == "cosine"


def test_faiss_matches_exact_numpy_search(fresh_index):
    v = np.load(vector_index.VECTORS_FILE).astype(np.float32)
    m = v / np.linalg.norm(v, axis=1, keepdims=True)
    for i in range(0, len(v), 15):
        ids, sims = vector_index.search(v[i], k=10)
        exact = m @ m[i]
        assert ids[0] == i and abs(sims[0] - 1) < 1e-4  # a chunk's own vector is its best match
        np.testing.assert_allclose(sims, np.sort(exact)[::-1][:10], atol=1e-4)  # same scores as exact search
        np.testing.assert_allclose(exact[ids], sims, atol=1e-4)


def test_dense_search_finds_chunk_by_meaning(fresh_index, monkeypatch):
    monkeypatch.setattr("backend.rag.retriever.dense_ready", lambda: True)
    corpus = store.corpus()
    i = next(n for n, c in enumerate(corpus) if c["citation"] == "Sheet: ERCC1")
    vec = np.load(vector_index.VECTORS_FILE)[i]
    hits = retriever.search("excision repair", k=6, query_vec=vec)["hits"]
    assert "Sheet: ERCC1" in [h["citation"] for h in hits[:3]]


def test_stale_index_falls_back_to_numpy(fresh_index, monkeypatch):
    monkeypatch.setattr(vector_index, "corpus_fingerprint", lambda: "changed")
    s = vector_index.status()
    assert s["backend"] == "numpy" and "stale" in s["fallback_reason"]
    assert len(vector_index.search(np.load(vector_index.VECTORS_FILE)[0], k=5)[0]) == 5


def test_missing_faiss_falls_back_to_numpy(fresh_index, monkeypatch):
    monkeypatch.setattr(vector_index, "faiss", None)
    assert vector_index.status()["backend"] == "numpy"


def test_other_embedding_model_disables_dense_search(fresh_index, monkeypatch):
    monkeypatch.setattr("backend.rag.gemini_client.EMBED_MODEL", "some-other-embedding-model")
    assert not retriever.dense_ready()


def test_health_reports_vector_index(fresh_index):
    from fastapi.testclient import TestClient

    from backend.main import app
    vi = TestClient(app).get("/api/health").json()["vector_index"]
    assert vi["backend"] == "faiss" and vi["vectors"] == len(store.corpus())


# ---------- paper-level questions, procedures, primers, one popup per passage ----------
from backend.rag import paper_topics  # noqa: E402

PAPER_QUESTIONS = [
    ("What methodology did the in-vitro paper use?", ["iv_methods", "iv_rtpcr", "iv_mtt", "iv_western"]),
    ("Explain the materials and methods", ["iv_methods", "iv_dnafrag", "iv_scratch_colony"]),
    ("How was the study done?", ["iv_methods"]),
    ("How was the RT-PCR test done in the in-vitro paper?", ["iv_rtpcr"]),
    ("how were the gene values obtained?", ["iv_rtpcr"]),
    ("How was the data created", ["iv_rtpcr"]),
    ("How did they calculate the fold change?", ["iv_rtpcr"]),
    ("How was the MTT assay done to find IC50?", ["iv_mtt"]),
    ("wound healing and colony formation assay method", ["iv_scratch_colony"]),
    ("western blot protocol", ["iv_western"]),
    ("DNA fragmentation procedure", ["iv_dnafrag"]),
    ("What are the primers for BAX?", ["iv_primers"]),
    ("which software was used for in silico analysis, e.g. cytoscape", ["iv_insilico"]),
    ("What are the hub genes?", ["iv_insilico_results"]),
    ("What statistical test did they use?", ["iv_stats"]),
    ("What is the in-vitro paper about?", ["iv_overview"]),
    ("why did these scientists even bother doing this work?", ["iv_overview"]),
    ("what were the shortcomings of their approach?", ["iv_conclusion"]),
    ("What is the aim of the study?", ["iv_overview"]),
    ("What did the study find?", ["iv_results"]),
    ("What are the limitations of the research?", ["iv_conclusion"]),
    ("What is the conclusion of the paper?", ["iv_conclusion"]),
    ("Who are the authors and who funded the work?", ["iv_info"]),
    ("Are there any errors in the paper?", ["iv_inconsistencies"]),
    ("What is the review paper about?", ["rv_overview"]),
    ("What is the conclusion of the review paper?", ["rv_conclusion"]),
    ("What epigenetic changes does the review describe?", ["rv_epigenetics"]),
    ("What signalling pathways are deregulated in HNSCC?", ["rv_pathways"]),
    ("Why do patients develop chemotherapy resistance?", ["rv_resistance"]),
    ("What is this project about?", ["project_overview", "iv_overview"]),
]


@pytest.mark.parametrize("question,keys", PAPER_QUESTIONS)
def test_paper_questions_retrieve_the_full_sections(question, keys):
    got = [h.get("key") for h in retriever.search(question, k=6)["hits"]]
    assert all(k in got for k in keys), (question, got)
    assert retriever.search(question, k=6)["confidence"] == "high"


@pytest.mark.parametrize("question", ["What does ERCC1 do?", "Which genes are upregulated after chemotherapy?",
                                      "why is the top drug first?", "best pizza recipe in Rome",
                                      "who won the football world cup", "Compare BAX and BCL2"])
def test_other_questions_pin_no_paper_section(question):
    assert paper_topics.sections_for(question) == []


def test_every_pinnable_section_exists():
    wanted = set(paper_topics.ALL_METHODS) | {k for _, k in paper_topics.SPECIFIC + paper_topics.REVIEW_THEMES}
    for _, iv, rv in paper_topics.GENERAL:
        wanted |= set(iv + rv)
    assert wanted <= set(store.sections())
    enum = next(s for s in tools.SCHEMAS if s["function"]["name"] == "get_paper_section")
    assert set(enum["function"]["parameters"]["properties"]["section"]["enum"]) == set(store.sections())


def test_citation_labels_are_unique_and_bracket_safe():
    labels = [c["citation"] for c in store.corpus()]
    assert len(set(labels)) == len(labels)
    assert not any(ch in label for label in labels for ch in "[]")


def test_popup_gets_the_whole_passage():
    payload = chat._source_payload(store.corpus())
    assert len(payload) == len(store.corpus())
    assert all(p["excerpt"] == c["text"] for p, c in zip(payload, store.corpus()))


def test_primer_table_is_paired_correctly():
    p = store.primers()
    assert len(p) == 29 and {g["symbol"] for g in store.genes() if g["measured_in_paper"]} == set(p)
    assert (p["BAX"]["forward"], p["BAX"]["reverse"]) == ("CATGGGCTGGACATTGGACT", "AAAGTAGGAGAGGAGGCCGT")
    assert (p["PTEN"]["forward"], p["PTEN"]["reverse"]) == ("CTCAGCCGTTACCTGTGTGT", "AGGTTTCCTCTGGTCCTGGT")
    assert tools.get_gene("BAX")["rtpcr_primers_5to3"]["forward"] == "CATGGGCTGGACATTGGACT"
    assert "rtpcr_primers_5to3" not in tools.get_gene("ERCC1")
    assert not any("CATGGGCTGGACATTG TTTTTCAG" in c["text"] for c in store.corpus())  # old jumbled table is gone


def test_method_question_gets_procedure_instructions_and_budget(monkeypatch):
    seen = {}
    _fake_llm(monkeypatch, seen)
    list(chat.answer("How was the RT-PCR done?", mode="technical"))
    assert "COMPLETE procedure" in seen["user"] and "TRIzol" in seen["user"]
    assert seen["stream_kw"]["max_tokens"] == chat.PROCEDURE_TOKENS["technical"]


def test_paper_section_tool_result_becomes_a_clickable_source(monkeypatch):
    seen = {}
    _fake_llm(monkeypatch, seen, {"name": "get_paper_section", "arguments": '{"section": "iv_info"}'})
    events = list(chat.answer("tell me the people behind it"))
    labels = [s["label"] for e in events if e["type"] == "sources" and e.get("append") for s in e["sources"]]
    assert "In-vitro paper: authors and publication details" in labels


def test_literature_tab_excludes_app_summaries():
    from fastapi.testclient import TestClient

    from backend.main import app
    chunks = TestClient(app).get("/api/literature").json()["chunks"]
    assert chunks and {c["source"] for c in chunks} == {"In-vitro paper", "Review paper"}
