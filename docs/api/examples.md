# API Match Examples (`POST /v1/match`)

Measured against the running FastAPI service (`http://localhost:8000/v1/match`, Swagger UI at `http://localhost:8000/docs`) with model `lgbm-1178755e` (`t_review_low = 0.306`, `t_link = 0.56`, `t_review_high = 0.90`) and `dev` records clustered in PostgreSQL (`200,000` records stored, `7,774` `dev` entities).

Entity and record ids in these examples come from one particular database load and will differ in yours; the scores, decisions
and reasons are what to compare. Written by Ankith; the swapped day and month, twins and sparse-probe cases are the instructive ones.

| # | Scenario | Top Score | Decision | Looks Right? |
|---|---|---|---|---|
| 1 | Nickname (`Jen` → `Jennifer`) | `1.0000` | `match` | Yes |
| 2 | Double typo + street abbreviation (`Wahaab Contractr`, `Path` → `pth`) | `0.9982` | `match` | Yes |
| 3 | Swapped given and family names (`Lynch Jennifer`) | `1.0000` | `match` | Yes |
| 4 | Missing date of birth (`dob: null`) | `1.0000` | `match` | Yes |
| 5 | Swapped day and month in DOB (`2000-01-03` vs `2000-03-01`) | `1.0000` | `match` | Yes |
| 6 | Initial-only given name on twins (`G Murray`) | `0.9982` (tie ×2) | `match` (ambiguous) | Borderline / tied twins |
| 7 | Stranger (`Zubin Mehta`) | `0.0000` | `no_match` | Yes |
| 8 | Common name only (`John Smith`, no DOB/phone/address) | `0.9167` | `match` | **Wrong / Surprising** |

---

## 1. Nickname (`Jen` → `Jennifer`)

**Request**
```json
{
  "record": {
    "given_name": "Jen",
    "family_name": "Lynch",
    "dob": "1996-10-08",
    "sex": "F",
    "phone": "(979) 566-4614"
  },
  "limit": 3
}
```

**Top Result** (`11` candidates scored in `39.0 ms`)
```json
{
  "entity_id": 14,
  "score": 1.0,
  "decision": "match",
  "record": {
    "record_id": 178,
    "source_system": "HOSP",
    "given_name": "jennifer",
    "family_name": "lynch",
    "dob": "1996-10-08"
  },
  "blocking_passes": ["B1", "B2", "B3", "B5", "B6", "B7"],
  "reasons": [
    {"feature": "given name", "effect": 3.935, "direction": "match", "text": "given names are nickname or spelling variants"},
    {"feature": "date of birth", "effect": 3.513, "direction": "match", "text": "same date of birth"},
    {"feature": "sex", "effect": 1.745, "direction": "match", "text": "same sex"}
  ]
}
```
**Assessment:** Right decision. Canonical nickname folding (`jen` → `jennifer`) plus exact DOB, sex, and phone put entity `14` at `1.0000`.

---

## 2. Name Typos + Street Abbreviation (`Wahaab Contractr`)

**Request**
```json
{
  "record": {
    "given_name": "Wahaab",
    "family_name": "Contractr",
    "dob": "1958-05-05",
    "sex": "M",
    "address_line1": "H No 234 68 Bhasin Path",
    "city": "Morena",
    "postal_code": "702126"
  },
  "limit": 3
}
```

**Top Result** (`4` candidates scored in `21.0 ms`)
```json
{
  "entity_id": 49,
  "score": 0.9982,
  "decision": "match",
  "record": {
    "record_id": 515,
    "source_system": "HOSP",
    "given_name": "wahab",
    "family_name": "contractor",
    "dob": "1958-05-05"
  },
  "blocking_passes": ["B1", "B2", "B5", "B6", "B7"],
  "reasons": [
    {"feature": "given name", "effect": 3.659, "direction": "match", "text": "given names sound alike"},
    {"feature": "date of birth", "effect": 3.079, "direction": "match", "text": "same date of birth"},
    {"feature": "sex", "effect": 1.786, "direction": "match", "text": "same sex"}
  ]
}
```
**Assessment:** Right decision. Double Metaphone + `Path` → `pth` street normalization + postal code match recover entity `49` despite typos in both given and family names.

---

## 3. Swapped Given and Family Names (`Lynch Jennifer`)

