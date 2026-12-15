# DATA.md

All data is synthetic. No real patient, person, address or insurance record was used or imitated.
Numbers below are measured on the output of `python -m synth.generate` with seed 20261214 and
Faker 40.69.0. Re-measure after any change to `synth/config.py`.

## How it was generated

A seeded Python generator (`synth/`) in four steps:

1. **People and households.** Households are drawn from seven shapes (single, couple, family,
   single parent, Jr/Sr, siblings, twins). Each person gets a true name, birth date, gender, phone
   history, address history (households move together), an insurance policy number shared across
   the household with one suffix per person, and, for some wives, a maiden name used before a
   marriage date. Names come from Faker's `en_US` (with its built-in frequencies) and `en_IN`
   (with a Zipf skew over a seeded order). 70% of households are US, 30% Indian.
2. **Records.** Each person gets 1 to 8 records (mean 2.6) spread over one to four source systems,
   each on a random date inside the person's active window. The true value at that date is used,
   so old addresses, old phones and maiden names appear naturally.
3. **Noise.** Per record, per field, with source- and locale-specific rates and a correlated
   "sloppy record" multiplier (12% of records carry roughly three times the usual error rate).
   Every corruption is tagged in the truth file, never in the source files.
4. **Formatting.** Four source systems with different columns, name layouts, date formats, phone
   styles, address detail and partial insurance numbers.

Reproducible: same seed and package versions give byte-identical files (checked by SHA-256 across
two full runs). People, record selection and noise use separate random streams, so changing a
noise rate does not change who exists.

## Size

| | Records | Entities | Notes |
|---|---:|---:|---|
| Total | 200,000 | 76,213 | 46,827 households; 29.9% of entities have one record |
| HOSP | 63,691 | | comma CSV, ISO dates, title-case names |
| CLINIC | 51,012 | | pipe-delimited, `LAST, FIRST M`, MM/DD/YYYY, one-line address |
| PHARM | 50,971 | | comma CSV, `First Last`, DD/MM/YYYY, +country-code phones |
| CLAIMS | 34,326 | | uppercase, truncated names, YYYYMMDD, state and zip only |

Source shares differ slightly from the configured weights because each entity first draws which
systems it appears in.

## Fields (every source)

Name (layout differs), date of birth, gender, phone, address (detail differs), a **partial**
insurance member number, source record key, record date. Partial member numbers differ by
source: HOSP keeps the last 8 characters, CLINIC masks all but the last 4, PHARM keeps the first 6,
CLAIMS keeps the first 8. Family members share a policy base and differ only in a two-digit
suffix, so prefix-only sources cannot tell them apart.

## Ground truth

`data/truth/entity_truth.csv`: one row per record with `entity_id`, `household_id`, `relation`,
`lookalike`, `locale` and `noise_tags`. It is read only by evaluation code. Record keys are
assigned after a global shuffle, so a key never reveals its entity (key-to-entity correlation
measured at about 0.00 for every source).

## Noise and lookalikes

Tags and the share of dev records carrying each (a record can carry several; 56.8% carry at least
one): old address 16.4%, phone missing 10.6%, old phone 7.7%, nickname 5.3%, address missing 5.1%,
member number missing 4.6%, family-name typo 4.4%, initial instead of given name 4.1%, address typo
3.9%, given-name typo 3.8%, swapped given and family name 2.4%, phone typo 2.1%, maiden name 2.0%,
birth date missing 1.6%, given-name phonetic variant 1.6%, placeholder value 1.5%, family-name
phonetic variant 1.4%, member number typo 1.3%, birth year wrong 1.3%, gender missing 1.1%,
day and month swapped 1.1%, birth day wrong 0.8%, short form 0.2%, truncated name 0.1%.

Lookalike entities (all data): in a family household 40,139; siblings 3,232; twins 1,964;
Jr/Sr pairs 1,846; living alone 29,032. On dev there are 2,002 pairs of different people with the
same normalised given and family name and 786 pairs with the same family name and birth date.

## Split

Entity-disjoint, by household, so twins and families stay on one side and both dev and test
contain hard negatives. The rule is a pure function of the seed and the household id (SHA-256
bucket): below 0.10 dev, 0.10 to 0.30 sealed test, the rest bulk (`synth/split.py`).

| Split | Records | Entities | True pairs |
|---|---:|---:|---:|
| dev | 20,220 | 7,754 | 25,707 |
| test (sealed) | 40,555 | 15,382 | 52,186 |
| bulk | 139,225 | 53,077 | 179,270 |

About 62% of true pairs are within one source (duplicate registrations: 62.4% in dev and test, 61.1% in bulk); the rest cross sources.

## Difficulty calibration

Calibrated on **dev only**. Baseline E0, exact match on lower-cased letters of given name, family
name and birth date, scores on dev: precision 0.9999, recall 0.578, pairwise F1 0.733. Noise was
tuned until this sat inside the 0.6 to 0.75 band so the data is neither trivial nor hopeless.

## Known gaps and biases

- City, state and zip are drawn independently, so a city and its state can disagree. Some US
  state codes are territories.
- Names are not cohort-specific: children draw from the same pool as adults.
- Noise is independent across fields except through the sloppy-record multiplier. Real errors
  correlate more (one bad import, one careless clerk).
- Multi-person households hold 62% of entities and twins 2.6%, far above real rates. This is a
  deliberate choice to create many lookalike negatives.
- Nickname and phonetic tables are small hand-written lists; they only fire for names they cover.
- Two locales only, Latin script only, binary gender, no real transliteration variants beyond
  the phonetic rule table.
- Phone numbers are random and may coincide with real numbers; insurance numbers and payers are
  fictional.
- Marriage name changes are modelled only for wives in male-female couples.
- Record dates run from 2016-01-01 to 2026-12-01 with no seasonality.

## Reproduce

The generated files are committed under `data/` for the team's convenience; the scripts recreate
them exactly.

```
cd data_generation
pip install -r requirements.txt
python -m synth.generate               # writes ../data/raw and ../data/truth/entity_truth.csv
python -m synth.split                  # writes ../data/truth/split.csv
python -m synth.check                  # dev only; add --include-test to look at test
```

## How the pipeline reads this data

* `python -m linkage ingest --partitions` loads the four files in `data/raw/` through one adapter per source
  (`backend/src/linkage/sources/`) into `source_record`, which keeps the normalised columns and the untouched row as JSON.
* Placeholders are treated as missing: PHARM date of birth `1900-01-01`, CLINIC phone `0000000000`, HOSP address `UNKNOWN`,
  sex `U`. Dates before 1901, after the record date, or equal to `1970-01-01` are treated as missing.
* Member-number fragments differ by source and are kept in two columns: HOSP last 8 characters and CLINIC masked last 4
  (`XXXXXX1234`, the X's are stripped) go to `member_suffix`; PHARM first 6 and CLAIMS first 8 go to `member_prefix`.
* `data/truth/` is read only by `backend/src/linkage/truth.py`, for training and evaluation. A test fails if any serving
  module touches it.
* Partitions for the rehearsal: `dev` and `test` come from `data/truth/split.csv`; the bulk records are split into `train` and
  `calib` 80/20 by a hash of the household id, so no entity is in two partitions. Loaded counts: train 111,606, calib 27,619,
  dev 20,220, test 40,555.
