# Testing
| Suite | Covers |
|---|---|
| `backend/tests` (pytest) | auth, roles, lifecycle, database constraints, leakage-free features, ML, Gymnasium contract, saved PPO policy, retrieval, governance, Claude request shape and tool loop (stubbed SDK) |
| `frontend/src/test` (Vitest + Testing Library) | role navigation, error and empty states, login failure, confirm dialog |
| `frontend/e2e` (Playwright) | analyst-to-reviewer flow, every page renders without console errors |

No test calls the real Claude API. Set `TEST_DATABASE_URL` to run pytest on PostgreSQL (that database is wiped).
