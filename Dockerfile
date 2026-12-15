# syntax=docker/dockerfile:1
# Stage 1: build the review UI
FROM node:22-slim AS ui
WORKDIR /ui
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# Stage 2: API + trained model + built UI
FROM python:3.11-slim AS app
ARG GIT_SHA=unknown
ENV GIT_SHA=${GIT_SHA} PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
# LightGBM needs the OpenMP runtime, which the slim image does not include
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements.txt backend/requirements.txt
RUN pip install -r backend/requirements.txt
COPY backend/ backend/
RUN pip install --no-deps -e backend
COPY docs/ docs/
# the assistant answers questions from the project documentation
COPY README.md DATA.md AI_USAGE.md ./
COPY --from=ui /ui/dist frontend/dist
# run as an unprivileged user; only the folder where onboarded source specs are saved needs to be writable
RUN useradd --system --uid 10001 --no-create-home app && chown -R app:app /app/backend/sources.d
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health').status==200 else 1)"
CMD ["sh", "-c", "python -m linkage migrate && python -m linkage serve --host 0.0.0.0 --port 8000"]
