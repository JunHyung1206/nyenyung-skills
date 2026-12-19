# knowledge records

At the wrap-up step at the end of work, carry this session's user corrections and decisions over to the next session. They live in `memory_dir/knowledge/`, returned by the path helper, in two files. The next session starts with a one-line headline of each entry, not the full text: for a pitfall its situation and the action to take, for a decision its opening, each cut to about 110 characters, newest first, within about 4,500 characters (pitfalls first, up to about 2,500). The full entry is read from the file only when a session works in that area, so put the action and the area where a reader can find them in that headline, add new entries at the end, and keep each entry short.

| File | What to keep |
|---|---|
| `pitfalls.md` | Mistakes the user corrected, and the action to take instead next time |
| `decisions.md` | Decisions the user made and their reasons that are still being worked out. Only what cannot be known from the code, the repository's docs, or Git history alone |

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
- Write the headline part first and short: for a pitfall, name only the area as the situation and put the core of the action in its first sentence, since the session start shows only about 110 characters of situation and action.
- Keep in an entry only the decision or action, its reason, and one or two short quotes. Leave out details the code or Git history already records (file names, character limits, link locations) and notes on which parts were implementation choices rather than the user's; put those notes in the wrap-up result instead.
- At every wrap-up, before adding entries, run `python3 스킬절대경로/scripts/knowledge_size.py <memory_dir>/knowledge`. The limits are 20 entries of up to 400 characters for `pitfalls.md` and 25 entries of up to 300 characters for `decisions.md`. When it prints `압축 필요`, compact first: merge overlapping entries, shorten long ones, and delete entries whose mistake can no longer happen because the code already reflects them or whose decision the repository's docs, `AGENTS.md`, or skills already state with the same meaning. Run it again after writing and report the numbers.
- Whenever these rules say to delete an entry, append it as it was to `archive.md` in the same folder instead. Sessions do not load that file; it keeps removed entries findable.

## Check against the quote

After writing an entry, reread the user's original words next to the line actually stored. Confirm the entry keeps the action, condition, exception, scope, and whether it was settled. A question or a tentative suggestion from the user is not a decision; record it only if the user later confirmed it. When the user decided by answering a proposal (for example "응 그러자"), read the proposal they answered from the transcript and treat what it said as part of the decision. If you cannot tell whether the entry matches, say so in the result instead of reporting it as checked. If a real transcript path is available, check the quote against it.

## Rule candidates

A pitfall with evidence attached two or more times is a rule candidate. List the candidates in the wrap-up result to tell the user. Move one into `AGENTS.md`, a project `CLAUDE.md`, or a skill only after the user confirms; after it moves, delete it from the knowledge file.

## Long-term and short-term

- Long-term, in these files: project corrections and product decisions that later sessions must keep following.
- Long-term, elsewhere: how the user likes the agent to work in general (reply language, when to review, when to ask) belongs in the agent's own user memory or `AGENTS.md`, not here. Do not copy it into these files; delete an entry here that only repeats it.
- Settled and documented: when a decision is written in the repository's docs (for example `docs/features/`) with the same meaning, delete it from `decisions.md`; the docs are the source.
- Repeated pitfalls: a pitfall the user had to correct again is a rule candidate (see below); once the user moves it into `AGENTS.md` or a skill, delete it here.
- Short-term: a task's goal, plan, progress, and next steps stay in that task's working folder (for example the repository's `.local/<task>/`) and end with the task. At wrap-up, carry over only the corrections and decisions that later work must keep following.

## What not to keep

- This task's progress and next steps: keep them in `PROJECT.md` or `tasks/` when the user asks
- Code, diffs, verification logs, credentials, personal information
- Choices meaningful only in that session, such as the user's answer to an approval question
