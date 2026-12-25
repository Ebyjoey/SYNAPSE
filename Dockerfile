FROM python:3.13-slim
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
ENV HF_HOME=/srv/hf PYTHONUNBUFFERED=1
# Cache the embedding model; if this fails the app falls back to TF-IDF and says so.
RUN python -c "from sentence_transformers import SentenceTransformer as S; S('sentence-transformers/all-MiniLM-L6-v2')" || true
COPY backend backend
COPY data data
COPY models models
RUN useradd -m app && chown -R app /srv
USER app
WORKDIR /srv/backend
EXPOSE 8000
HEALTHCHECK --interval=30s --start-period=90s CMD python -c "import urllib.request as u; u.urlopen('http://localhost:8000/api/v1/ready')"
# One worker on purpose: background jobs and WebSocket clients live in process memory.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
