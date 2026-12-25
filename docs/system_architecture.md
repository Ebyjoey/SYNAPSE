# System architecture

```mermaid
flowchart LR
  Browser[React SPA] -->|REST /api/v1 + WebSocket| Nginx --> API[FastAPI]
  API --> PG[(PostgreSQL)]
  API --> Pool[Thread pools: AI and RL jobs]
  Pool --> LG[LangGraph]
  LG --> ML[(Model files)]
  LG --> Chroma[(In-memory ChromaDB)]
  LG --> Claude[Claude API]
```

Layers: `api` (HTTP, auth) → `services` (workflow, jobs, events) → `database` (models, queries). AI code (`ml`, `rl`, `rag`, `llm`, `agents`) does not import the API layer.
