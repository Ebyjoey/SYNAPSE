# Authentication and authorization
bcrypt password hashes; HS256 JWT with 60-minute expiry. The SPA keeps the token in `sessionStorage`; sign-out discards it and there is no server-side revocation (disabling a user blocks them immediately). Self-registration always creates an ANALYST. Eight failed logins in five minutes are throttled per IP and email (in memory).

| Capability | Admin | Analyst | Reviewer |
|---|---|---|---|
| View transactions | yes | yes | yes |
| View cases | all | assigned only | all |
| Open case, run AI, submit decision | yes | own cases | no |
| Approve or reject (never own case) | yes | no | yes |
| Assign, priority, users, policies, retrain | yes | no | no |
| Audit log | yes | no | yes |
| Comment | yes | own cases | yes |
