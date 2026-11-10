# knowledge records

At the wrap-up step at the end of work, carry this session's user corrections and decisions over to the next session. They live in `memory_dir/knowledge/`, returned by the path helper, in two files. The next session starts with about 9,000 characters of them: the newest whole entries of `pitfalls.md` first (up to about 6,000 characters), then the newest entries of `decisions.md` in the room left. Entries beyond that stay in the file and are read only when a session looks them up, so add new entries at the end and keep `pitfalls.md` inside its share.

| File | What to keep |
|---|---|
| `pitfalls.md` | Mistakes the user corrected, and the action to take instead next time |
| `decisions.md` | Decisions the user made and their reasons. Only what cannot be known from the code or Git history alone |

## Format

```markdown
# Pitfalls

- 상황: 예약 취소 구현 · 실수: schema.sql DEFAULT에 status 초기값을 맡김 → 할 일: INSERT 파라미터에 status를 직접 넣는다 (교정: "생성이 NOT NULL로 깨져")
```

```markdown
# Decisions

- 예약 시간은 UTC로 저장하고 화면에서만 KST로 바꾼다 · 이유: 해외 지점 확장 예정 (사용자 결정)
```

- One entry is one line. Do not state a date, and end with an action the next session can follow as is.
- Quote the user's words briefly as the evidence for a correction. Do not keep guessed causes or general good habits.
- If the same content already exists, do not add a new entry; attach the evidence to the existing entry and move that entry to the end of the file, so a correction the user had to repeat is among the entries the next session loads. When a decision changes, update the existing entry to the current standard and move it to the end the same way. Keep the history of when it changed and what it said before only when the user asks.
- Keep an entry short enough to act on: when attached evidence makes it long, keep the one or two quotes that fix its meaning and drop the rest.
- When `pitfalls.md` exceeds 6,000 characters or a file exceeds 30 entries, merge overlapping entries and delete entries whose mistake can no longer happen because the code already reflects them, before adding new ones.

## Check against the quote

After writing an entry, reread the user's original words next to the line actually stored. Confirm the entry keeps the action, condition, exception, scope, and whether it was settled. A question or a tentative suggestion from the user is not a decision; record it only if the user later confirmed it. When the user decided by answering a proposal (for example "응 그러자"), read the proposal they answered from the transcript and treat what it said as part of the decision. If you cannot tell whether the entry matches, say so in the result instead of reporting it as checked. If a real transcript path is available, check the quote against it.

## Rule candidates

A pitfall with evidence attached two or more times is a rule candidate. List the candidates in the wrap-up result to tell the user. Move one into `AGENTS.md`, a project `CLAUDE.md`, or a skill only after the user confirms. Do not delete it from the knowledge file.

## What not to keep

- This task's progress and next steps: keep them in `PROJECT.md` or `tasks/` when the user asks
- Code, diffs, verification logs, credentials, personal information
- Choices meaningful only in that session, such as the user's answer to an approval question
