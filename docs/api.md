# API

The OpenAPI document is served at `/openapi.json` (interactive docs at `/docs`) and a copy is committed as
`docs/api/openapi.json` (`python -m linkage openapi`). The UI client types are generated from it.

| Method and path | What it does |
|---|---|
| `GET /health` | database reachable, model loaded |
| `GET /version` | API version, **git SHA**, active **model version**, thresholds |
| `POST /v1/match` | rank the stored entities a record probably belongs to; each match has a score, a decision (`match`, `review`, `no_match`), the blocking passes that found it and the reasons behind the score |
| `POST /v1/records` | store a record and link it to an entity (incremental linking; no full re-run). 201 on success, 409 if `(source_system, source_record_key)` exists, 422 on invalid values |
| `GET /v1/records/{id}` | one stored record and its current entity |
| `GET /v1/entities/{id}` | all records of an entity with the link history; a merged-away entity resolves to its survivor |
| `GET /v1/review/queue` | undecided pairs inside the review band, most uncertain first, with reasons |
| `POST /v1/review/decisions` | store a verdict; entities are merged or split in the same transaction |
| `GET /v1/metrics` | model metrics and the dev evaluation report |

## Example

```
curl -s localhost:8000/v1/match -H 'content-type: application/json' -d '{
  "record": {"given_name": "Mike", "family_name": "Walker", "dob": "1981-01-28"}, "limit": 3}'
```

Decision rule: `match` when the score is at least `t_review_high`, `review` when at least `t_review_low`, otherwise
`no_match`. The thresholds are chosen on the dev partition, never on test, and are returned by `/version`.

Input is validated before it reaches SQL: dates must be between 1900-01-01 and today, `sex` is an enumeration, lengths are
capped, unknown fields are rejected, and a record needs at least one of name, phone or date of birth.
