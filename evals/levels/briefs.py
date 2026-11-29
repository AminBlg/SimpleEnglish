"""The briefs of the ultra level. references/level-ultra.md quotes the same text, and run_reader_test.py imports it."""
NOTES = """You are a smart reader who does not know this project. Read the text below once, from top to bottom.
Then write three parts with these exact labels.

NOTES: what the text tells you, in your own words, in at most {limit} words. Write only what you are sure the text says.
UNSURE: quote each sentence where you cannot tell what it means, what a word in it points at, or what you must do. Put one sentence on each line and add the reason in a few words. Write "none" if there is none.
UNKNOWN WORDS: list each term, name, or label that the text uses without telling you what it is. Write "none" if there is none.

Give no advice and rewrite nothing.

TEXT:
{text}"""
ANSWER = """Below are notes that a reader took on a document, and questions about the document.
Answer each question from the notes alone. "I don't know" is a normal answer: use it when the notes do not say. Do not guess and do not use outside knowledge.
Write one line for each question, in the form "1: answer".

NOTES:
{notes}

QUESTIONS:
{questions}"""
FIDELITY = """Below are a SOURCE and a REWRITE of it.
List each fact, number, condition, and level of certainty that the SOURCE has and the REWRITE lost or changed. Then list each claim that the REWRITE makes and the SOURCE does not make. Quote both sides for each item. Write "none" if there is none. Do not judge the style.

SOURCE:
{source}

REWRITE:
{rewrite}"""
