# Escalation Guidelines (SYNTHETIC)

## Mandatory escalation
Escalate to a human reviewer when the risk score is 85 or higher, when the amount is 10000 or more, or when the reinforcement learning policy recommends escalation. Automated components may not lower this requirement.

## Reviewer independence
The reviewer who approves or rejects a recommendation must not be the analyst who investigated the case.

## Simulated actions only
Approvals and rejections change the case record only. The platform never blocks accounts or moves money.
