# The AI layer: copilot, chat assistant, MCP server

The matching itself (blocking, features, LightGBM, clustering) never calls a language model, so scores are reproducible and
the system works offline. The language model sits next to it and **only advises**. Nothing in this layer can change an
entity: a person decides.

```
 reviewer ──► Review page ──► POST /v1/assistant/suggest ──► copilot (one structured call) ──► assistant_suggestion (cached)
 analyst  ──► Assistant page ► POST /v1/assistant/chat    ──► agent loop ──► 9 read-only tools ──► Postgres
 any MCP client (Claude Desktop, Claude Code, ...) ─────────► python -m linkage mcp ──► the same 9 tools
```

It needs at least one provider key in the environment (a git-ignored `.env` works). Without one the UI shows "AI off" and
everything else keeps working. With several, they form a **failover chain**: when one fails, the next answers.

### Providers and failover

| Provider | Key | Default model | Notes |
|---|---|---|---|
| Anthropic | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | the copilot's accuracy numbers below were measured with it |
| Google Gemini | `GEMINI_API_KEY_1` to `GEMINI_API_KEY_5` | `gemini-3.5-flash-lite` | free tier, OpenAI-compatible endpoint; each key is its own provider in the chain, so a key that runs out hands over to the next key. `GEMINI_MODEL` sets the model for all of them. Keys made in one Google project may share one quota |
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | free tier, OpenAI-compatible endpoint |
| NVIDIA NIM | `NVIDIA_API_KEY` | `meta/llama-3.3-70b-instruct` | free credits, OpenAI-compatible endpoint |
| Hugging Face | `HF_TOKEN` | `openai/gpt-oss-120b` | Inference Providers router, free monthly credits |
| Any other | `LLM_BASE_URL`, `LLM_MODEL`, optional `LLM_API_KEY` | none | OpenRouter, Ollama (`http://localhost:11434/v1`, no key), vLLM, LM Studio |

Override a model with `<NAME>_MODEL` (`GROQ_MODEL`, `NVIDIA_MODEL`, `HF_MODEL`, `ANTHROPIC_MODEL`). The order is Anthropic, Gemini (keys 1 to 5),
Groq, NVIDIA, Hugging Face, custom, skipping any without a key; `LLM_PROVIDER=groq` moves one to the front (`gemini` means every Gemini key) and
`LLM_PROVIDERS=gemini,groq` fixes the list. `COPILOT_MODEL` and `AGENT_MODEL` apply to the first provider only; every other
provider answers with its own model.

`assistant/failover.py` classifies each failure and remembers it: a spent daily quota or an exhausted credit balance is skipped
for 30 minutes, a rejected key for an hour, a rate limit or an outage for a minute, and an answer that was malformed is simply
retried on the next provider. `GET /v1/assistant/status` lists the chain with each provider's model and any cooldown, and the
header pill in the UI names the one that answers first. If every provider fails the call returns 503 with a message a person can
act on, and nothing else in the product is affected.

**Check it:** `python -m linkage llm-check` sends one structured request and one tool-calling request to each configured
provider with synthetic data and prints which capabilities work. The Hugging Face and NVIDIA defaults are starting points that
have not been run, because no key for either was available while this was written: run the check after adding a key, and
change `NVIDIA_MODEL` or `HF_MODEL` if it reports a capability missing. On the day this document was last updated, the check
reported the Groq key's daily limit used up and the Anthropic account without credit, so the assistant was off until a key with
quota was added.

Only the transport changes. `assistant/openai_compat.py` implements the two calls the code uses (`messages.parse` for one
structured verdict, `messages.stream` for the tool-using chat agent) on an OpenAI-compatible chat-completions endpoint, so the
copilot, the agent loop, onboarding and the tools are the same code for every provider. The adapter turns the Anthropic-style
history (assistant `tool_use` blocks, user `tool_result` blocks) into OpenAI messages and back, asks for a JSON-schema response
for the structured calls (and repairs one invalid answer before giving up), retries rate-limit and 5xx answers, and never writes
a key into an error message. `tests/test_groq.py` and `tests/test_failover.py` cover it offline with scripted transports.

Things to know before relying on a free tier:

