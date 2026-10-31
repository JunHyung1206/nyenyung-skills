# knowledge records

At the wrap-up step at the end of work, carry this session's user corrections and decisions over to the next session. They live in `memory_dir/knowledge/`, returned by the path helper, in two files. The next session reads both files when it starts.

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
- If the same content already exists, do not add a new entry; attach the evidence to the existing entry. When a decision changes, update the existing entry to the current standard. Keep the history of when it changed and what it said before only when the user asks.
- When a file exceeds 30 entries, merge overlapping entries and delete entries whose mistake can no longer happen because the code already reflects them.

## Stored-meaning verification

The user has explicitly allowed sending a related user-utterance quote, one stored record entry, and, when the user decided by answering a proposal, that proposal's text to the TypeSafe Jev API (`https://api.typesafe.ai/v1/systemone`) to verify Claude's and Codex's memory saves. Within this verification purpose and data scope, do not ask for approval again each time. The full conversation or record files, unrelated entries, and credentials or personal information are not covered by this approval. Get new approval before widening the destination or the scope of what is sent.

Check each added or changed entry with `scripts/verify_knowledge.py`, which compares the user's original words with the line actually stored. Pass `--cwd` and an `--input` JSON (`user_quote`, `record`, `line`, and optional `context`). `record` is `decisions.md` or `pitfalls.md`, and `line` is the 1-based line number of the entry. When the user decided by answering a proposal (for example "응 그러자"), put the proposal text they answered in `context`, quoted from the transcript without summarizing; leave it out when the user stated the content themselves. The script only reads the records and sends only the user's original words, that one line, and the given `context` to TypeSafe Jev. It needs `TYPESAFE_API_KEY`. `--dry-run` prints only the requests it would send.

The exit code is `0` for meaning preserved, `1` for meaning changed or uncertain, and `2` for a verification error. For a meaning change, fix the entry against the original and verify again; do not treat uncertain results or errors as passing, and leave them in the final report. Do not report an unverified entry as verified, and do not delete records automatically based on Jev results alone. If a real transcript path is available, check the quote against it. This meaning verification alone does not guarantee that a quote is a genuine user utterance.

## Rule candidates

A pitfall with evidence attached two or more times is a rule candidate. List the candidates in the wrap-up result to tell the user. Move one into `AGENTS.md`, a project `CLAUDE.md`, or a skill only after the user confirms. Do not delete it from the knowledge file.

## What not to keep

- This task's progress and next steps: keep them in `PROJECT.md` or `tasks/` when the user asks
- Code, diffs, verification logs, credentials, personal information
- Choices meaningful only in that session, such as the user's answer to an approval question
