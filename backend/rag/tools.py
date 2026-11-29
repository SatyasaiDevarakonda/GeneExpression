"""Structured tools the LLM can call so counts/filters/comparisons come from the data, not from memory.
explain_concept is the one exception: it looks up a GENERAL concept on the web (Tier W), never study results."""
from functools import lru_cache

from . import gemini_client as mc
from . import store

STATUS_WORD = {"up": "upregulated", "down": "downregulated"}


def _brief(g: dict) -> dict:
    return {
        "symbol": g["symbol"], "sheet_symbol": g["raw_symbol"], "full_name": g["full_name"],
        "category": g["category"], "status_after_chemo_sheet2": STATUS_WORD[g["status_after_chemo"]],
        "pathways": g["pathways"], "measured_in_paper": g["measured_in_paper"],
        "cite_as": f"[Sheet: {g['symbol']}]",
    }


def _full(g: dict) -> dict:
    d = _brief(g)
    d["role_in_OSCC_sheet1"] = g["role"]
    d["functional_class_app_curated"] = g["functional_class"]
    if g["drug_data"]:
        d["fig6_rtpcr_fold_change"] = {x["drug"]: f"{x['fold_change']} ({x['significance']})" for x in g["drug_data"]}
        d["fig6_cite_as"] = "[In-vitro paper Fig. 6]"
    primer = store.primers().get(g["symbol"])
    if primer:
        d["rtpcr_primers_5to3"] = {"forward": primer["forward"], "reverse": primer["reverse"],
                                   "cite_as": f"[{store.sections()['iv_primers']['citation']}]"}
    if g["sheet_paper_conflict"]:
        d["discrepancy"] = g["sheet_paper_conflict"]
    if g["flags"]:
        d["flags"] = g["flags"]
    return d


def get_gene(symbol: str):
    g = store.find_gene(symbol)
    return _full(g) if g else {"error": f"'{symbol}' is not in the 54-gene panel"}


def list_genes(status: str | None = None, category_contains: str | None = None, pathway_contains: str | None = None,
               functional_class: str | None = None, measured_in_paper: bool | None = None,
               fig6_direction: str | None = None, discrepancy_only: bool = False):
    out = []
    for g in store.genes():
        if status and g["status_after_chemo"] != ("up" if status.lower().startswith("up") else "down"):
            continue
        if category_contains and category_contains.lower() not in g["category"].lower():
            continue
        if pathway_contains and not any(pathway_contains.lower() in p.lower() for p in g["pathways"]):
            continue
        if functional_class and g["functional_class"] != functional_class:
            continue
        if measured_in_paper is not None and g["measured_in_paper"] != measured_in_paper:
            continue
        if fig6_direction and not any(x["direction"] == fig6_direction for x in g["drug_data"]):
            continue
        if discrepancy_only and not g["sheet_paper_conflict"]:
            continue
        out.append(g)
    return {"count": len(out), "genes": [{"symbol": g["symbol"], "status": STATUS_WORD[g["status_after_chemo"]],
                                          "category": g["category"]} for g in out],
            "cite_as": "[Sheet 2: gene status]"}


def compare_genes(symbols: list[str]):
    res = []
    for s in symbols[:6]:
        g = store.find_gene(s)
        res.append(_full(g) if g else {"error": f"'{s}' is not in the panel"})
    return {"genes": res}


def pathway_summary(name: str):
    matches = {p: gs for p, gs in store.pathways().items() if name.lower() in p.lower()}
    if not matches:
        return {"error": f"No pathway matching '{name}'", "available": list(store.pathways())}
    out = {}
    for p, gs in matches.items():
        out[p] = {
            "n_genes": len(gs),
            "upregulated": [g["symbol"] for g in gs if g["status_after_chemo"] == "up"],
            "downregulated": [g["symbol"] for g in gs if g["status_after_chemo"] == "down"],
        }
    return {"pathways": out, "cite_as": "[Sheet 2: gene status]"}


def study_overview():
    gs = store.genes()
    up = [g["symbol"] for g in gs if g["status_after_chemo"] == "up"]
    return {
        "total_genes": len(gs), "upregulated_count": len(up), "downregulated_count": len(gs) - len(up),
        "upregulated": up, "measured_by_rtpcr_in_paper": sum(g["measured_in_paper"] for g in gs),
        "discrepancies_sheet_vs_paper": [g["symbol"] for g in gs if g["sheet_paper_conflict"]],
        "pathways": list(store.pathways()),
        "cite_as": "[Sheet 2: gene status]",
    }


def get_paper_section(section: str):
    c = store.sections().get(section)
    if not c:
        return {"error": f"unknown section '{section}'", "available": list(store.sections())}
    return {"section": section, "tier": c["tier"], "text": c["text"], "cite_as": f"[{c['citation']}]"}


WEB_PROMPT = ("Explain the general scientific concept '{term}' for someone reading about gene expression after "
              "chemotherapy in oral cancer. 4-6 sentences, factual, no medical advice. Include a one-line plain-language "
              "definition first. Rely on authoritative sources (NCBI/NIH, NCI, MedlinePlus, genome.gov, Wikipedia, "
              "university or textbook pages), not blogs or commercial sites.")