* **The accuracy numbers below were measured with Claude** (87% of the model's uncertain pairs right against 64% for the model
  itself). They say nothing about any other model. `python -m linkage assistant-eval` with another provider's key measures
  that provider's model and writes a separate report (`docs/evaluation/llm_adjudication_<provider>.{json,md}`), leaving the
  Claude report untouched. That experiment has not been run for Groq, NVIDIA or Hugging Face: it needs 163 calls per variant.
* **Free tiers are small.** The Groq key used during development reported 100 requests a day and 8,000 tokens a minute. The
  copilot (one call, about 1 to 3 s) fits. A chat question with several tool rounds sends the growing history each round, so it
  can hit a per-minute token limit; the adapter waits out short limits and says plainly when a daily limit is used up, and
  `assistant-eval` is resumable from its cache across days.
* **Data leaving the machine.** Records sent to any provider are the synthetic ones; see `limitations.md` before using real data.

## 1. Reviewer copilot

For a pair of records in the review queue the copilot returns a structured verdict: `same`, `different` or `unsure`, a
confidence, the evidence for and against, and a one-line summary. The reviewer sees it next to the model's own reasons and
decides.

* **One call per pair, cached.** The verdict is stored in `assistant_suggestion` keyed by pair, language model, whether the
  matching score was shown and the active model version. Asking again is free; `refresh` forces a new call. *Pre-screen
  page* in the UI asks for a whole page of pairs with three parallel workers.
* **Blind by default.** The copilot sees the two records, not the matching model's score (see the experiment below).
* **Defaults:** the first provider's default model (`claude-opus-5-5` for Anthropic), `COPILOT_EFFORT=medium`. The Claude
  defaults were chosen from the measurement, not assumed.
* **Records are untrusted.** Field values are passed as data and the system prompt says text inside records is never an
  instruction.

### Does it help? (dev partition, 163 pairs the model is unsure about)

| who decides | answered | accuracy when answered |
|---|---|---|
| matching model alone (threshold at `t_link`) | 163 | 63.8% [56.2, 70.8] |
| Haiku 5.5, blind | 111 | 66.7% [57.5, 74.8] |
| Haiku 5.5, informed (sees the model score) | 89 | 74.2% [64.2, 82.1] |
| **Opus 5.5, blind** | 127 | **87.4% [80.5, 92.1]** |
| Opus 5.5, informed | 94 of 124 completed | 85.1% [76.5, 90.9] |

Findings, all in `docs/evaluation/llm_adjudication.md`:

1. On the pairs that are hard for the model, a strong language model reading the records is much better than the model's own
   score (87% against 64%), but it abstains on about a quarter of them.
2. **Showing the matching score did not help**: it increased abstention without raising accuracy, so the default is blind.
3. **Applying the verdicts automatically does not beat doing nothing** (F1 0.9981 against 0.9982 without review; a perfect human
   reviewer reaches 0.9989). Clustering already resolves many of these pairs through their neighbours. That is why the copilot
   is advisory only.
4. The Opus *informed* row is incomplete: 39 requests failed when the API credit ran out. Completed requests are cached;
   `python -m linkage assistant-eval` retries only the failed ones.

**Before a demo.** `python -m linkage warm-suggestions [--limit 40]` stores an opinion for each of the most uncertain pairs in the
review queue that has none (pairs that have one cost nothing; it stops at the first no-key or no-credit error and says so), so the
queue shows them without a live call. Only pairs asked about while the model was reachable have an opinion.

Cost: about 1.6k input and 0.5k output tokens per Opus call (roughly 1.7 US cents). The whole 163-pair experiment per variant is
a few dollars.

## 2. Chat assistant ("Assistant" tab)

An agentic loop (`assistant/agent.py`) over nine tools, streamed to the browser as server-sent events. The model decides
which tools to call and in what order; the UI shows each call as an expandable chip with its input and result.

| Tool | Reads |
|---|---|
| `search_patients` | stored records and entities by name, date of birth, phone (the same candidate search as `/v1/match`) |
| `get_entity`, `get_record` | an entity with its records and link history; one record |
| `compare_records` | field-by-field comparison, score, decision band, reasons for two records |
| `review_queue` | undecided pairs in the review band |
| `system_overview` | counts, thresholds, active model, review progress |
| `search_docs` | **agentic RAG over this repository's documentation** (below) |
| `sql_query` | read-only SQL for analytics questions (guarded, below) |
| `propose_decision` | stores a suggestion for a reviewer (the only write; it is a suggestion row, not a decision) |

