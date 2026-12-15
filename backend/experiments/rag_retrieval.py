"""Does the assistant's documentation search (RAG) get better with embeddings?

Labelled questions a reviewer, a judge or a new engineer would ask, each with the documentation files that answer it (any one
counts). The retrievers, all over the same sections and all returning at most two sections per file:
  lexical   weighted full-text rank in PostgreSQL: the shipped search (linkage.assistant.docs_index)
  semantic  sentence embeddings (BAAI/bge-small-en-v1.5, computed here in memory), cosine similarity
  hybrid    weighted reciprocal rank fusion, semantic 2 : lexical 1
  rrf 1:1   the same fusion with equal weights
Two question sets: A was written first and used while trying the fusions, B was written after the weights were fixed and
changed nothing. Metric: hit@K = share of questions where one of the top K sections (at most two per file) comes from an
acceptable file.
Result and decision: docs/evaluation/rag_retrieval.md.   Needs `pip install fastembed`.

    python backend/experiments/rag_retrieval.py [--database-url URL]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import psycopg

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend" / "src"))
from linkage import config  # noqa: E402
from linkage.assistant import docs_index  # noqa: E402

QUESTIONS_A: list[tuple[str, set[str]]] = [
    ("How do I run the whole project with one command?", {"README.md", "docs/runbook.md"}),
    ("Which database indexes exist and why?", {"docs/data-model/schema.md", "docs/data-model/query_plans.md"}),
    ("What does the late batch do and how is it linked?", {"docs/runbook.md", "docs/evaluation/README.md", "README.md", "docs/onboarding.md"}),
    ("How was the sealed test set split from the dev data?", {"DATA.md", "docs/evaluation/README.md"}),
    ("What are the known limitations of the system?", {"docs/limitations.md"}),
    ("Which kinds of noise cause the most missed matches?", {"docs/evaluation/error_analysis_dev.md", "docs/evaluation/error_analysis_test.md"}),
    ("How does the chat assistant keep its SQL tool read-only?", {"docs/assistant.md"}),
    ("How good is the probability calibration?", {"docs/evaluation/ablations.md", "docs/evaluation/README.md", "docs/evaluation/error_analysis_dev.md"}),
    ("How do I add a new data source without writing code?", {"docs/onboarding.md", "docs/runbook.md"}),
    ("How is the API protected with a token?", {"docs/runbook.md", "docs/limitations.md", "README.md", "docs/api.md"}),
    ("What does the review band mean and how much work is it for reviewers?", {"docs/evaluation/error_analysis_dev.md", "docs/api.md", "README.md", "docs/evaluation/README.md"}),
    ("How was the synthetic data generated?", {"DATA.md"}),
    ("Where was the AI coding agent wrong?", {"AI_USAGE.md"}),
    ("What does the match endpoint return?", {"docs/api.md", "docs/api/examples.md"}),
    ("How are the link and review thresholds chosen?", {"docs/evaluation/README.md", "README.md", "docs/architecture.md", "docs/evaluation/error_analysis_dev.md"}),
    ("Why use consistent clustering instead of connected components?", {"docs/evaluation/ablations.md", "docs/architecture.md", "docs/evaluation/error_analysis_dev.md"}),
    ("What happens when the data is noisier than the training data?", {"docs/evaluation/robustness.md"}),
    ("How long does an online match request take?", {"docs/evaluation/README.md", "docs/data-model/query_plans.md"}),
    ("What is still open in the submission checklist?", {"docs/submission_checklist.md"}),
    ("How do I connect Claude Desktop through MCP?", {"docs/assistant.md"}),
    ("Why is the table not partitioned?", {"docs/data-model/schema.md"}),
    ("Which team member built which part?", {"README.md"}),
    ("How are twins and look-alike patients handled?", {"DATA.md", "docs/evaluation/error_analysis_dev.md"}),
    ("What fields does the pharmacy source have?", {"DATA.md"}),
    ("Which blocking pass uses the phone number?", {"docs/evaluation/blocking_passes.md", "docs/data-model/schema.md", "docs/architecture.md", "docs/evaluation/ablations.md"}),
    ("Can the language model change a patient link on its own?", {"docs/assistant.md", "AI_USAGE.md"}),
    ("How do I reset the database and start again?", {"docs/runbook.md"}),
    ("What happens with a record that only has a name?", {"docs/api/examples.md", "docs/limitations.md", "docs/api.md", "README.md", "docs/evaluation/error_analysis_dev.md"}),
]

QUESTIONS_B: list[tuple[str, set[str]]] = [
    ("How much faster did the blocking indexes make the lookup?", {"docs/data-model/query_plans.md", "docs/data-model/schema.md"}),
    ("Which questions should I expect from the judges?", {"docs/demo_script.md"}),
    ("How is a new data source described in a file?", {"docs/onboarding.md"}),
    ("What work was handed to the two teammates?", {"docs/TASKS_FOR_TEAMMATES.md"}),
    ("Is semantic blocking worth adding to the candidate pairs?", {"docs/evaluation/semantic_blocking.md"}),
    ("How do I check the project against the hackathon brief?", {"docs/submission_checklist.md"}),
    ("How was the difficulty of the data tuned?", {"DATA.md"}),
    ("Which values in the data count as missing?", {"DATA.md"}),
    ("How does the project avoid building SQL from strings?", {"docs/data-model/schema.md", "docs/architecture.md"}),
    ("What does the swapped given and family name example show?", {"docs/api/examples.md"}),
    ("What did the agent get wrong when it added the Groq provider?", {"AI_USAGE.md"}),
    ("What changes between rehearsal and the event day?", {"docs/runbook.md", "docs/submission_checklist.md"}),
    ("How do I retrain the model on new data?", {"docs/runbook.md"}),
    ("Where is the code for the review queue?", {"docs/architecture.md", "README.md"}),
    ("What is the rehearsal test partition for?", {"docs/evaluation/README.md", "DATA.md"}),
]

MODEL = "BAAI/bge-small-en-v1.5"
RRF_K = 60
KS = (1, 3, 5)
METHODS = ("lexical", "semantic", "hybrid", "rrf 1:1")


def _fuse(rankings: list[tuple[list[int], float]]) -> list[tuple[int, float]]:
    score: dict[int, float] = {}
    for ids, weight in rankings:
        for pos, cid in enumerate(ids):
            score[cid] = score.get(cid, 0.0) + weight / (RRF_K + pos + 1)
    return sorted(score.items(), key=lambda kv: kv[1], reverse=True)


class Semantic:
    def __init__(self, conn) -> None:
        from fastembed import TextEmbedding
        self.model = TextEmbedding(MODEL)
        rows = conn.execute("SELECT chunk_id, heading, body FROM doc_chunk ORDER BY chunk_id").fetchall()
        self.ids = [r[0] for r in rows]
        self.matrix = self._unit(np.array(list(self.model.embed([f"{h}\n{b[:docs_index.MAX_CHUNK]}" for _, h, b in rows])), dtype=np.float32))

    @staticmethod
    def _unit(v):
        return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)

    def ranking(self, question: str, n: int = docs_index.CANDIDATES) -> list[tuple[int, float]]:
        q = self._unit(np.array(next(iter(self.model.query_embed([question]))), dtype=np.float32))
        sims = self.matrix @ q
        return [(self.ids[i], float(sims[i])) for i in np.argsort(-sims)[:n]]


def _retrieve(conn, sem: Semantic, method: str, question: str) -> list[dict]:
    lex = docs_index.lexical_ranking(conn, question)
    if method == "lexical":
        return docs_index.select(conn, lex, max(KS))
    sr = sem.ranking(question)
    if method == "semantic":
        return docs_index.select(conn, sr, max(KS))
    weights = (2.0, 1.0) if method == "hybrid" else (1.0, 1.0)
    return docs_index.select(conn, _fuse([([c for c, _ in sr], weights[0]), ([c for c, _ in lex], weights[1])]), max(KS))


def _score(conn, sem, questions) -> dict:
    hits = {m: dict.fromkeys(KS, 0) for m in METHODS}
    rows = []
    for question, ok in questions:
        entry = {"question": question}
        for m in METHODS:
            got = _retrieve(conn, sem, m, question)
            first = next((n + 1 for n, h in enumerate(got) if h["path"] in ok), None)
            entry[m] = first
            for k in KS:
                hits[m][k] += bool(first and first <= k)
        rows.append(entry)
    n = len(questions)
    return {"questions": n, "hit_at_k": {m: {str(k): round(v / n, 3) for k, v in d.items()} for m, d in hits.items()}, "per_question": rows}


def run(url: str) -> dict:
    conn = psycopg.connect(url, autocommit=True)
    docs_index.sync(conn)                                  # the index matches the files on disk
    sections = conn.execute("SELECT count(*) FROM doc_chunk").fetchone()[0]
    sem = Semantic(conn)
    return {"model": MODEL, "sections": sections, "weights": {"semantic": 2.0, "lexical": 1.0},
            "A": _score(conn, sem, QUESTIONS_A), "B": _score(conn, sem, QUESTIONS_B)}


def to_markdown(r: dict) -> str:
    names = {"lexical": "**lexical, full-text only (shipped)**", "semantic": "semantic only", "hybrid": "hybrid, semantic 2 : lexical 1",
             "rrf 1:1": "hybrid, equal weights"}
    lines = ["# Documentation search (RAG): does adding embeddings help?", "",
             f"The assistant answers questions about the project by searching its own documentation ({r['sections']} sections). "
             f"This compares the full-text search it used before with sentence embeddings (`{r['model']}`, a 33M-parameter model "
             "that runs on the CPU, no external service) and with a fusion of the two. "
             "A question counts as answered at K when one of the top K sections (at most two per file) comes from a file that "
             "contains the answer. The questions and the accepted files are in `backend/experiments/rag_retrieval.py`; the labels "
             "are the team's judgement, so differences of a question or two are noise.", "",
             f"**Set A** ({r['A']['questions']} questions) was used while trying the fusions. "
             f"**Set B** ({r['B']['questions']} questions) was written after the fusion weights were fixed and changed nothing.", ""]
    for key, title in (("A", "Set A"), ("B", "Set B (held out)")):
        lines += [f"## {title}", "", "| retriever | hit@1 | hit@3 | hit@5 |", "|---|---|---|---|"]
        for m in METHODS:
            d = r[key]["hit_at_k"][m]
            lines.append(f"| {names[m]} | {d['1']:.0%} | {d['3']:.0%} | {d['5']:.0%} |")
        lines.append("")
    n_all = r["A"]["questions"] + r["B"]["questions"]
    pooled = {m: {k: round(r["A"]["hit_at_k"][m][str(k)] * r["A"]["questions"]) + round(r["B"]["hit_at_k"][m][str(k)] * r["B"]["questions"])
                  for k in KS} for m in METHODS}
    lines += [f"## Both sets together ({n_all} questions; questions answered)", "", "| retriever | hit@1 | hit@3 | hit@5 |", "|---|---|---|---|"]
    for m in METHODS:
        lines.append(f"| {names[m]} | {pooled[m][1]} | {pooled[m][3]} | {pooled[m][5]} |")
    best = max(METHODS[1:], key=lambda m: (pooled[m][3], pooled[m][5]))
    gain = pooled[best][3] - pooled["lexical"][3]
    lines += ["", "## Decision", "",
              f"The best alternative at hit@3 is “{best}”, {gain:+d} question(s) out of {n_all} against the full-text search "
              f"({gain / n_all:+.0%}). One question is {1 / n_all:.0%} of the set, so a difference this size is not evidence of a better "
              "retriever. " + ("The shipped search stays full-text only: it needs nothing but PostgreSQL and is "
                               "deterministic, and the measured gain does not pay for an embedding dependency, a migration and a model "
                               "download. Semantic search did answer some questions the full-text search misses (listed below), so it "
                               "is the first thing to revisit if the documentation grows. The per-file limit (two sections from one file) is the part "
                               "that did help; it is in the shipped search." if gain < 0.10 * n_all else
                               "The gain is large enough to justify an embedding layer; see the pull request that adds it."), ""]
    misses = [q for q in r["A"]["per_question"] + r["B"]["per_question"] if not q["lexical"] or q["lexical"] > 3]
    lines += ["Questions the shipped search does not answer in its top 3: " +
              ("; ".join(f"“{q['question']}” (rank {q['lexical'] or 'none'}; semantic {q['semantic'] or 'none'})" for q in misses)
               or "none") + ".", ""]
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--database-url", default=config.database_url())
    ap.add_argument("--out-dir", type=Path, default=ROOT / "docs" / "evaluation")
    args = ap.parse_args()
    result = run(args.database_url)
    text = to_markdown(result)
    print(text)
    (args.out_dir / "rag_retrieval.md").write_text(text, encoding="utf-8")
    (args.out_dir / "rag_retrieval.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
