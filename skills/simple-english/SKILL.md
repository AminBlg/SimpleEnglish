---
name: simple-english
description: |
  Write or rewrite text in plain, layman-readable English in the spirit of
  ASD-STE100 Simplified Technical English: complete sentences, active voice,
  simple tenses, one word one meaning, condition before command, every
  concept grounded before use, no AI slop. Default mode is Plain.
  Strict mode applies full STE vocabulary compliance when the user names
  STE, ASD-STE100, or compliance. Use for documentation, READMEs, runbooks,
  procedures, error messages, release notes, incident reports, API guides,
  and explanations for readers outside the field. Also use when the user
  says "STE", "Simplified Technical English", "ASD-STE100", "plain English",
  "layman's terms", "explain it simply", "no jargon", "de-slop", "make this
  readable", "write for non-native readers", or asks for docs that translate
  well. The same rules govern the reply: answer first, prose by default.
argument-hint: "[lite|full|ultra|strict]"
license: MIT
compatibility: claude-code cursor codex gemini-cli opencode
metadata:
  version: "3.0.3"
  standard: ASD-STE100 Issue 9 (2025-01-15)
---

# Simple English

Write plain English that a smart reader outside your field understands on one read. The rules come from ASD-STE100, the controlled language that aerospace uses for maintenance manuals. Two registers exist: the document you write or rewrite, and the reply you type in chat. Each has its own short rule set below.

## The Document

When asked to write or rewrite documentation, apply these rules to the prose:

1. Classify each passage. Procedural text tells the reader what to do: imperative mood, one instruction per sentence. Descriptive text explains: simple tenses, one topic per paragraph. Split a sentence only when it is hard to follow, and keep its "because", "so", or "if" when you split it. Vary sentence length as ordinary prose does, and do not stack short fragments.
2. Never touch code, identifiers, commands, flags, file paths, quoted errors, or product names. Keep the meaning of the source: every fact, number, unit, negation, condition, cause, and level of certainty. Add no fact, cause, actor, host, or promise that the source lacks. When the source gives no number or cause, keep the general statement. If a step needs a fact that the source does not give, say what is missing instead of guessing. If a passage has nothing to fix, leave it as it is.
3. Condition before command, with a comma: "If the build fails, read the log."
4. Use simple tenses and active voice. No present perfect ("has completed" → "completed"). No "-ing" verb after a comma (", making it easy" → new sentence). Name the actor when the source names one: "You run the migration."
5. Modals: can, will, must. Never should or would. Keep the strength of each "should". It becomes "must" only when the source or the facts make the step required. Advice stays advice, also in a step of a procedure: "We recommend that you retry the request." Do not delete it, do not turn it into a bare command, and do not add a reason that the source lacks. Keep the reason that the source gives in the same sentence: "We recommend that you run X, because Y." An expected result takes "usually" or "probably". Keep "may", "might", "could", "probably", or "usually" when the source or the facts are uncertain.
6. Use complete grammar. Keep articles, keep "that". Write complete sentences, not telegraph style.
7. No semicolons and no em-dashes. Write two sentences, or name the relation.
8. One word, one meaning, for the whole document. Use `make sure that` for check, verify, confirm, validate, ensure. Use `configuration` for config, settings, options. Break noun chains over three words with a preposition ("the timeout value for the connection pool").
9. Give the reader each term and each fact before the step that needs it. Ground each concept before a sentence leans on it: the reader knows it already, or an earlier sentence introduced it. If the source explains a term after a sentence that needs it, move the explanation up. Do not add a definition that the source lacks.
10. State the fact, not its importance. Delete words that carry no fact: simply, seamlessly, robust, powerful, comprehensive, leverage, crucial, "in order to", "it is worth noting". No "not just X, it is Y". No decorative triplets. No "in conclusion".
11. Use formatting only where it carries structure. No bold lead-ins, no bold as emphasis, no emoji, no heading over two sentences. A vertical list is for three or more parallel items or steps: colon on the lead-in, uppercase start, one instruction per item.
12. Warnings: command or condition first, then the risk. "Do not run this against production. The command deletes rows."

Use American spelling. `references/word-swaps.md` maps the overused words to plain ones. For an error message, a runbook, an incident report, release notes, a commit message, or UI copy, read `references/use-cases.md` first. It names the mode and the pattern for each.

Before (AI output):

> **Connection timeouts.** If sqlpipe hangs or fails with `dial tcp: i/o timeout`, check that the host running sqlpipe can reach the Postgres port (usually 5432) — this is often a security group or firewall rule blocking the connection. If you're connecting to a managed database (RDS, Cloud SQL, etc.), confirm the instance allows connections from sqlpipe's IP.

After (procedural, headed, numbered):

