# Security

What the prototype protects, how, and what it does not. It handles synthetic data only; a deployment with real patient records
needs a review of its own (see "Not covered" at the end).

## Sign-in and roles

Sign-in is **off by default**, which is right on a laptop and wrong on any network. It turns on with `AUTH_REQUIRED=true` (or by
setting `API_TOKEN`); the server refuses to start with sign-in required and neither a `JWT_SECRET` nor an `API_TOKEN`.

| Piece | Choice |
|---|---|
| Accounts | table `app_user` (migration `0008`): username (unique, case-insensitive), role, display name, active flag, failed-attempt counter, lock time |
| Passwords | at least 10 characters, hashed with scrypt from the standard library (N=2^14, r=8, p=1, 16-byte random salt per user), compared in constant time. Plain passwords are never stored or logged |
| Tokens | HS256 JWT (PyJWT) signed with `JWT_SECRET` (32+ characters), default lifetime 480 minutes (`JWT_TTL_MINUTES`), no refresh token: when it expires the person signs in again. The UI signs out by itself at that moment |
| Each request | the token is verified and the account is read from the database, so a deactivated account or a changed role takes effect on the next call, not at token expiry |
| Wrong passwords | five in a row lock the account for fifteen minutes, and one address may make 20 sign-in attempts in five minutes (then 429). A request for an unknown username does the same amount of hashing work as a real one, so response time does not reveal which usernames exist. The per-address limit reads the first `X-Forwarded-For` value, so behind no proxy a client can spoof it: the per-account lockout is the one that always holds |
| Roles | `viewer` reads everything; `reviewer` can also add records (`POST /v1/records`) and record decisions (`POST /v1/review/decisions`); `admin` can do the same today and is reserved for account management, which is a command-line step (`python -m linkage create-user`) |
| Reviewer of record | a signed-in user is the reviewer in the decision history. The name in the request body is used only when the server is open |
| Shared token | `API_TOKEN` is a single secret for `/v1`, sent as `Authorization: Bearer` or `X-API-Key`. It is a simpler alternative with no roles and no individual attribution |

The UI keeps the token in `sessionStorage`: it lives for one browser tab, is not written to disk by the app and is never part of the
built files. A 401 anywhere clears it and returns to the sign-in page. The sign-in page only follows a return address inside the
app (`/app...`), so a crafted link cannot send someone elsewhere after signing in.

## What the server adds to every response

* `X-Request-ID` (accepted from the caller if it looks safe, otherwise generated) and one JSON access-log line with the method,
  path, status, user name and duration. Bodies, query strings and record contents are never logged. A failure returns
  `{"detail": "internal error", "request_id": ...}` so a person can quote the id and the cause stays in the log.
* `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, a restrictive `Permissions-Policy`,
  and `Strict-Transport-Security` when the request came over HTTPS (directly or through a proxy that sets `X-Forwarded-Proto`).
* A content-security-policy on the UI pages: scripts, styles (inline styles allowed for the component library), fonts and images from
  the same origin only, connections to the same origin or HTTPS, no framing. The interactive API docs load Swagger UI from a CDN and
  are exempt.
* CORS only for the origins in `CORS_ORIGINS` (default: the Vite dev server).

## Input and database

* Every request body is validated by Pydantic before it reaches SQL: dates between 1900-01-01 and today, enumerations for `sex` and
  `source_system`, length limits, unknown fields rejected, a record needs a name, phone or date of birth.
* Every SQL statement in the package is parameterised. `source_record` is insert-only (a trigger rejects UPDATE and DELETE), so the
  raw evidence cannot be altered through the API.
* The assistant's SQL tool accepts one `SELECT`, in a read-only transaction, with a 4-second timeout and a 50-row cap, after a
  keyword check. Set `READONLY_DATABASE_URL` (a role created by `backend/db/readonly_role.sql`) to make the database itself refuse
  writes; it is the real boundary and is off by default.
* The language model never changes data. The only write it can cause is a stored *suggestion* row; entities change only through
  `POST /v1/review/decisions`, which needs a reviewer. Text inside records is passed as data and the system prompt says it is never
  an instruction. The assistant's calls are rate limited (`ASSISTANT_RATE_PER_MIN`, all clients together).

## Secrets

Keys live in the environment or a git-ignored `.env`, are read once, are never returned by an endpoint and are never written to a
log or an error message (the provider adapters scrub them). `.env` is also in `.dockerignore`. `.env.example` contains no values. CI
generates a throwaway JWT secret and administrator password for each run. If a key was ever pasted somewhere shared, rotate it.

## Not covered

* Real patient data: there is no encryption at rest, no audit of reads (only of decisions), no data-retention policy, and nothing here is
  a compliance claim of any kind. Records reach a language-model provider only as synthetic data; with real data that traffic needs a
  de-identification step or an agreement that allows it.
* Account management beyond the command line (no password-reset flow, no multi-factor authentication, no single sign-on).
* Rate limiting of the match and review endpoints (only sign-in and the assistant are limited).
* Token revocation before expiry other than deactivating the account.