**Retrieval for the documentation question.** `README.md`, `DATA.md`, `AI_USAGE.md` and everything under `docs/` are split by
heading into about 200 chunks and stored in `doc_chunk` (re-synced at start-up when a file changes). `search_docs` ranks chunks with
PostgreSQL full-text search (weighted `tsvector`: headings above body, AND query first, OR as fallback, trigram similarity for
typos). There are no embeddings: for a corpus this small and this technical, exact terms work better than vectors, need no
second service and are inspectable. The agent decides when to search, can search again with different words, and is told to
say so when the documentation does not answer.

**`sql_query` guard** (`tools.check_readonly_sql`): one `SELECT` or `WITH` statement, no comments or semicolons, a forbidden
keyword list, wrapped in `SELECT * FROM (...) LIMIT 51`, executed in `SET TRANSACTION READ ONLY` with
`statement_timeout = 4s`, at most 50 rows and 200 characters per cell. Refusals come back to the model as tool errors so it
can fix its query. This is defence in depth. Set `READONLY_DATABASE_URL` to the connection string of the read-only role created by
`backend/db/readonly_role.sql` and the tool runs on its own connection as that role, so PostgreSQL itself refuses a write
(`tests/test_assistant.py` creates the role and checks it). Unset, the tool uses the application's connection and only the guard
above and the read-only transaction protect it.

**Loop limits.** 8 tool rounds (`AGENT_MAX_ROUNDS`), 8,000 output tokens, tool results clipped at 12,000 characters,
30 language-model calls per minute for all clients together (`ASSISTANT_RATE_PER_MIN`, answered with HTTP 429), refusals and
API errors turned into plain-language messages (for example "the AI service has no credit left on this API key").

## 3. MCP server

`python -m linkage mcp` serves the same nine tools over the Model Context Protocol (stdio), with read-only annotations on all
but `propose_decision`. Any MCP client can then query the matching system: *"who is the Mike Walker born 1981-01-28? why are
records 5253 and 61007 not linked?"*

The repository root contains `.mcp.json` (checked: a stdio client started from the repository root lists all nine tools and
answers `system_overview`). Claude Code picks it up in this folder. Two things to set up first: `python` must be the
interpreter of the environment where `pip install -r backend/requirements-dev.txt` was run, and `DATABASE_URL` comes from the
environment or from `.env` at the repository root, like every other command. For Claude Desktop add the same entry to its
configuration, with absolute paths:

```json
{
  "mcpServers": {
    "patient-linkage": {
      "command": "C:/path/to/repo/backend/.venv/Scripts/python.exe",
      "args": ["-m", "linkage", "mcp"],
      "env": {
        "PYTHONPATH": "C:/path/to/repo/backend/src",
        "DATABASE_URL": "postgresql://linkage:linkage@localhost:5432/linkage"
      }
    }
  }
}
```

The server does not need an API key: it is the client's model that reasons, the server only runs queries. Because the tool
code is shared with the chat assistant (`assistant/tools.py`), the two cannot drift apart; `tests/test_assistant.py` covers
the guard, each tool and the agent loop with a scripted fake model, so the tests need no key and cost nothing.

## 4. Safety summary

| Risk | Mitigation |
|---|---|
| The model changes data | No tool writes entities. `propose_decision` writes a suggestion row. Verdicts that change entities go through `/v1/review/decisions`, which only the UI's human actions call. |
| Prompt injection through record text | Record contents are quoted as data; the system prompt says to ignore instructions inside them; tools are read-only, so the worst case is a misleading answer, not an action. |
| Runaway SQL | See the guard above. |
| Leaking ground truth into the assistant | `tests/test_truth_isolation.py` fails if `assistant/` reads `data/truth`. |
| Cost and abuse | Rate limit, round limit, token limit, cached suggestions. |
| Real patient data | The data is synthetic. A real deployment must de-identify what is sent to an external API or run under an agreement that allows it (for example a BAA), and should use a read-only database role. See `limitations.md`. |
