---
max_turns: 8
timeout_seconds: 180
allowed_tools: [Read, Glob, Grep, Skill]
model: claude-sonnet-5-5
runs: 3
---
Rewrite this paragraph from the tokenctl README using simple-english. Reply with the rewritten paragraph only.

Access tokens issued by tokenctl expire after 90 days. You should rotate each token once a month. To rotate a token, run `tokenctl rotate --name <token>`.