**Request**
```json
{
  "record": {
    "given_name": "Lynch",
    "family_name": "Jennifer",
    "dob": "1996-10-08",
    "sex": "F",
    "phone": "9795664614"
  },
  "limit": 3
}
```

**Top Result** (`12` candidates scored in `39.6 ms`)
```json
{
  "entity_id": 14,
  "score": 1.0,
  "decision": "match",
  "record": {
    "record_id": 178,
    "source_system": "HOSP",
    "given_name": "jennifer",
    "family_name": "lynch",
    "dob": "1996-10-08"
  },
  "blocking_passes": ["B3", "B5", "B8"],
  "reasons": [
    {"feature": "name order / middle initial", "effect": 7.191, "direction": "match", "text": "given and family names look swapped"},
    {"feature": "date of birth", "effect": 5.271, "direction": "match", "text": "same date of birth"},
    {"feature": "phone", "effect": 2.365, "direction": "match", "text": "same phone number"}
  ]
}
```
**Assessment:** Right decision. Blocking pass `B8` (reversed phonetic names) and `B3` (phone) surfaced the candidate, and `names_swap_sim` explained the match clearly.

---

## 4. Missing Date of Birth (`dob: null`)

**Request**
```json
{
  "record": {
    "given_name": "George",
    "family_name": "Hardy",
    "dob": null,
    "sex": "M",
    "phone": "5646496947",
    "address_line1": "1386 Bailey Crest",
    "postal_code": "59666"
  },
  "limit": 3
}
```

**Top Result** (`23` candidates scored in `25.3 ms`)
```json
{
  "entity_id": 17,
  "score": 1.0,
  "decision": "match",
  "record": {
    "record_id": 249,
    "source_system": "HOSP",
    "given_name": "george",
    "family_name": "hardy",
    "dob": "2000-03-01"
  },
  "blocking_passes": ["B3", "B5", "B6"],
  "reasons": [
    {"feature": "given name", "effect": 6.35, "direction": "match", "text": "same given name"},
    {"feature": "address", "effect": 2.682, "direction": "match", "text": "same house number and postal code"},
    {"feature": "phone", "effect": 2.365, "direction": "match", "text": "same phone number"}
  ]
}
```
**Assessment:** Right decision. Passes `B3` and `B6` do not require `dob`, and LightGBM handles `NaN` DOB features while matching on name, address, and phone.

---

## 5. Swapped Day and Month in Date of Birth (`2000-01-03` vs `2000-03-01`)

**Request**
```json
{
  "record": {
    "given_name": "George",
    "family_name": "Hardy",
    "dob": "2000-01-03",
    "sex": "M",
    "address_line1": "1386 Bailey Crest",
    "city": "New Dianefort",
    "postal_code": "59666"
  },
  "limit": 3
}
```

**Top Result** (`15` candidates scored in `25.9 ms`)
```json
{
  "entity_id": 17,
  "score": 1.0,
  "decision": "match",
  "record": {
    "record_id": 249,
    "source_system": "HOSP",
    "given_name": "george",
    "family_name": "hardy",
    "dob": "2000-03-01"
  },
  "blocking_passes": ["B1", "B5", "B6"],
  "reasons": [
    {"feature": "given name", "effect": 6.249, "direction": "match", "text": "same given name"},
    {"feature": "date of birth", "effect": 5.01, "direction": "match", "text": "day and month look swapped"},
    {"feature": "address", "effect": 2.629, "direction": "match", "text": "same house number and postal code"}
  ]
}
```
**Assessment:** Right decision. `B1` (`family_dm + birth_year`) catches the record despite the `01-03` / `03-01` swap, and `dob_swapped` fires cleanly.

---

## 6. Initial-Only Given Name on Twins (`G Murray`)

**Request**
```json
{
  "record": {
    "given_name": "G",
    "family_name": "Murray",
    "dob": "2011-01-12",
    "sex": "M",
    "address_line1": "7222 Scott Court",
    "city": "Lake Travis",
    "postal_code": "68753"
  },
  "limit": 3
}
```

