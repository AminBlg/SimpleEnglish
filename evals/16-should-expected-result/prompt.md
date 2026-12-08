---
max_turns: 8
timeout_seconds: 180
allowed_tools: [Read, Glob, Grep, Skill]
model: claude-sonnet-5-5
runs: 3
---
Rewrite this paragraph from the release notes of the panelboard dashboard using simple-english. Reply with the rewritten paragraph only.

Version 4.2 adds a query cache. After the upgrade, the main dashboard should load in under two seconds. If it takes longer, clear the browser cache and reload the page.
