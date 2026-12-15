# Hosting on Vercel (what runs at the URL in the main README)

The whole app (API and UI) runs as one Vercel Python function backed by a Neon PostgreSQL database; the FastAPI process serves the built UI as it does in Docker.

Files here: `api/index.py` (entry point, preloads the OpenMP library LightGBM needs), `vercel.json` (which folders go into the function), `requirements.txt` (the backend pins without the packages the API does not import).

To reproduce, in an empty folder: copy `api/`, `vercel.json` and `requirements.txt` from here; copy `backend/src`, `backend/models`, `backend/db`, `docs/` and a build of the UI (`frontend/dist`, built with `VITE_API_BASE` empty) into the same layout; get a Linux `libgomp.so.1` built for Amazon Linux 2023 into `lib/` (for example `docker run public.ecr.aws/amazonlinux/amazonlinux:2023 dnf install -y libgomp`, then copy `/usr/lib64/libgomp.so.1.0.0` out as `lib/libgomp.so.1`); then `vercel deploy --prod`.

Environment variables (Vercel project settings, never committed): `DATABASE_URL` (Neon), `AUTH_REQUIRED=true`, `JWT_SECRET`, `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD`, `DB_POOL_MAX=3`, and any AI provider keys (`GEMINI_API_KEY_1` and so on).

Database: run `python -m linkage migrate` against Neon, then copy the tables. Neon's free storage is smaller than the full database (candidate pairs are 632 MB of 876 MB), so only the pairs scored 0.306 or higher were copied (257,962 of 1,728,468): every confident link and the whole review queue, but not the low-scoring candidates that blocking also proposed. Records, entities, links, the model and the documentation index are complete (268 MB).

Limits: serverless, so the first request after idle is slower (model load, about 3 s); no background threads; the full 200,000-record load is run once from a laptop, not on Vercel.