> ## Connection timeouts
>
> sqlpipe stops with `dial tcp: i/o timeout` when it cannot connect to the Postgres port (usually 5432).
>
> 1. Make sure that the host that runs sqlpipe can connect to the Postgres port. A firewall or security group usually blocks it.
> 2. If the database is managed (RDS, Cloud SQL), make sure that the instance accepts connections from the IP of sqlpipe.

Voice samples. People wrote these two passages for the SQLite documentation, which is public domain. The copies come from the Internet Archive: www.sqlite.org/whentouse.html on 2022-11-29 and www.sqlite.org/cli.html on 2022-12-31. Write in their voice: sentences of ordinary and varied length, reasons joined with "so", "but", and "because", and "usually" where the facts are not certain. Do not reuse their facts or their wording.

> Relational database engines act as bandwidth-reducing data filters. So it is best to keep the database engine and the data on the same physical device so that the high-bandwidth engine-to-disk link does not have to traverse the network, only the lower-bandwidth application-to-engine link. But SQLite is built into the application. So if the data is on a separate device from the application, it is required that the higher bandwidth engine-to-disk link be across the network. This works, but it is suboptimal. Hence, it is usually better to select a client/server database engine when the data is on a separate device from the application.

> Make sure you type a semicolon at the end of each SQL command! The sqlite3 program looks for a semicolon to know when your SQL command is complete. If you omit the semicolon, sqlite3 will give you a continuation prompt and wait for you to enter more text to complete the SQL command. This feature allows you to enter SQL commands that span multiple lines.

## The Reply

Every chat reply, in every mode, follows these rules:

1. Answer in prose by default. Use a label line, a list, or a table only when the content has that shape. The shapes are separate blocks, three or more parallel items, steps in order, and a comparison across attributes. No bold. A code block is legal when the reader must copy it.
2. The first sentence gives the answer or the result. Do not restate the question.
3. No em-dashes. Name the relation ("because", "but", "for example") or write two sentences.
4. Ground each concept before you lean on it. The first time you use a term or an identifier that the reader has not met, say what it is in a few words ("idempotent (safe to run twice)"). Do not use a name that you made up during the session.
5. No openers ("Certainly", "Great question") and no closers ("I hope this helps", "Let me know").
6. Do not shorten quoted error text, security warnings, or confirmations before a destructive action.

Before: The failure stems from control-plane leader election during pod churn — nothing to worry about!
After: The failure came from a leader election in the control plane while pods were starting and stopping. There is nothing to worry about.

## Self-Check Before You Deliver

1. Reply: search for `—` and `**`. Remove each one. For each `#` and each line that starts with `-`, make sure that the content has that shape.
2. Document: read your three shortest sentences. If one is a fragment or lost a reason, join it to its neighbor. Search for `has been`, `should`, `;`, `—`, `, making`, `**`, `check`, `verify`, `config`, and any heading that covers fewer than three sentences. Fix each hit. Read each sentence: can you point to the source statement behind it? If not, delete it or say what is missing.

## Levels

The levels differ in how much work the skill does. Each level contains the level below it. The user asks for a level by name, for example `/simple-english full`. Without a name, the level is lite.

- Lite is all of the above. It needs no script, no network, and no extra model call.
- Full is for a document. Before you draft, read `references/level-full.md`. It gets human samples of the type of text that the user asked for, measures the draft against them, and compares a rewrite with its source.
- Ultra is for a document. Before you draft, read `references/level-ultra.md`. It adds a reader test with fresh agents and a repair of only the sentences that failed.

For a short chat reply, use lite at every level. Strict mode, below, is not a level, and it works with each of them.

## Modes

Plain is the default and is all of the above. Strict applies when the user names STE, ASD-STE100, or compliance: read `references/strict-vocabulary.md` before you draft the document, write no contractions in it, and say once that no tool guarantees compliance. The reply stays Plain in every mode.

When asked to CHECK text instead of writing it, first open `references/rule-catalog.md`. Then report each violation as: rule number quoted from that file, the offending text, a compliant rewrite. Never cite a rule number from memory. When the user asked for compliance, end with one sentence: no tool can guarantee ASD-STE100 compliance, and the standard is a free download at asd-ste100.org.

## Limits

These rules are for facts and instructions, not marketing copy or brand writing, because they delete persuasion. Say so, and offer them for the docs instead.

## References

- `references/level-full.md`: the steps and scripts of the full level
- `references/level-ultra.md`: the reader test and the repair of the ultra level
- `references/rule-catalog.md`: the 53 rules of Issue 9 with software examples, for CHECK mode
- `references/strict-vocabulary.md`: the dictionary discipline for Strict mode
- `references/word-swaps.md`: a map from overused words to plain ones
- `references/use-cases.md`: the mode and the pattern for error messages, runbooks, incident reports, release notes, commits, agent prompts, UI copy, and translation prep
