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

## Measured after normalisation

Measured on the 200,000 records loaded by `python -m linkage ingest --partitions` (current normaliser, including the
extended name table), with the SQL under each table, so every figure can be reproduced in `psql` against a loaded database.
Percentages are of the records of that source. (`source_record` keeps the untouched row in `raw`, which is how the second query
sees what the normaliser removed.)

### Missing values after normalisation

| source | records | given | family | dob | sex | phone | street | city | state | postal | member no. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HOSP | 63,691 | 0.0 | 0.0 | 0.4 | 1.1 | 12.8 | 2.3 | 2.3 | 2.3 | 2.5 | 26.8 |
| CLINIC | 51,012 | 0.0 | 0.0 | 1.4 | 1.1 | 18.4 | 4.2 | 4.4 | 4.4 | 4.5 | 27.1 |
| PHARM | 50,971 | 0.0 | 0.0 | 6.2 | 1.1 | 10.7 | 4.6 | 4.6 | 4.6 | 4.8 | 27.2 |
| CLAIMS | 34,326 | 0.0 | 0.0 | 1.3 | 1.1 | 23.1 | 100.0 | 100.0 | 12.9 | 13.0 | 23.6 |

CLAIMS never carries a street or city (state and zip only), so those two columns are structurally empty, not dirty. Member
number is "neither the prefix nor the suffix fragment is present".

```sql
SELECT s.code AS source, count(*) AS records,
       round(100.0 * count(*) FILTER (WHERE r.given_norm IS NULL) / count(*), 1) AS given,
       round(100.0 * count(*) FILTER (WHERE r.family_norm IS NULL) / count(*), 1) AS family,
       round(100.0 * count(*) FILTER (WHERE r.dob IS NULL) / count(*), 1) AS dob,
       round(100.0 * count(*) FILTER (WHERE r.sex IS NULL) / count(*), 1) AS sex,
       round(100.0 * count(*) FILTER (WHERE r.phone10 IS NULL) / count(*), 1) AS phone,
       round(100.0 * count(*) FILTER (WHERE r.street_norm IS NULL) / count(*), 1) AS street,
       round(100.0 * count(*) FILTER (WHERE r.city_norm IS NULL) / count(*), 1) AS city,
       round(100.0 * count(*) FILTER (WHERE r.state_norm IS NULL) / count(*), 1) AS state,
       round(100.0 * count(*) FILTER (WHERE r.postal IS NULL) / count(*), 1) AS postal,
       round(100.0 * count(*) FILTER (WHERE r.member_suffix IS NULL AND r.member_prefix IS NULL) / count(*), 1) AS member
FROM source_record r JOIN source_system s USING (source_system_id)
WHERE s.code IN ('HOSP', 'CLINIC', 'PHARM', 'CLAIMS')
GROUP BY s.code ORDER BY min(s.source_system_id);
```

### Values present in the file but treated as missing

"Removed" counts records whose source field was non-empty but whose normalised value is missing: placeholders and values that
cannot be used (a phone with too few digits, an impossible date). The last column is the most common raw value among them.

| source | field | removed | most common raw value |
|---|---|---:|---|
| HOSP | dob | 26 | `1970-01-01` |
| HOSP | phone | 496 | `003033217` (too short) |
| HOSP | street | 647 | `UNKNOWN` |
| HOSP | postal | 146 | `44444` |
| HOSP | sex | 707 | `U` |
| CLINIC | dob | 17 | `01/07/2025` (after the record date) |
| CLINIC | phone | 1,675 | `000-000-0000` |
| PHARM | dob | 1,281 | `01/01/1900` |
| PHARM | phone | 401 | `345569880` (too short) |
| PHARM | postal | 111 | `2990` (too short) |
| CLAIMS | dob | 12 | `20171112` (after the record date) |
| CLAIMS | phone | 201 | `016714369` (too short) |
| CLAIMS | postal | 58 | `44444` |
| CLAIMS | sex | 382 | `0` |

