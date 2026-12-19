---
name: harness-tuning
description: A user-invoked skill for trimming and fixing harness instructions such as AGENTS.md, CLAUDE.md, and skills (하네스 지침 다듬기). Find ineffective instructions, prohibitions, review criteria loaded during implementation, skills that start flows outside the request, and long clauses; propose replacement sentences; and decide whether to apply them from routing eval runs and from what real work shows.
disable-model-invocation: true
---

# Harness Instruction Tuning

Every line of instruction spends tokens on every turn and takes a share of the model's attention. This skill finds sentences in the target instructions that violate the five principles, proposes replacement sentences, and keeps only edits whose effect shows in routing eval runs or in real work. Judge effect by those results, not by discussion.

The targets are the files, skills, or diff the user specifies. If none are specified, look at `AGENTS.md`, `claude/CLAUDE.md`, and the `description` of `skills/*/SKILL.md`.

## Measure Procedures Before Sentences

Cost follows this order: how large the conversation context grows (every call re-reads all of it), then the procedures a sentence triggers (reviewer subagents, fault injection, hooks that block Stop, the distill step), then the sentences themselves. Measure in that order, and trim sentences last.

1. Run `python3 scripts/measure_procedures.py --since <YYYY-MM-DD>`. It reads local logs only and prints session length (context at first call, share of context tokens re-read above 200k and 300k, compactions and their size), control (calls per user message, interrupts, how many code-editing sessions ran each reviewer), main-session tokens, subagent runs and tokens by type, hook blocks by command, and skill reads in Claude and Codex, leaving out harness-maintenance sessions and eval runs. If most context tokens sit above 200k, fix session length (the auto-compact window, splitting work into sessions) before anything else.
2. For the most expensive procedures, have a subagent read their reports in those sessions and classify each finding: a real defect that was then fixed (wrong behavior, data, failure handling, or a missing test that let one through), a fix that changed no behavior, rejected or false, already known to the main agent before the report. Also list the problems the user corrected afterward that the procedure missed. The yield is the fixed real defects and the user corrections; the number of findings is not. Give it the question, not the answer you expect.
3. Decide per procedure by cost against yield, and show the user the numbers: delete one that never fires or catches nothing, shrink one whose yield is concentrated (cap counts, narrow the trigger), keep one that catches what the main agent missed.

Evals judge routing only (which skill or subagent a request starts), not response quality. Judge every other edit by the yield above in real work.

- Skills are shared with Codex. Treat a skill as a deletion candidate only when neither tool read it in the period, and say that a short period undercounts rarely used skills.
- User preferences and permissions (reply language, push approval, question format) are not compensation for model weaknesses; a better model does not retire them.

## Hand Judgments to Jev

When looking for where Jev (TypeSafe) can take over, list the judgments now left to Claude (classifying, matching, yes-or-no checks on text or state) that Jev could answer as typed questions, and propose them. Recommend trying a candidate even when the saving looks small or its effect is uncertain, then judge it by results in real work like any other edit.

## Five Principles

### 1. Delete ineffective instructions

An instruction for behavior the model already shows without it only spends tokens. Candidates are sentences stating general good habits and sentences repeated elsewhere. Delete them in one commit, observe real work, and restore only the lines whose absence led to a user correction.

### 2. Replace prohibitions with the desired behavior

"하지 마" brings that behavior to mind. When you find a prohibition, write the behavior to do instead. Example: "묻지 않는다" → "추정한 답을 적고 진행한다".

- Replace exclusion wording in a skill's `description` by stating more specifically the requests that skill handles. Keep a boundary only when there is a record of misfiring because the boundary actually overlaps with another skill, and write it with that other skill's name and what it handles.
- Keep the meaning of rules that block hard-to-reverse actions, such as the push prohibition. Where possible, write them as a behavior to follow, such as "완료한 Git 작업은 승인 전까지 로컬에 둔다".

### 3. Put coding standards in the review stage

The implementing agent carries the most context. Move quality standards that can be checked by looking at the implementation result (names, structure, test thoroughness, review perspectives) to a review stage separate from the implementer. What stays during implementation are the rules that decide what to do and when to stop: approval for remote changes, criteria for asking questions, scope of work, and scope of verification.

Move them to an existing review skill or review section. If none exists, propose one review skill. After moving, confirm that the implementation cases (`routine-implementation`, `shallow-module`, etc.) produce the same results.

### 4. Only the user invokes skills that start flows outside the request

When the model invokes on its own a skill that creates unrequested output (notes, record files) or starts a flow outside the request, unrequested work happens (the `evergreen-note` misfire). Make such skills user-invoked only.

A skill that chains stages within the requested work (`frontend`'s 만들기 → 검수 → 고치기) may be invoked by the model. Put its stages and transition conditions in a table in that skill's `SKILL.md`, and write a stop condition for repeated stages.

- Claude Code: `disable-model-invocation: true` in the `SKILL.md` frontmatter
- Codex: `policy: { allow_implicit_invocation: false }` in `agents/openai.yaml`

If another skill invokes that skill as a stage, write in the invoking skill's instructions to read that skill's file directly.

### 5. Shrink long clauses to key words

One word the model already knows can replace a long clause. Example: "an action that is difficult to reverse" → "one-way door", "버그를 먼저 재현한다" → "red가 되는 tight한 루프를 먼저 만든다". Use only terms the model knows precisely, and after the change confirm that behavior is the same: with the routing cases when the sentence decides which skill or subagent starts, otherwise in real work.

## Process

1. **Build the candidate table**: Find candidates for each principle in the target and show them in a table with location (file:line), principle number, current sentence, replacement sentence, and how it is judged (a routing case, or observation in real work). For principles 1 and 2, also count the prohibitions and exclusion phrases and note the scale.
2. **Routing edits**: For an edit to a skill `description` or to a sentence that decides which skill or subagent starts, pick the cases in `evals/cases.json` whose `skills` or `agents` check it, or add one with a request that should start it and one that should not. Write the expected result, then run before and after the edit with `python3 evals/run.py -c <케이스> -n 3` (`./link.sh --check` must pass first). Keep the edit only if the automatic routing verdicts did not get worse.
3. **Other edits**: Apply them in one commit and observe real work. Restore a line when its absence leads to a user correction, and judge procedures by the yield in Measure Procedures Before Sentences.
4. **Report**: Report separately the applied edits, the reverted edits with their run results or the correction that brought them back, and the edits still under observation.

Run and commit edits grouped by one principle at a time. If several principles change at once, you cannot tell what caused a change.