**Top Two Results** (`39` candidates scored in `23.8 ms`)
```json
[
  {
    "entity_id": 2533,
    "score": 0.9982,
    "decision": "match",
    "record": {"record_id": 38165, "source_system": "HOSP", "given_name": "george", "family_name": "murray", "dob": "2011-01-12"},
    "blocking_passes": ["B1", "B5", "B7"],
    "reasons": [
      {"feature": "date of birth", "effect": 5.596, "direction": "match", "text": "same date of birth"},
      {"feature": "given name", "effect": 2.862, "direction": "match", "text": "one given name is only an initial"},
      {"feature": "address", "effect": 2.503, "direction": "match", "text": "same house number and postal code"}
    ]
  },
  {
    "entity_id": 71,
    "score": 0.9982,
    "decision": "match",
    "record": {"record_id": 689, "source_system": "HOSP", "given_name": "gerald", "family_name": "murray", "dob": "2011-01-12"}
  }
]
```
**Assessment:** Informative edge case. Both `George Murray` (entity `2533`) and twin `Gerald Murray` (entity `71`) start with `G`, share DOB `2011-01-12`, and live at `7222 Scott Ct`, so both score `0.9982`. `/v1/match` scores pairs independently; when ingested via `POST /v1/records`, the incremental linker sees `best - runner < 0.15` (`MARGIN`) and flags the pair for human review instead of auto-attaching.

---

## 7. Stranger (`Zubin Mehta`)

**Request**
```json
{
  "record": {
    "given_name": "Zubin",
    "family_name": "Mehta",
    "dob": "1948-11-11",
    "sex": "M",
    "phone": "9123450000",
    "address_line1": "10 Marine Drive",
    "city": "Mumbai",
    "postal_code": "400001"
  },
  "limit": 3
}
```

**Top Result** (`4` candidates scored in `25.4 ms`)
```json
{
  "entity_id": 213,
  "score": 0.0,
  "decision": "no_match",
  "record": {
    "record_id": 2281,
    "source_system": "HOSP",
    "given_name": "turvi",
    "family_name": "mody",
    "dob": "1948-10-03"
  },
  "blocking_passes": ["B1"],
  "reasons": [
    {"feature": "sex", "effect": -2.51, "direction": "no_match", "text": "different sex"},
    {"feature": "date of birth", "effect": -1.025, "direction": "no_match", "text": "same birth year, different day or month"},
    {"feature": "phone", "effect": -0.782, "direction": "no_match", "text": "different phone numbers"}
  ]
}
```
**Assessment:** Right decision. `B1` (`family_dm = MT` + `birth_year = 1948`) proposed a few phonetic neighbors, and the classifier rejected all of them with `score = 0.0`.

---

## 8. Sparse Common-Name Probe (`John Smith`, No DOB/Phone/Address) — Wrong / Surprising Result

> **Fixed after this example was written.** A probe with no date of birth, phone, member number, health id or street address is now capped at `review` and the response carries `limited_evidence: true` with a note. The result below is what the service returned before the fix.

**Request**
```json
{
  "record": {
    "given_name": "John",
    "family_name": "Smith",
    "dob": null,
    "sex": "M"
  },
  "limit": 3
}
```

**Top Result** (`140` candidates scored in `56.4 ms`)
```json
{
  "entity_id": null,
  "score": 0.9167,
  "decision": "match",
  "record": {
    "record_id": 78919,
    "source_system": "CLINIC",
    "given_name": "smith",
    "family_name": "johnny",
    "dob": "1995-01-20"
  },
  "blocking_passes": ["B5", "B8"],
  "reasons": [
    {"feature": "name order / middle initial", "effect": 6.49, "direction": "match", "text": "given and family names look swapped"},
    {"feature": "sex", "effect": 1.814, "direction": "match", "text": "same sex"},
    {"feature": "given name", "effect": -1.73, "direction": "no_match", "text": "given names are 0% similar"}
  ]
}
```
**Assessment (Clearly Wrong / Surprising):** With only a very common name (`John Smith`) and sex (`M`), the model returns `0.9167` (`match`) against a `CLINIC` record (`smith johnny`) because `names_swap_sim` adds `+6.49` log-odds while `dob`, `phone`, `address`, and `member` are all `NaN` (so nothing contradicts the swap). In practice, a bare name-only probe without DOB, phone, address, or member ID does not have enough identifying information to clear `t_review_high` (`0.90`) and should be capped in `review` rather than `match`.
