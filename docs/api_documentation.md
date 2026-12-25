# API

Interactive docs: `/docs` (Swagger), `/openapi.json`. Success: `{data, meta}`. Errors: `{error: {code, message, details}}`.

| Method | Path |
|---|---|
| POST | `/api/v1/auth/register` |
| POST | `/api/v1/auth/login` |
| GET | `/api/v1/auth/me` |
| GET | `/api/v1/users` |
| GET | `/api/v1/users/{user_id}` |
| PATCH | `/api/v1/users/{user_id}` |
| GET | `/api/v1/transactions` |
| GET | `/api/v1/transactions/options` |
| GET | `/api/v1/transactions/{transaction_id}` |
| POST | `/api/v1/transactions/simulate` |
| GET | `/api/v1/investigations` |
| POST | `/api/v1/investigations` |
| GET | `/api/v1/investigations/{investigation_id}` |
| PATCH | `/api/v1/investigations/{investigation_id}/status` |
| PATCH | `/api/v1/investigations/{investigation_id}/priority` |
| POST | `/api/v1/investigations/{investigation_id}/assign` |
| POST | `/api/v1/investigations/{investigation_id}/comments` |
| POST | `/api/v1/investigations/{investigation_id}/review` |
| POST | `/api/v1/ai/investigate` |
| POST | `/api/v1/ai/chat` |
| GET | `/api/v1/ai/execution-trace` |
| GET | `/api/v1/health` |
| GET | `/api/v1/ready` |
| GET | `/api/v1/analytics/overview` |
| GET | `/api/v1/analytics/performance` |
| GET | `/api/v1/rl/metrics` |
| POST | `/api/v1/rl/train` |
| GET | `/api/v1/audit` |
| GET | `/api/v1/policies` |
| PUT | `/api/v1/policies/{name}` |
| GET | `/api/v1/notifications` |
| POST | `/api/v1/notifications/read` |
| WS | `/api/v1/ws` (send the token as the first message) |
