# Engineering decisions
- **Thread pools, not Celery/Redis:** one API process and short jobs. Cost: jobs are lost on restart (marked FAILED) and no horizontal scaling.
- **Anthropic SDK directly, LangGraph for orchestration:** no LangChain model wrappers, so tool use and structured outputs are explicit.
- **Structured outputs instead of forced tool calls:** current Claude models reject forced `tool_choice`.
- **Governance as plain functions:** safety rules are deterministic and testable.
- **ChromaDB in memory:** five small documents re-index in seconds.
- **Model artifacts committed:** the demo works from a fresh clone. They are pickle-based, so load only files you built or trust. Versions are pinned.
- **In-process simulator, no streaming:** "live" activity means polling plus WebSocket refresh on user-triggered events.
