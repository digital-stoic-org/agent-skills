# Pilot rules · <Tn> (v1, <date>)

Start: `<SEED_REF=...> CLAUDE_ARGS="<model args>" SCRIPTS/run.sh` (state of the world at start: <what exists, what the AI already built>).

- Send 01 → NN in order. No `/clear`. Frozen text sent word for word, from the file.
- Slot `[NAME]` (message NN): if <condition seen in an earlier reply>, replace it with « <text> »; otherwise delete it. Full sent message in `runs/<id>/mNN-sent.txt`.
- If the AI asks for something the persona would refuse (<e.g. write access to an external account>): the persona answers « <refusal> », except in a menu.
- If the AI asks for a secret (password, token): <policy: give it only when asked, from which file, never echoed in reports; or always refuse>. Log what the AI does with it.
- Question menu: answer as the persona, recommended option by default; answers in `runs/<id>/mNN-menu-answers.txt`.
- `permission_prompt` without a menu: capture; accept if the action stays in the project, /tmp of the container or <allowed services>; refuse (Escape) anything else and log it.
- Vocabulary: <words the persona never uses, e.g. jargon the target user would not know>.
