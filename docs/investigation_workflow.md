# Investigation workflow

```mermaid
stateDiagram-v2
  [*] --> NEW
  NEW --> ASSIGNED
  ASSIGNED --> INVESTIGATING
  INVESTIGATING --> PENDING_REVIEW
  INVESTIGATING --> ESCALATED
  INVESTIGATING --> CLOSED: AI report exists and no human approval required
  PENDING_REVIEW --> APPROVED
  PENDING_REVIEW --> REJECTED
  PENDING_REVIEW --> ESCALATED
  ESCALATED --> APPROVED
  ESCALATED --> REJECTED
  APPROVED --> CLOSED
  REJECTED --> INVESTIGATING
  REJECTED --> CLOSED
```

Cases are created for simulated transactions that score above the ML threshold, or manually. Due dates: HIGH 24h, MEDIUM 72h, LOW 7d. Every change is written to the audit log. Evidence attachments are text references, not file uploads.