# Raises on failure, so failures are never cached.
@lru_cache(maxsize=256)
def _web_lookup(term: str) -> dict:
    found = mc.web_search(WEB_PROMPT.format(term=term))
    if not found["text"] or not found["sources"]:
        raise LookupError("no grounded answer")  # without a source link it cannot be cited
    return found


def explain_concept(term: str):
    term = " ".join(str(term).split())[:80]
    if not term:
        return {"error": "no term given"}
    if store.find_gene(term):  # panel genes are answered from the gene cards, never from the web
        return {"error": f"'{term}' is a panel gene: use get_gene and the CONTEXT gene card instead of the web"}
    if not mc.available():
        return {"error": "web lookup unavailable (no API key); explain using the project data only"}
    try:
        found = _web_lookup(term.lower())
    except Exception:
        return {"error": "web lookup failed; explain using the project data only and say the lookup was unavailable"}
    sources = [{"label": f"Web: {s['title']}", "url": s["url"]} for s in found["sources"]]
    return {"term": term, "general_explanation": found["text"], "web_sources": sources,
            "cite_as": " ".join(f"[{s['label']}]" for s in sources) or "[Web]",
            "note": "If this text is not about the concept asked, say the lookup found nothing useful. "
                    "Tier W = general web knowledge, not this study's data. Connect it to the project using the data tools/CONTEXT."}


FUNCS = {
    "get_gene": get_gene, "list_genes": list_genes, "compare_genes": compare_genes,
    "pathway_summary": pathway_summary, "study_overview": study_overview, "explain_concept": explain_concept,
    "get_paper_section": get_paper_section,
}

SCHEMAS = [
    {"type": "function", "function": {
        "name": "get_gene", "description": "Full record for one gene of the 54-gene panel (accepts aliases like CAS3, IGF1R).",
        "parameters": {"type": "object", "properties": {"symbol": {"type": "string"}}, "required": ["symbol"]}}},
    {"type": "function", "function": {
        "name": "list_genes",
        "description": "Filter the panel. Use for any question about counts or 'which genes ...'. All filters optional and combined with AND.",
        "parameters": {"type": "object", "properties": {
            "status": {"type": "string", "enum": ["up", "down"], "description": "Sheet 2 status after chemotherapy"},
            "category_contains": {"type": "string", "description": "Substring of the functional category, e.g. 'DNA repair'"},
            "pathway_contains": {"type": "string", "description": "Substring of a pathway name, e.g. 'PI3K', 'Apoptosis'"},
            "functional_class": {"type": "string", "enum": ["pro-survival", "pro-death", "context-dependent"]},
            "measured_in_paper": {"type": "boolean"},
            "fig6_direction": {"type": "string", "enum": ["up", "down"], "description": "Direction seen with either drug in Fig. 6"},
            "discrepancy_only": {"type": "boolean", "description": "Only genes where sheet 2 conflicts with the paper"}}}}},
    {"type": "function", "function": {
        "name": "compare_genes", "description": "Side-by-side records for up to 6 genes.",
        "parameters": {"type": "object", "properties": {"symbols": {"type": "array", "items": {"type": "string"}}},
                       "required": ["symbols"]}}},
    {"type": "function", "function": {
        "name": "pathway_summary", "description": "Genes in a pathway/process split into up- and downregulated.",
        "parameters": {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]}}},
    {"type": "function", "function": {
        "name": "study_overview",
        "description": "Panel-level counts and the list of sheet-vs-paper discrepancies. Use for general questions such as "
                       "'what is this project about' or 'what did the study find'.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "get_paper_section",
        "description": "Full text of one section of the team's papers. Use it for ANY question about the papers or the project "
                       "(aim, methods, procedures, primers, results, conclusion, limitations, authors, review topics) when "
                       "CONTEXT does not already contain that section. iv_ = in-vitro paper, rv_ = review paper.",
        "parameters": {"type": "object", "properties": {"section": {"type": "string", "enum": [
            "project_overview", "iv_overview", "iv_methods", "iv_insilico", "iv_mtt", "iv_rtpcr", "iv_primers",
            "iv_scratch_colony", "iv_dnafrag", "iv_western", "iv_stats", "iv_results", "iv_insilico_results",
            "iv_conclusion", "iv_info", "iv_inconsistencies", "rv_overview", "rv_pathways", "rv_epigenetics",
            "rv_resistance", "rv_conclusion"]}}, "required": ["section"]}}},
    {"type": "function", "function": {
        "name": "explain_concept",
        "description": "Web lookup for a GENERAL scientific concept the user does not know or asks to define (e.g. apoptosis, "
                       "fold change, RT-PCR, Ct value, IC50, tumour suppressor, docetaxel's mechanism). Never use it for this "
                       "study's own results; those come from the other tools and CONTEXT.",
        "parameters": {"type": "object", "properties": {"term": {"type": "string", "description": "The concept, 1-5 words"}},
                       "required": ["term"]}}},
]


def run(name: str, args: dict):
    fn = FUNCS.get(name)
    if not fn:
        return {"error": f"unknown tool {name}"}
    try:
        return fn(**args)
    except TypeError as e:
        return {"error": f"bad arguments: {e}"}
