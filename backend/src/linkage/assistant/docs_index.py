"""Retrieval over the project's own documentation, inside PostgreSQL.

Markdown files are split into sections (by heading, long sections by paragraph) and stored in doc_chunk. Search is lexical:
weighted full-text rank (heading counts more than body), an AND match preferred over an OR match, and a trigram similarity
fallback for misspelt queries. At most two sections per file are returned, because the evaluation reports contain near-identical
sections that would otherwise crowd out everything else. No embedding service is needed, so retrieval is deterministic and works
offline. Embeddings (a small local model, alone and fused with this ranking) were measured on 43 labelled questions and did not
beat it by more than noise: docs/evaluation/rag_retrieval.md, backend/experiments/rag_retrieval.py.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import psycopg

from .. import config

MAX_CHUNK = 1400
TOP_LEVEL_FILES = ("README.md", "DATA.md", "AI_USAGE.md")
PER_FILE = 2                # sections returned per file
CANDIDATES = 30             # how deep the ranking looks before the per-file limit
STOPWORDS = frozenset("the and for are was were with what which who how why when where does did can could should would this that "
                      "these those from into about have has had not you your our their its but any all use used using get "
                      "give show tell explain".split())


def doc_files(root: Path | None = None) -> list[Path]:
    root = root or config.REPO_ROOT
    files = [root / f for f in TOP_LEVEL_FILES if (root / f).exists()]
    docs = root / "docs"
    if docs.exists():
        files += sorted(p for p in docs.rglob("*.md"))
    return files


def chunk_markdown(text: str) -> list[tuple[str, str]]:
    """(heading, body) pieces. A heading carries its parent path, e.g. 'Evaluation > Blocking'."""
    pieces: list[tuple[str, str]] = []
    trail: list[tuple[int, str]] = []
    heading, buf, in_fence = "Introduction", [], False

    def flush():
        body = "\n".join(buf).strip()
        if not body:
            return
        paras, cur = re.split(r"\n\s*\n", body), ""
        for para in paras:
            if cur and len(cur) + len(para) > MAX_CHUNK:
                pieces.append((heading, cur.strip()))
                cur = ""
            cur += para + "\n\n"
        if cur.strip():
            pieces.append((heading, cur.strip()[: MAX_CHUNK * 2]))

    for line in text.splitlines():
        if line.startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else re.match(r"^(#{1,4})\s+(.*\S)\s*$", line)
        if m:
            flush()
            buf = []
            level = len(m.group(1))
            trail = [t for t in trail if t[0] < level] + [(level, m.group(2))]
            heading = " > ".join(t[1] for t in trail)
        else:
            buf.append(line)
    flush()
    return pieces


def sync(conn: psycopg.Connection, root: Path | None = None) -> dict:
    """Make doc_chunk match the files on disk. Unchanged files are not touched."""
    root = root or config.REPO_ROOT
    wanted: dict[str, list[tuple[str, str]]] = {}
    for path in doc_files(root):
        wanted[path.relative_to(root).as_posix()] = chunk_markdown(path.read_text(encoding="utf-8", errors="replace"))
    stored: dict[str, list[str]] = {}
    for p, h in conn.execute("SELECT path, content_hash FROM doc_chunk ORDER BY path, position").fetchall():
        stored.setdefault(p, []).append(h)
    updated = 0
    with conn.transaction():
        for gone in set(stored) - set(wanted):
            conn.execute("DELETE FROM doc_chunk WHERE path = %s", (gone,))
        for path, pieces in wanted.items():
            hashes = [hashlib.sha256(f"{h}\n{b}".encode()).hexdigest()[:16] for h, b in pieces]
            if stored.get(path) == hashes:
                continue
            conn.execute("DELETE FROM doc_chunk WHERE path = %s", (path,))
            conn.cursor().executemany(
                "INSERT INTO doc_chunk (path, position, heading, body, content_hash) VALUES (%s, %s, %s, %s, %s)",
                [(path, i, h, b, ch) for i, ((h, b), ch) in enumerate(zip(pieces, hashes))])
            updated += 1
    return {"files": len(wanted), "chunks": sum(len(v) for v in wanted.values()), "files_updated": updated}


# ---- retrieval ----------------------------------------------------------------------------------------------------
def _words(query: str) -> list[str]:
    seen: dict[str, None] = {}
    for w in re.findall(r"[a-z0-9]+", query.lower()):
        if len(w) > 2 and w not in STOPWORDS:
            seen[w] = None
    return list(seen)


def lexical_ranking(conn: psycopg.Connection, query: str, n: int = CANDIDATES) -> list[tuple[int, float]]:
    """(chunk_id, score) best first: full-text rank with an all-terms match preferred, trigram similarity as the fallback."""
    words = _words(query)
    if not words:
        return []
    rows = conn.execute(
        "SELECT chunk_id, ts_rank_cd(tsv, q_or, 32) AS rank, (tsv @@ q_and) AS all_terms "
        "FROM doc_chunk, to_tsquery('english', %(or)s) q_or, plainto_tsquery('english', %(and)s) q_and "
        "WHERE tsv @@ q_or ORDER BY all_terms DESC, rank DESC LIMIT %(k)s",
        {"or": " | ".join(words), "and": " ".join(words), "k": n}).fetchall()
    if not rows:   # misspelt or unusual words: fall back to trigram similarity
        rows = conn.execute(
            "SELECT chunk_id, similarity(body, %(q)s) AS rank, false FROM doc_chunk "
            "WHERE similarity(body, %(q)s) > 0.04 ORDER BY rank DESC LIMIT %(k)s", {"q": query, "k": n}).fetchall()
    return [(cid, float(r)) for cid, r, _ in rows]


def select(conn: psycopg.Connection, ranked: list[tuple[int, float]], limit: int) -> list[dict]:
    """The top `limit` ranked sections as {path, heading, text, score}, at most PER_FILE from one file."""
    if not ranked:
        return []
    rows = {r[0]: r for r in conn.execute("SELECT chunk_id, path, heading, body FROM doc_chunk WHERE chunk_id = ANY(%s)",
                                          ([c for c, _ in ranked],)).fetchall()}
    out, per_file = [], {}
    for cid, score in ranked:
        _, path, heading, body = rows[cid]
        if per_file.get(path, 0) >= PER_FILE:
            continue
        per_file[path] = per_file.get(path, 0) + 1
        out.append({"path": path, "heading": heading, "text": body[:MAX_CHUNK], "score": round(score, 4)})
        if len(out) >= limit:
            break
    return out


def search(conn: psycopg.Connection, query: str, limit: int = 4) -> list[dict]:
    """Best matching sections for a question, as {path, heading, text, score}."""
    return select(conn, lexical_ranking(conn, query), limit)
