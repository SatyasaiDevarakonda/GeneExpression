"""Decides which paper-section summaries a question needs, so they are always retrieved.

Ordinary search ranks small passages and often misses whole-paper questions ("what methodology did they use?") or
returns only part of a procedure. When a question matches a topic here, the full section is pinned into the context.
The sections themselves are written in backend/ingest/paper_summaries.py (corpus entries with a "key")."""
import re

ALL_METHODS = ["iv_methods", "iv_insilico", "iv_mtt", "iv_rtpcr", "iv_scratch_colony", "iv_dnafrag", "iv_western",
               "iv_stats"]

# specific laboratory topics: (pattern, section key)
SPECIFIC = [
    (r"\bprimers?\b", "iv_primers"),
    (r"rt[\s-]?pcr|qrt|real[\s-]?time pcr|\bcdna\b|trizol|rna (isolation|extraction)|reverse transcri|thermal cycl|"
     r"β-actin|beta[\s-]?actin|housekeeping|(ddct|delta[\s-]?delta|ΔΔ ?ct)|"
     r"fold[\s-]?change.{0,40}(calculat|obtain|measur|deriv|g[oe]t)|(calculat|obtain|measur|deriv)\w*.{0,40}fold[\s-]?change|"
     r"how.{0,40}(gene|expression|fig\.? ?6).{0,30}(values?|measur|data|result)|"
     r"how.{0,30}(data|values?|numbers?).{0,30}(creat|generat|obtain|come|came|collect|produc)", "iv_rtpcr"),
    (r"\bmtt\b|cell viability|viability assay|cytotoxicity (assay|test)|how.{0,40}ic[\s-]?50|cell culture|"
     r"how.{0,30}cells?.{0,20}(grow|grown|cultur)|\bdmem\b", "iv_mtt"),
    (r"scratch|wound|migration (assay|test|method)|colony|clonogenic", "iv_scratch_colony"),
    (r"dna fragment|dna ladder|ladder assay|agarose", "iv_dnafrag"),
    (r"western|immunoblot|sds[\s-]?page|protein (isolation|extraction|estimation)|bradford", "iv_western"),
    (r"statistic|t[\s-]?test|replicat|triplicate|p[\s-]?value|significance (star|level|mark)|what do(es)? the stars?", "iv_stats"),
    (r"in[\s-]?silico|disgenet|swiss ?target|venny|shiny ?go|\bstring database|cytoscape|cyto ?hubba|bioinformatic|"
     r"computer(-| )(based )?analys|network analysis method|docking", "iv_insilico"),
    (r"hub genes?|\bppi\b|protein[\s-]protein|enrich(ed|ment)|\bkegg\b|\badmet\b|pkcsm|pharmacokinetic|"
     r"(drug|docetaxel|methotrexate|dtx|mtx).{0,30}(toxicity|absorption|side effect)|"
     r"(toxicity|absorption|side effect)s?.{0,30}(drug|docetaxel|methotrexate|dtx|mtx)", "iv_insilico_results"),
]

GENERAL_METHOD = re.compile(
    r"methodolog|\bmethods?\b|materials|\bprotocols?\b|\bprocedures?\b|workflow|experimental (design|setup|approach)|"
    r"how (was|were|did) (the |this |they |you )?(study|research|experiment|test|lab work|analysis|authors?)", re.I)

# whole-paper topics: pattern -> (in-vitro keys, review keys)
GENERAL = [
    (r"why (did|was|were|do|does|is) .{0,40}(scientists?|researchers?|authors?|team|study|research|paper|work)|"
     r"rationale|research (gap|question)|"
     r"(what is|what's|tell me about|explain|summar\w+|overview|abstract|aim|objective|purpose|goal|motivation)"
     r".{0,50}\b(paper|study|research|article|review)\b|"
     r"\b(paper|study|research|article|review)\b.{0,40}(about|aim|objective|purpose|summar|overview|abstract)",
     ["iv_overview"], ["rv_overview"]),
    (r"\b(main |key |overall )?(results?|findings?|outcomes?)\b|what (did|does) (the |this |they |you )?"
     r"(\w+ )?(study |paper |research |review )?(find|found|show|observe|discover|report)", ["iv_results"], ["rv_conclusion"]),
    (r"conclu|take[\s-]?aways?|limitation|drawback|weakness|shortcoming|future (work|direction|scope|studies|research)|"
     r"discussion", ["iv_conclusion"], ["rv_conclusion"]),
    (r"\bauthors?\b|who (wrote|conducted|did|published|funded)|\bjournal\b|publish|\bdoi\b|fund(ed|ing)|"
     r"universit|institut|conflicts? of interest|data availab", ["iv_info"], ["rv_overview"]),
    (r"inconsisten|contradict|\bmistakes?\b|\berrors?\b.{0,30}paper|paper.{0,30}\berrors?\b|points? to (verify|check)",
     ["iv_inconsistencies"], []),
]

# review-paper subjects (only pinned when the wording is clearly about the review's themes)
REVIEW_THEMES = [
    (r"epigenetic|dna methylation|histone|non[\s-]?coding rna|microrna|mirna", "rv_epigenetics"),
    (r"signal+ing pathways?|deregulated pathways?|\bhpv\b", "rv_pathways"),
    (r"(therapy|therapeutic|treatment|chemo\w*|radio\w*) resistance|resistance mechanism|why.{0,40}resistan|"
     r"(treatment|therapy|therapies).{0,40}(hnscc|head and neck|review)|(hnscc|head and neck).{0,40}(treatment|therap)",
     "rv_resistance"),
]

PROJECT = re.compile(r"\b(this|the|our) (project|website|web ?site|app|dashboard|tool|platform|system)\b", re.I)
REVIEW_WORD = re.compile(r"\breview\b", re.I)
IN_VITRO_WORD = re.compile(r"in[\s-]?vitro|lab(oratory)? (paper|study)|\bkb\b", re.I)
# questions about the live prediction result are answered from page context, not from the paper
PREDICTION = re.compile(r"\bpredict|\b(this|these|my|the) (result|ranking)s?\b|top drug|ranked", re.I)
MAX_PINS = len(ALL_METHODS)


def sections_for(question: str) -> list[str]:
    """Section keys to pin, most important first; empty for ordinary gene/drug questions."""
    q = question.strip()
    review, invitro = bool(REVIEW_WORD.search(q)), bool(IN_VITRO_WORD.search(q))
    keys: list[str] = []

    if PROJECT.search(q):
        keys.append("project_overview")
    specific = [key for pat, key in SPECIFIC if re.search(pat, q, re.I)]
    themes = [key for pat, key in REVIEW_THEMES if re.search(pat, q, re.I)]

    if GENERAL_METHOD.search(q):
        if review and not invitro:
            keys.append("rv_overview")  # the review's method is its literature search
        elif specific:
            keys += ["iv_methods"]
        else:
            keys += ALL_METHODS  # "what was the methodology" -> the complete procedure
    keys += specific
    keys += themes

    if not PREDICTION.search(q) and not specific:
        for pat, iv_keys, rv_keys in GENERAL:
            if re.search(pat, q, re.I):
                if review and not invitro:
                    keys += rv_keys
                elif invitro or not review:
                    keys += iv_keys
                    if not invitro and re.search(r"\bpapers\b|\bboth\b|\bproject\b", q, re.I):
                        keys += rv_keys
                if review and invitro:
                    keys += rv_keys
    if "project_overview" in keys and len(keys) == 1:
        keys += ["iv_overview", "rv_overview"]
    return list(dict.fromkeys(keys))[:MAX_PINS]
