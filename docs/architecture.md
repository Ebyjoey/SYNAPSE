# Agent architecture

```mermaid
flowchart LR
  A[Investigator: gather evidence] --> B[Risk engine: ML + anomaly]
  B --> C[RL agent: PPO]
  C --> D[Investigator: retrieve policy]
  D --> E[Investigator: write report<br/>Claude or labelled mock]
  E --> F[Governance: validate + rules]
  F --> G[(Case, trace, audit)]
```

The case pipeline is a fixed LangGraph graph so every run collects the same evidence. In the chat, Claude chooses tools itself:

```mermaid
sequenceDiagram
  User->>API: POST /ai/chat
  API->>Claude: question + tool definitions
  loop until Claude stops calling tools (max 8)
    Claude->>API: tool_use
    API->>API: run tool, record trace
    API->>Claude: tool_result
  end
  Claude->>API: answer with policy ids
  API->>User: answer, trace, retrieved passages
```

Safety: the final action is the most severe of the rule floor, the RL action and the LLM recommendation. The LLM can raise severity, never lower it. Citations that were not retrieved are removed.
