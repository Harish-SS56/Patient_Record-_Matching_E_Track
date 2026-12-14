# Patient Record Matching (Track E)

Value Health AI/ML Hackathon 2027. Decide which records across several source systems describe
the same person, and group them.

**Status:** the architecture, models and stack are not decided yet. `frontend/` and `backend/`
are deliberately empty placeholders.

```
.
├── DATA.md              how the synthetic data was generated, its size, fields, gaps and split
├── data/                generated data (see below)
│   ├── raw/             four source files with different formats
│   └── truth/           true entity per record and the dev / test / bulk split, evaluation only
├── data_generation/     seeded generator, split rule, difficulty report and tests
├── backend/             empty
└── frontend/            empty
```

Regenerate the data (about 10 seconds, byte-identical with the same seed):

```
cd data_generation
pip install -r requirements.txt
python -m synth.generate
python -m synth.split
```

Never commit API keys. Keep them in a local `.env`, which is git-ignored.
