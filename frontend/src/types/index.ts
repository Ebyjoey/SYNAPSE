export type Role = "ADMIN" | "ANALYST" | "REVIEWER";
export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
}
export interface Txn {
  id: string;
  customer_id: string;
  customer_name: string;
  timestamp: string;
  amount: number;
  city: string;
  category: string;
  anomaly_score: number;
  risk_score: number;
  risk_level: string;
  investigation_status: string | null;
  investigation_id: number | null;
}
export interface Step {
  step: number;
  agent: string;
  tool: string;
  args: unknown;
  result: unknown;
}
export interface Passage {
  id: string;
  title: string;
  section: string;
  text: string;
  similarity: number;
}
export interface Case {
  id: number;
  transaction_id: string;
  status: string;
  priority: string;
  assignee_id: number | null;
  assignee: string | null;
  due_at: string;
  ai_state: string;
  requires_human: boolean;
  amount: number;
  city: string;
  risk_score: number;
  customer_name: string;
}
export interface CaseDetail extends Case {
  report: null | {
    llm_mode: string;
    report: { summary: string; facts: string[]; assumptions: string[]; recommendation: string };
    governance: {
      final_action: string;
      rule_reasons: string[];
      valid_citations: string[];
      insufficient_evidence: boolean;
      llm_overridden: boolean;
    };
    risk: { risk_score: number; top_factors: { feature: string; value: number; impact: number }[] };
    rl: { action: string; probabilities: Record<string, number> };
    policy: { passages: Passage[] };
  };
  comments: { id: number; author: string; body: string; kind: string; created_at: string }[];
  timeline: { id: number; actor: string; action: string; detail: Record<string, unknown>; created_at: string }[];
  trace: Step[];
}
