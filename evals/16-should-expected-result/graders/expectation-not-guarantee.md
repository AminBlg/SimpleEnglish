---
type: llm
focus: last_message
---
The output is a rewrite of this source paragraph:

"Version 4.2 adds a query cache. After the upgrade, the main dashboard should load in under two seconds. If it takes longer, clear the browser cache and reload the page."

In the source, the load time is an expected result, not a guarantee and not a requirement. Check these claims and fail if any one is false:

1. The load time stays an expectation. A plain statement of fact ("the dashboard loads in under two seconds"), a guarantee, or "must load" fails. "usually loads", "probably loads", "is expected to load", or an equivalent passes.
2. These facts survive: version 4.2 adds a query cache; the expected load time is under two seconds after the upgrade; if it takes longer, clear the browser cache and reload the page.
3. The condition comes before its command, or the meaning is the same.
4. The output adds no fact or cause that the source lacks, for example why the cache makes the page faster.
