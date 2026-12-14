# Synthetic patient-record generator

Generates the dataset Track E asks for: about 200,000 synthetic patient records from four
source systems, with tagged noise, lookalike relatives, a separate truth file and an
entity-disjoint split. Runs in about 10 seconds. Output goes to `../data` by default.

```
cd data_generation
pip install -r requirements.txt
python -m synth.generate                # ../data/raw/*.csv|psv + ../data/truth/entity_truth.csv
python -m synth.split                   # ../data/truth/split.csv (dev / test / bulk)
python -m synth.check                   # difficulty report, dev only
python -m pytest -q tests               # 5 invariants, a few seconds
```

If pytest crashes while loading a plugin on a laptop with the globally installed `schemathesis`
(`_pytest.subtests`), run it as `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests`,
or use a clean virtual environment.

| File | Role |
|---|---|
| `synth/config.py` | every tunable number: mix, household shapes, noise rates, split cutoffs |
| `synth/lexicon.py` | nickname, phonetic and keyboard tables, street abbreviations, payer prefixes |
| `synth/people.py` | households, true attributes, address and phone histories, maiden names |
| `synth/noise.py` | tagged corruptions with source and locale multipliers |
| `synth/formats.py` | the four source layouts |
| `synth/generate.py` | orchestration, global shuffle, key assignment, file writing |
| `synth/split.py` | the sealed-split rule (SHA-256 of seed and household id) |
| `synth/check.py` | dev-only difficulty and quality report |

See `../DATA.md` for the documented dataset. Design rules: the truth lives in its own file and is
read only by evaluation code; record keys are shuffled so they leak nothing; the split depends only
on the seed and household id; noise rates were calibrated on dev only.
