# Database

PostgreSQL, migrated with Alembic. SQLite is used for quick local runs.

```mermaid
erDiagram
  customers ||--o{ transactions : "customer_id"
  transactions ||--o{ investigations : "transaction_id"
  users ||--o{ investigations : "assignee_id"
  investigations ||--o{ agent_traces : "investigation_id"
  users ||--o{ agent_traces : "user_id"
  investigations ||--o{ audit_logs : "investigation_id"
  investigations ||--o{ comments : "investigation_id"
  users ||--o{ comments : "user_id"
  users ||--o{ notifications : "user_id"
  investigations ||--o{ notifications : "investigation_id"
  customers {
    string id
    string name
    string home_city
    string segment
    float typical_amount
  }
  rl_runs {
    integer id
    string status
    integer timesteps
    json metrics
    datetime created_at
  }
  users {
    integer id
    string email
    string name
    string password_hash
    string role
    boolean is_active
    datetime created_at
  }
  transactions {
    string id
    string customer_id
    datetime timestamp
    float amount
    string city
    float lat
    float lon
    string category
    string device_id
    json features
    float anomaly_score
    float risk_score
    string risk_level
    string split
  }
  investigations {
    integer id
    string transaction_id
    string status
    string priority
    integer assignee_id
    datetime due_at
    json report
    string ai_state
    boolean requires_human
    datetime created_at
    datetime updated_at
  }
  agent_traces {
    integer id
    integer investigation_id
    integer user_id
    string kind
    string llm_mode
    json steps
    datetime created_at
  }
  audit_logs {
    integer id
    integer investigation_id
    string actor
    string action
    json detail
    datetime created_at
  }
  comments {
    integer id
    integer investigation_id
    integer user_id
    text body
    string kind
    datetime created_at
  }
  notifications {
    integer id
    integer user_id
    integer investigation_id
    string message
    boolean read
    datetime created_at
  }
```
