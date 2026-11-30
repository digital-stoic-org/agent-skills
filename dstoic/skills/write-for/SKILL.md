---
name: write-for
description: Write a human deliverable for a named reader, then check it twice. Loads the reader card, writes in plain spoken French without internal ids or session jargon, greps leftover ids by script, then has a fresh sub-agent read it cold as that reader. Use when writing or rewriting prose a person other than Mat reads (participant, buyer, client, CEO). Triggers include "write-for", "écris pour", "rédige pour le participant", "phrasé robotique", "trop jargon".
argument-hint: "<reader> [path of the deliverable or section]"
allowed-tools: [Read, Write, Edit, Bash, Agent]
model: opus
user-invocable: true
---

# write-for

Root cause this skill fixes: the writer reads its own session vocabulary as clear (ids like O2.3, I24; coined terms like "signal rouge", "décision tracée"). Rules alone do not catch it. Hence three gates: reader card before writing, id grep after, cold read by a context-free sub-agent.

## 0. Reader card

- Card file = `<project>/reference/lecteurs.md`, one `## <reader>` section per reader. `<project>` = nearest ancestor of the deliverable holding `reference/lecteurs.md`.
- Deliverable frontmatter may name its readers: `lecteurs: [participant, acheteur]`. Argument wins over frontmatter.
- Card fields: `qui`, `sait`, `ignore` (terms they do not know), `cherche`, `registre`, optional `garder` (canonical terms kept as is), optional `voix` (path of a project tone guide).
- Card missing → ask Mat the fields in plain text, one message, then wait. Never invent a reader. Write the card only after his answer.
- Several readers → write for the main one (first listed), cold-read once per reader.
- `voix` set → read that tone guide; its rules win over section 1 on conflict.

## 1. Write

- Write from the reader's chair: what they will be able to do, in situations they live. Not from the session's chair.
- Zero internal id in the text (objective, idea, task, checkpoint, option ids). Name the concept or the practice instead. Ids stay in conversation with Mat, always with a description.
- Every `ignore` term and every term coined during the session: drop it, or explain it in everyday words on first use. `garder` terms stay verbatim.
- Everyday verbs, concrete negation when it helps ("rien ne part en ligne sans…"), one idea per sentence, sentence ≤ 25 words as a signal.
- Conjugated verb over noun telegram. No stacked infinitives ("faire X, lire Y et décider Z"). No telegraphic semicolon.
- No familiar connector at sentence start ("Et…", "Pas pour…"). Name the referent, never a vague "ça" / "tout ça". English term once at most, never FR+EN doublet. "on" ≤ 3 in a row.
- LLM tics: rhythm 1-2-3 in a loop, compulsive italics (≤ 1 per section), slogan apposition ("X ment, Y rassure"), closing aphorism, em dash ≤ 1 per paragraph. Same image ≤ 2 times.
- Read each sentence aloud as the reader. Smooth pitch or analyst voice → rewrite.

## 2. Id grep (code, not judgment)

Run on the written file or section; scope with sed when only a section changed:

```bash
/usr/bin/grep -nE '\b([A-Z][0-9]+(\.[0-9]+)?|c[0-9]{2,3})\b' "$FILE"
```

Each hit: id → rewrite, or legitimate (`garder`, session number like S1 when the card says the reader knows it) → keep and list it. Fix before step 3.

## 3. Cold read (fresh sub-agent)

Agent call, `model: "sonnet"`, one per reader. The prompt holds ONLY the reader card and the text, pasted verbatim, nothing from the session:

```
You are this reader: <card>. Read the text below as them. Do not use any knowledge beyond the card.
1. List the 5 questions this reader would ask after reading. Answer each from the text only; mark "pas de réponse dans le texte" when it fails.
2. Flag every sentence that has a term this reader would not understand, sounds robotic or like an analyst, stacks verbs, or stays abstract without a concrete situation.
3. For each flag: the sentence verbatim, the problem in one line, rewrite A (closest to the original), rewrite B (most concrete, everyday verbs).
Return a markdown table: phrase | problème | A | B, then the 5 questions. French. No preamble.
<text>
```

## 4. Hand to Mat

- Show the flag table with the line numbers, plus unanswered reader questions.
- Do not recommend between A and B: Mat's taste differs from the writer's, he decides. Apply only what he picks.
- Nothing flagged → say so in one line.
