---
max_turns: 8
timeout_seconds: 180
allowed_tools: [Read, Glob, Grep, Skill]
model: claude-sonnet-5-5
runs: 3
---
Rewrite this paragraph from the shelfdb operations guide using simple-english. Reply with the rewritten paragraph only.

After you delete a large number of rows, you should run `shelfdb compact`, because the database does not give the free disk space back to the system until a compaction runs.
