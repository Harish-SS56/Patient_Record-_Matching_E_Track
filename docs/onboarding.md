# Onboarding a new source without writing code

The brief says a fifth source with a different format and an extra field may arrive on the day. The classic answer is a new
adapter module (`runbook.md` still describes it). This page covers the faster path: a **declarative source spec**, a reviewed
JSON file that maps a file's columns to the staged fields, with a proposal step that reads the file for you.

```
 lab.csv ──► profile (headers, samples, date formats) ──► proposal (heuristics, or heuristics + Claude) ──► spec JSON
                                                                                                             │
        link-source LAB  ◄── register (source_system row, backend/sources.d/LAB.json) ◄── check on the file ◄──┘
        (each row through the incremental linker; nothing is merged automatically)
```

## Steps

```
cd backend
python -m linkage onboard-source ../data/demo/lab.csv --code LAB --no-llm      # dry run: prints the proposed mapping and checks
python -m linkage onboard-source ../data/demo/lab.csv --code LAB --write       # saves backend/sources.d/LAB.json, registers the source
python -m linkage link-source LAB --dir ../data/demo --expect ../data/demo/lab_expected.csv
```

* **Dry run by default.** Nothing is saved or registered without `--write`.
* **`--no-llm`** keeps everything on the machine: the heuristics read column names and sample values. Without it, the
  proposal step sends the column names and a few sample values per column (`--sample-values`, `0` = headers only) to the
  language model and asks for a mapping in the spec schema; one repair round follows if the check finds problems, and the
  heuristic proposal is the fallback when the API is unavailable. Only use it on synthetic or de-identified files.
* **A reviewed spec can replace the proposal:** `--spec my_spec.json`.

## What the spec describes

Name layout (`separate`, `last_comma_first`, `first_last`, `none`), date of birth format (`dob_format`, a `strptime` string),
sex code mapping, phone column, address layout (`separate` columns or `one_line`), member-number handling
(`member_keep`: `prefix`, `suffix`, `full`, `none`), record date, delimiter and encoding. The staged fields are the same ones
the built-in adapters produce, and the same `normalise()` runs afterwards, so a spec cannot bypass the cleaning rules.

## What the checks catch

`onboarding.check()` runs the spec over the whole file and reports:

| Kind | Examples |
|---|---|
| **Problems** (block `--write`) | a mapped column does not exist; the key column is not unique; names missing; more than 5% of dates do not parse |
| **Warnings** | some dates do not parse; sex values that are not mapped; phone numbers that are not 10 digits; no date, phone or postal code at all (the source would match on names alone); **columns in the file that no field uses** (an extra field is never silently dropped: it stays in `source_record.raw` and the warning says so) |
| **Notes in the proposal** | a date format that is ambiguous between day and month (every sample fits both) is stated in the proposal's notes ("assumed day first, confirm with the source owner") rather than hidden |
| **Never guessed** | a member-number column whose masking is unclear is mapped to `member_keep: none` and flagged, because a wrong guess would add a misleading feature |

It also prints three example rows, file value next to cleaned value, so a human can see that a date such as `06.12.1952`
became `1952-12-06`.

## Demo: the `LAB` source

`data/demo/lab.csv` is a 400-row laboratory feed in a format none of the four built-in sources uses: semicolon delimiter,
a single `PATIENT_NAME` column in "first middle last" order, dates as `dd.mm.yyyy`, sex coded `1`/`2`, one-line address,
a masked insurance reference, and a record date as `yyyy/mm/dd`. The heuristic proposal alone found the right mapping.

`link-source LAB --expect data/demo/lab_expected.csv` linked the 400 rows through the incremental linker in a few seconds:
301 attached to an existing entity, 99 created a new entity, 3 went to the review queue. The expectation file says which rows
were derived from a stored record. Of the 300 rows that describe a person already in the database all 300 attached to the
right entity, and one of the 100 new-person rows was wrongly attached (attach precision 0.997, recall 1.000).

**Caveat.** The rows were derived from existing development records, so the numbers show that the onboarding path works end
to end (parse, clean, block, score, attach) and are not an independent accuracy estimate for an unseen source.

## Where it plugs in

* `backend/src/linkage/sources/declarative.py`: `SourceSpec`, `build_adapter`, `load_specs`, `save_spec`.
* `backend/src/linkage/onboarding.py`: `profile_file`, `propose_heuristic`, `propose_llm`, `check`, `register`, `render`.
* `ingest.default_sources()` includes an onboarded source only if its file is present, so a registered source whose file is
  absent does not break the default `ingest`.
* Tests: `backend/tests/test_onboarding.py` (18, including a scripted fake model for the language-model path).
