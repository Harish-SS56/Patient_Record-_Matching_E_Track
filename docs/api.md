# API

The OpenAPI document is served at `/openapi.json` (interactive docs at `/docs`) and a copy is committed as
`docs/api/openapi.json` (`python -m linkage openapi`). The UI client types are generated from it.

| Method and path | What it does |
|---|---|
| `GET /health` | database reachable, schema up to date, model loaded. 503 with the reason otherwise (including `run python -m linkage migrate` when migrations are pending). Always open |
| `GET /version` | API version, **git SHA**, active **model version**, thresholds |
| `GET /v1/auth/config` | does this server require sign-in (`login_required`), are accounts available (`login_enabled`), is a shared token accepted (`api_key_accepted`). Open, so the UI can decide what to show |
| `POST /v1/auth/login` | `{username, password}` returns `{access_token, token_type, expires_in, user}`. 401 for a wrong password or a locked account (the message does not say which), 429 after 20 attempts from one address in five minutes |
| `GET /v1/auth/me` | the signed-in user (`username`, `role`, `display_name`) |
| `POST /v1/match` | rank the stored entities a record probably belongs to; each match has a score, a decision (`match`, `review`, `no_match`), the blocking passes that found it and the reasons behind the score. A probe with no date of birth, phone, member number, health id or street address is never `match`: the response has `limited_evidence: true` and a `note` |
| `POST /v1/records` | store a record and link it to an entity (incremental linking; no full re-run). 201 on success, 409 if `(source_system, source_record_key)` exists, 422 on invalid values |
| `GET /v1/records/{id}` | one stored record and its current entity |
| `GET /v1/entities/{id}` | all records of an entity with the link history; a merged-away entity resolves to its survivor |
| `GET /v1/review/queue` | undecided pairs: first those the incremental linker flagged (`review_reason`: `ambiguous_bridge`, `entity_bridge`, `sparse_record` or `score_in_review_band`, even when the score is above the band), then the pairs inside the review band, most uncertain first, each with the model's reasons |
| `POST /v1/review/decisions` | store a verdict; entities are merged or split in the same transaction |
| `GET /v1/metrics` | model metrics, the dev evaluation report (error analysis without the example lists), the robustness study and the AI copilot experiment |
| `GET /v1/stats` | counts per source, completeness, entities, review progress |
| `GET /v1/pairs/{a}/{b}` | why two records do or do not match: field comparison, score, band, reasons |
| `GET /v1/entities/{id}/graph` | records of an entity as nodes and pairwise scores as edges (at most 24 nodes), with the latest human decision per edge |
| `GET /v1/assistant/status` | whether the AI layer is on, models, rate limit, the tools and the number of indexed documentation chunks |
| `POST /v1/assistant/suggest` | second opinion on a pair (`same`, `different`, `unsure`, confidence, evidence); cached; advisory |
| `POST /v1/assistant/chat` | chat with the records assistant; the answer streams as server-sent events |

## Access, errors and tracing

With `AUTH_REQUIRED=true` or `API_TOKEN` set, every `/v1` call needs `Authorization: Bearer <token>` (a token from `/v1/auth/login`, or
the shared token; the shared token is also accepted as `X-API-Key`). `/health`, `/version`, `/v1/auth/config`, `/v1/auth/login`, the
interactive docs and the UI files stay open. Without either setting the API is open. Answers: 401 no or invalid credential, 403 the
role is too low (`POST /v1/records` and `POST /v1/review/decisions` need `reviewer`; everything else needs only a signed-in user),
422 invalid input, 429 a rate limit, 503 a dependency is unavailable. Every response carries `X-Request-ID`; a server error is
`{"detail": "internal error", "request_id": "..."}` and the same id is on the log line (`security.md`).

Any path that is not an API path and not a file is answered with the web app (`index.html`), so `/app/review` works after a reload.
A mistyped `/v1/...` path is a JSON 404.

## Example

```
curl -s localhost:8000/v1/match -H 'content-type: application/json' -d '{
  "record": {"given_name": "Mike", "family_name": "Walker", "dob": "1981-01-28"}, "limit": 3}'
```

Decision rule: `match` when the score is at least `t_review_high`, `review` when at least `t_review_low`, otherwise
`no_match`. The thresholds are chosen on the dev partition, never on test, and are returned by `/version`.

Review queue items carry the cached AI suggestion for their pair when one exists (`suggestion`), so the page does not call the
language model just to render.

## Assistant endpoints

* `POST /v1/assistant/suggest` takes `{record_a, record_b, with_model_score?, refresh?}`. It answers 503 when no API key is
  set or the service is unavailable (the message says why, for example that the key has no credit left), 404 for an unknown
  record, 422 for the same record twice, and 429 when the shared rate limit (`ASSISTANT_RATE_PER_MIN`, default 30) is
  exhausted. A cached suggestion is returned without counting against the limit. The matching model's score is hidden from the
  language model unless `with_model_score` is true.
* `POST /v1/assistant/chat` takes `{messages: [{role: "user"|"assistant", content}]}` (at most 20 messages, the last from the
  user) and answers `text/event-stream`. Each event is one line `data: {json}`:

| `type` | fields | meaning |
|---|---|---|
| `text` | `delta` | a piece of the answer, to be appended |
| `tool_use` | `id`, `name`, `input` | the assistant is calling a tool |
| `tool_result` | `id`, `name`, `ok`, `summary`, `output` | what the tool returned: a one-line summary for the UI chip and the output (replaced by `{"truncated": true}` when large); a failing tool returns `ok: false` and the model sees the error as data |
| `done` | `usage`, `model` | finished, with token counts |
| `error` | `message` | stopped; the message is written for a person (no credit, key rejected, rate limit, refusal, too many tool calls) |

Input is validated before it reaches SQL: dates must be between 1900-01-01 and today, `sex` is an enumeration, lengths are
capped, unknown fields are rejected, and a record needs at least one of name, phone or date of birth.
