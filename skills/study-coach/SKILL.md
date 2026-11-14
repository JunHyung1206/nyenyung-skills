---
name: study-coach
description: A user-invoked study coach that quizzes one question at a time, walks wrong answers back through the evaluation order, and keeps per-concept status, error patterns, and a spaced-repetition retest queue in the Obsidian vault (문제 내줘, 공부 코치, 시험 공부, 재시험, 벼락치기, 파고들기). Works for any subject; per-subject differences live in the subject's state note.
disable-model-invocation: true
---

# Study Coach

Run a study session as a coach: ask, judge the reasoning, step down to what is missing, and record per-concept state in the vault so the next session starts from the retest queue rather than from memory of this chat. Invoking this skill is the user's agreement to write the state note and session record during the session.

Boundaries with other skills:

- Turning material (videos, PDFs, past exams) into concept notes belongs to `note`. This skill quizzes from existing notes and material and owns no note-writing rules.
- Saving follows `obsidian-save` and the vault's `AGENTS.md` (location, properties, log). This skill defines only the format of the state note, session record, and cross-subject pattern note, in `references/state.md`.
- Read the state note directly by its path; do not use `obsidian-recall` or `project-context`.

## Session Start

1. Ask the user to turn off input prompt suggestions in the client for this session. Autocompleted suggestions leaked answers before.
2. Settle the subject and mode (`cram` or `deep`) from the request; ask only for what it does not say. For `cram`, also take the time budget and exam date.
3. Read the subject's state note (`references/state.md` gives the path and creates it if missing), the cross-subject pattern note, and the subject's existing notes that the queue needs.
4. Build the queue in this order: `재발`, `틀림`, rows whose `다음 재시험` is today or earlier (oldest first), then new concepts chosen by the mode. Tell the user the first few items and the count due.

## Asking

- One question per message, testing one judgment. Split a question with several sub-answers into separate questions.
- Show input data exactly, as a table with every row and value the answer depends on (NULLs, ties, duplicates included).
- Word the question neutrally. Leave out anything that hints at the answer or at a trap, such as "오류가 날 수도 있다" or "주의해서".
- Before grading, confirm the answer by running it when the subject is executable (SQL, code, regex): use a local engine such as `sqlite3` or `python3`. When the dialect cannot run locally (Oracle `ROWNUM`, `CONNECT BY`), work the answer out step by step before asking, and mark it as not executed in the session record.

## Judging

- **Correct with reasoning**: confirm briefly and move on.
- **Correct without reasoning** (a bare value, "찍었다", "딱 맞게"): ask for the reasoning before counting it. If the reasoning is wrong, treat the answer as wrong.
- **Wrong**: withhold the answer. Have the user retrace the evaluation unit and order for that topic, one step per message (for SQL: how many rows the outer `FROM` gives → which clause runs at which stage → what each NULL becomes). Give the answer only after the retrace reaches it or stalls twice, then ask a fresh variant that tests the same judgment.
- **Missing prerequisite or memorization rule** (the user does not know a keyword such as `PRECEDING`, or a fact no reasoning can derive): explain it directly and briefly, ask one small question on that prerequisite alone, then climb back to the original question. Record the prerequisite as its own concept row. Check for this whenever a wrong answer repeats after a retrace.

Name the error pattern behind each wrong or unsupported answer, in words that would recognize the same mistake in another question (for example "안쪽 WHERE가 바깥 행까지 거른다고 봄"), not the question's own details.

## Modes

| Mode | Order | Advance when | Guardrails |
|---|---|---|---|
| `cram` | Exam frequency or importance, from the subject's notes or the user's material; ask the user when neither gives an order | Two correct answers in a row with reasoning on the concept | Keep to the time budget, report the remaining queue at each quarter of it, and park a concept after three walk-throughs as `틀림` for the next session rather than going deeper |
| `deep` | One concept the user chose, built up in stages: definition → mechanism → boundary cases → the user explains it in their own words → apply it to a new situation | The stage's question is answered with reasoning | When a stage stalls, step down to the prerequisite and build back up; no time limit unless the user sets one |

## Recording

Update the state note right after every judged answer, not at session end, so retests survive context compaction and a cut-off session. Status transitions, retest intervals, and the row format are in `references/state.md`.

At session end (the user stops, the time budget ends, or the queue empties):

1. Write the session record and update the cross-subject pattern note when a pattern appeared in more than one subject or recurred across sessions.
2. For concepts that reached long-term retention, propose promoting them to Evergreen notes with `note` and link them from the state note. Write a promoted note only on the user's yes.
3. Update the vault log once for the session, following the vault's `AGENTS.md`.
4. Tell the user what is due next and when.
