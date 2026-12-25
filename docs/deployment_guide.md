# Deployment
## Single VM (simplest, low cost)
A VM with at least 2 GB RAM and Docker:

    cp .env.example .env   # set JWT_SECRET, POSTGRES_PASSWORD, DEMO_PASSWORD
    docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build

Put HTTPS in front of port 8080 (for example Caddy).

## Managed services
Backend container (root `Dockerfile`) on a container host with 1 GB+ RAM, managed PostgreSQL (`DATABASE_URL=postgresql+psycopg://…`), frontend static build on any static host with `/api` rewritten to the backend, including WebSocket upgrade. PyTorch makes 512 MB instances too small.

Migrations run on container start. Probes: `/api/v1/health` (liveness), `/api/v1/ready` (database and models). Run one API replica.

Variables are listed in `.env.example`. A public demo lets anyone register as an analyst and, with a key set, spend your API credit: keep mock mode on or restrict access.