PHARM stands out: 6.2% of its records have no usable date of birth, and the placeholder `01/01/1900` alone accounts for 1,281
of them (2.5% of PHARM), so passes that need a birth date reach PHARM records less often. Fields with no removed values (CLINIC and PHARM sex, CLINIC and PHARM street)
are left out of the table.

```sql
-- present in the source file but treated as missing after normalisation, with the most common raw value
WITH m(code, field, raw_key, is_null) AS (
  VALUES ('HOSP','dob','dob',false),('HOSP','phone','phone',false),('HOSP','sex','sex',false),('HOSP','street','addr_line1',false),('HOSP','postal','postal_code',false),
         ('CLINIC','dob','birth_date',false),('CLINIC','phone','contact_no',false),('CLINIC','sex','gender',false),('CLINIC','street','address',false),
         ('PHARM','dob','dob',false),('PHARM','phone','mobile',false),('PHARM','sex','sex',false),('PHARM','street','street',false),('PHARM','postal','zip',false),
         ('CLAIMS','dob','dob',false),('CLAIMS','phone','phone',false),('CLAIMS','sex','gender_code',false),('CLAIMS','postal','zip',false)),
rows AS (
  SELECT s.code, m.field, btrim(r.raw ->> m.raw_key) AS raw_value,
         CASE m.field WHEN 'dob' THEN r.dob IS NULL WHEN 'phone' THEN r.phone10 IS NULL WHEN 'sex' THEN r.sex IS NULL
                      WHEN 'street' THEN r.street_norm IS NULL WHEN 'postal' THEN r.postal IS NULL END AS now_null
  FROM source_record r JOIN source_system s USING (source_system_id) JOIN m ON m.code = s.code)
SELECT code, field, count(*) FILTER (WHERE now_null AND raw_value <> '') AS removed,
       (SELECT mode() WITHIN GROUP (ORDER BY raw_value) FROM rows x WHERE x.code = rows.code AND x.field = rows.field AND x.now_null AND x.raw_value <> '') AS most_common_raw_value
FROM rows GROUP BY code, field ORDER BY CASE code WHEN 'HOSP' THEN 1 WHEN 'CLINIC' THEN 2 WHEN 'PHARM' THEN 3 ELSE 4 END, field;
```

### Most common given names

| source | ten most common normalised given names (count) |
|---|---|
| HOSP | michael 792, daniel 693, david 609, christopher 566, james 543, john 515, robert 511, jennifer 436, lisa 420, jacob 390 |
| CLINIC | daniel 554, michael 528, david 483, christopher 373, jennifer 362, james 348, jacob 343, john 333, robert 318, lisa 303 |
| PHARM | michael 493, daniel 484, david 357, james 321, **a 318**, **j 309**, christopher 299, jason 293, jennifer 284, ashley 280 |
| CLAIMS | michael 541, david 413, daniel 374, james 347, john 328, robert 305, **christophe 303**, jennifer 289, william 238, kevin 235 |

Two entries in this table are data quality, not names. PHARM has hundreds of records whose "given name" is a single initial
(`a`, `j`, 318 and 309 records): the source gave an initial, and the model has the features `given_is_initial` and `given_prefix` for exactly this case. CLAIMS truncates names at 10 characters, so `christophe` is `christopher` cut short; the normaliser
keeps it as given and the name-similarity features absorb the difference.

```sql
SELECT code AS source, string_agg(given_norm || ' ' || n, ', ' ORDER BY n DESC, given_norm) AS ten_most_common_given_names
FROM (SELECT s.code, r.given_norm, count(*) AS n,
             row_number() OVER (PARTITION BY s.code ORDER BY count(*) DESC, r.given_norm) AS rk
      FROM source_record r JOIN source_system s USING (source_system_id)
      WHERE s.code IN ('HOSP', 'CLINIC', 'PHARM', 'CLAIMS') AND r.given_norm IS NOT NULL
      GROUP BY s.code, r.given_norm) t
WHERE rk <= 10 GROUP BY code ORDER BY CASE code WHEN 'HOSP' THEN 1 WHEN 'CLINIC' THEN 2 WHEN 'PHARM' THEN 3 ELSE 4 END;
```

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
