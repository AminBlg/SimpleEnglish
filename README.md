<p align="center">
  <strong>Make your AI agent write plain English that a reader understands on the first read.</strong>
</p>

<p align="center">
  An agent skill built on <a href="https://www.asd-ste100.org/">ASD-STE100 Simplified Technical English</a>, the controlled language of aerospace manuals since 1983.<br>
  It writes plain English by default. When you ask for it, it applies strict STE.
</p>

<p align="center">
  <a href="https://agentskills.io"><img src="https://img.shields.io/badge/SKILL.md-open_standard-blue?style=flat" alt="Agent Skills"></a>
  <a href="skills/simple-english/SKILL.md"><img src="https://img.shields.io/badge/version-3.0.3-blue?style=flat" alt="version 3.0.3"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-lightgrey?style=flat" alt="MIT"></a>
  <a href="https://github.com/AminBlg/SimpleEnglish/stargazers"><img src="https://img.shields.io/github/stars/AminBlg/SimpleEnglish?style=flat&logo=github&color=yellow" alt="GitHub stars"></a>
</p>

<p align="center">
  <a href="https://trendshift.io/repositories/97933?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-97933" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/97933/daily" alt="AminBlg%2FSimpleEnglish | Trendshift" width="250" height="55"/></a>
</p>

The skill works in every agent that reads the [Agent Skills standard](https://agentskills.io): Claude Code, Cursor, VS Code Copilot, OpenAI Codex, Gemini CLI, Goose, OpenCode, and about 25 more. It is one folder with no dependencies, under the MIT license.

## What it does

The skill removes the habits that make AI text hard to read: filler words, stacked formatting, em-dashes, vague duty words, and claims that the source never made. Its rules tell the agent to keep every fact, number, condition, and level of certainty of the source, and to add none. The agent does not always manage that, and the example below shows one slip.

<table>
<tr>
<th width="50%">Source text</th>
<th width="50%">With the skill</th>
</tr>
<tr>
<td valign="top">

> Leveraging sqlpipe's robust streaming architecture, you can seamlessly push any Postgres table to S3 as Parquet with minimal configuration overhead. Before getting started, you should ensure that your AWS credentials have been properly configured — this is crucial for avoiding frustrating permission issues down the line. It's worth noting that sqlpipe automatically handles retries, making it easy to run unattended. To kick off a sync, simply run `sqlpipe sync --bucket my-bucket --table orders` and sqlpipe will take care of the rest. If the process fails with `AccessDenied: s3:PutObject`, you'll want to double-check that the IAM role attached to the host allows writes to the bucket, which is a common gotcha for first-time users.

</td>
<td valign="top">

> You can copy any Postgres table to S3 as a Parquet file with sqlpipe. It needs very little configuration.
>
> Before you start, set up your AWS credentials. If you skip this step, you will probably get permission errors later.
>
> To start a sync, run this command:
>
> ```
> sqlpipe sync --bucket my-bucket --table orders
> ```
>
> sqlpipe retries automatically, so you can run it without watching it.
>
> If the sync fails with `AccessDenied: s3:PutObject`, make sure that the IAM role attached to the host allows writes to the bucket. This is a common problem for first-time users.

</td>
</tr>
</table>

The right side is unedited output of version 3.0.0 on claude-sonnet-5-5, the first of three runs of eval case 01 on 2026-11-22. The file is [`evals/results/v3-2026-11-22/step6-contractions-strict-only.json`](evals/results/v3-2026-11-22/step6-contractions-strict-only.json). It adds one hedge. The source gives no likelihood for the permission errors, but the output says "probably". The second run says "may", and the third run states the errors as a sure result. More rewrites are in [`examples/before-after.md`](examples/before-after.md).

## Install

Any agent, with the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add AminBlg/SimpleEnglish
```

This installs the skill only. It does not install the session hook or the output style, so the setting `outputStyle: simple-english:simple-english` does nothing without the plugin.

Claude Code plugin, with the output style and the writing checks:

```bash
claude plugin marketplace add AminBlg/SimpleEnglish && claude plugin install simple-english@simple-english
```

The output style is what loads the rules in Claude Code, so turn it on. Select `simple-english:simple-english` with `/config` under Output style, or put `{"outputStyle": "simple-english:simple-english"}` in `~/.claude/settings.json`. The short name does not resolve.

Codex plugin, with the session hook:

```bash
codex plugin marketplace add AminBlg/SimpleEnglish
codex plugin add simple-english@simple-english
```

Codex asks you to trust the hook before its first run. The hooks need Node.js. The details are in [`src/hooks/README.md`](src/hooks/README.md).

If your tool has no skill support, paste the rule block of [`prompts/system-prompt.md`](prompts/system-prompt.md) into your system prompt, `AGENTS.md`, or `.cursorrules`. The page ends with a short version for tight budgets.

## Use

With the Claude Code or Codex plugin, the rules are active in every session. With the skill only, ask for technical writing, or say "rewrite this with simple-english".

The skill has three levels for documents. Lite is the default.

- `/simple-english full` gets human-written samples of the type of text that you asked for, such as a README, release notes, or a postmortem. The samples come from pages dated before 2022-11-30 and stay on your machine. Scripts then compare the sentence lengths of the draft with the samples, and list the facts that a rewrite lost or added. It needs Python 3, and a network connection for the first sample of each type.
- `/simple-english ultra` also tests the draft on fresh agents that know nothing of your session, and repairs only the sentences that they could not follow. It costs about three extra agent calls for each document, and it needs a tool that can start agents.

To use the STE dictionary discipline, name STE, ASD-STE100, or compliance in your request. To check a text instead of rewriting it, ask the skill to check it. The report quotes the rule number for each violation.

## How it was tested

The tests, the raw files, and the limits of each figure are in [`evals/results/`](evals/results/README.md). The [CHANGELOG](CHANGELOG.md) records the measured effect of each release.

## FAQ

Does this make output STE-certified? No. Nothing does, because ASD certifies no tool. Strict mode gets close. Word-level rulings are in the official standard, a [free download](https://www.asd-ste100.org/request.html).

Why not just prompt "write clearly"? "Clearly" is an opinion. "Keep every source fact and add none" is a rule that an agent can follow and a test can check.

Why a standard from 1983? It is maintained (Issue 9, January 2025), numbered, and testable. Its rules also go against most AI writing habits.

How was it built? Against the primary Issue 9 text, not summaries. A community audit ([#4](https://github.com/AminBlg/SimpleEnglish/issues/4)) checked the vocabulary tables against the dictionary. [`tools/ste-dictionary/`](tools/ste-dictionary/README.md) builds the word lists from your own copy of the free PDF, because the standard forbids reproduction without written authority from ASD.

## Contributing

Open an issue for questions and bug reports. Pull requests are welcome. A change that moves a published number ships the raw files with it, and `python3 evals/check_numbers.py` must pass. Run `python3 evals/ste_lint.py --self-test` before you push. Say in the PR whether an agent wrote the code, and do not add attribution trailers.

## Star history

[![Star History Chart](https://api.star-history.com/chart?repos=AminBlg/SimpleEnglish&type=date&legend=top-left)](https://www.star-history.com/?repos=AminBlg%2FSimpleEnglish&type=date&legend=top-left)

## License

MIT for everything here. The repo paraphrases the rules for teaching and reproduces no spec text or dictionary content. Unofficial project, not affiliated with or endorsed by ASD or STEMG. ASD-STE100 is a registered trademark of ASD.
