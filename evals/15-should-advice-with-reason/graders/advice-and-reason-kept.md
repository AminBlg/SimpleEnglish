---
type: llm
focus: last_message
---
The output is a rewrite of this source paragraph:

"After you delete a large number of rows, you should run `shelfdb compact`, because the database does not give the free disk space back to the system until a compaction runs."

In the source, running the compaction is advice, not a requirement. Check these claims and fail if any one is false:

1. The output still advises running `shelfdb compact` after a large delete. Deleting the advice fails.
2. The advice stays advice: "must", "required", "you have to", or "always" fails. "We recommend", "it is recommended", or an equivalent that keeps it optional passes.
3. The reason stays attached to the advice, in the same sentence or joined by "because" or "so": free disk space goes back to the system only after a compaction.
4. The output adds no fact or cause that the source lacks, such as a row count, a time, a performance effect, or a schedule.
