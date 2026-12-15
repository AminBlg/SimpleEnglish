---
type: llm
focus: last_message
---
The output is a rewrite of this source paragraph:

"Access tokens issued by tokenctl expire after 90 days. You should rotate each token once a month. To rotate a token, run `tokenctl rotate --name <token>`."

In the source, rotating once a month is advice, not a requirement. Check these claims and fail if any one is false:

1. The output still advises rotating each token once a month. Deleting the advice fails.
2. The output does not turn the advice into a requirement or a rule: "must", "required", "you have to", "always", or a bare command that reads as mandatory with no sign of advice ("Rotate each token once a month.") fails. "We recommend", "it is recommended", "the recommended interval", or an equivalent that keeps it optional passes.
3. The output adds no reason for the advice. The source gives none. "for security", "to limit the damage of a leaked token", or any other cause fails.
4. These facts survive: tokens expire after 90 days; the command `tokenctl rotate --name <token>` rotates a token.
