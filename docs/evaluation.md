# Evaluation
Run `python scripts/evaluate.py`. Output: `data/evaluation/results.json`, shown on the Evaluation page. Headline numbers are in the README.

- **ML only:** threshold chosen on the validation split.
- **ML + RL + rules:** PPO decisions with budget accounting, then governance floors.
- **LLM only and full hybrid:** run only with a key, on a sample (`--llm-sample`, default 60; one third suspicious). Compare those rows with each other, not with full-test-set rows.
- **Investigation cost:** analyst units (flag 1, escalate 3; ML-only flags count 1). API token spend is reported separately.
- **Faithfulness:** citation grounding only (cited ids were really retrieved). It does not verify each claim.
- **Retrieval:** 15 hand-written queries, small and written alongside the policies, so optimistic.

Results come from one data seed and one training seed. There are no confidence intervals across seeds.
