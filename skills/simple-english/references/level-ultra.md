# Ultra level

Use this level for a document, not for a short chat reply. It contains the full level, so do the steps of `level-full.md` first. Then test the draft on a reader that has only the text.

The writer cannot be that reader, because the writer knows the source and the session. So the reader is a fresh agent with no history. A plain "play the reader" prompt reads too well and never admits confusion. For that reason the reader works in two parts: one agent takes short notes, and a second agent answers questions from those notes alone.

No step here asks a model which version is better written. Models are poor judges of that.

The commands below name each script as `scripts/NAME.py`. Run them from the folder that holds `SKILL.md`, because the path starts there.

## Steps

1. Write the draft with the full level.
2. Write 6 to 10 questions, each with a short answer. Each question covers one fact, number, condition, or action that the reader needs. For a rewrite, take them from the source. For a new text, take them from what you mean to say. Beside each question, note the sentence of the draft that carries the answer. Keep this list to yourself.
3. Start a fresh agent for the notes. Give it only the draft and the notes brief below. Set the word limit to half the length of the draft, and to 80 words at least. If the draft is longer than 400 words, run steps 3 to 5 on one section at a time. If you can choose the model, choose a smaller one than your own.
4. Start a second fresh agent for the answers. Give it only the NOTES part from step 3, your questions without the answers, and the answer brief below.
5. Grade the answers against your own. A wrong answer or an "I don't know" points at the sentence that carries that fact. Add each sentence that the notes agent quoted under UNSURE. Add the first sentence that uses each of its UNKNOWN WORDS.
6. Drop an item that only asks for a fact, a reason, or a number that the source does not give. For a rewrite, list such a term at the end under "Not explained in the source".
7. Repair only the sentences that are left. Restate a sentence or join it to its neighbor. Do not turn one sentence into several short ones. Change nothing else in the draft.
8. Run the guard: `python3 scripts/factdiff.py --unchanged - --allowed N,N`, with the numbers of the sentences that you repaired. Put the draft on standard input, then a line of `=====`, then the repaired text. If the guard reports a changed sentence, restore it. If it reports an added sentence, delete it.
9. For a rewrite, start a third fresh agent with the source, the repaired text, and the fidelity brief below. Fix only the sentences that it lists. If it reports a claim that the source does not make, remove that claim.
10. Stop. Run steps 3 to 8 a second time only if the first round led to a repair, and never run a third round.

End with one line for the user: how many questions the reader missed, how many sentences you repaired, and how many items you dropped in step 6.

A rewrite of a draft with 400 words or fewer costs three agent calls: two for steps 3 and 4, and one for step 9. A second round adds two more. A new text has no step 9, so it costs two calls, or four with a second round. A longer draft costs two calls for each section in each round.

## If the tool has no fresh agents

Do not play the reader yourself. Run the scripts of the full level and step 8 only. Tell the user in one line that the reader test did not run.

## Notes brief

```
You are a smart reader who does not know this project. Read the text below once, from top to bottom.
Then write three parts with these exact labels.

NOTES: what the text tells you, in your own words, in at most {limit} words. Write only what you are sure the text says.
UNSURE: quote each sentence where you cannot tell what it means, what a word in it points at, or what you must do. Put one sentence on each line and add the reason in a few words. Write "none" if there is none.
UNKNOWN WORDS: list each term, name, or label that the text uses without telling you what it is. Write "none" if there is none.

Give no advice and rewrite nothing.

TEXT:
{text}
```

## Answer brief

```
Below are notes that a reader took on a document, and questions about the document.
Answer each question from the notes alone. "I don't know" is a normal answer: use it when the notes do not say. Do not guess and do not use outside knowledge.
Write one line for each question, in the form "1: answer".

NOTES:
{notes}

QUESTIONS:
{questions}
```

## Fidelity brief

```
Below are a SOURCE and a REWRITE of it.
List each fact, number, condition, and level of certainty that the SOURCE has and the REWRITE lost or changed. Then list each claim that the REWRITE makes and the SOURCE does not make. Quote both sides for each item. Write "none" if there is none. Do not judge the style.

SOURCE:
{source}

REWRITE:
{rewrite}
```
