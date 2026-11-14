# Study State Format

Formats for the three files study-coach writes. Location, properties, and the log follow the vault's `AGENTS.md`; where a path below conflicts with it, follow the vault and tell the user which path you used.

## Locations

| File | Path in `~/Obsidian Vault` |
|---|---|
| Subject folder | The existing folder for the subject under `공부/` (for example `공부/SQLD`, `공부/자격증/정보처리기사`). If none exists, create `공부/<과목>` |
| State note | `<과목 폴더>/<과목> 학습 상태.md` |
| Session record | `<과목 폴더>/<과목> 세션 기록.md`, one `##` section per session, newest first |
| Cross-subject patterns | `공부/반복 사고 패턴.md` |

Create a missing file from the templates below. Use properties `맥락: 일반 학습` (or the folder's existing `맥락`) and `유형: 학습`, plus `생성일`/`수정일` per the vault rules.

## Statuses and Retest Intervals

`미학습 → 틀림 → 고침 → 안정`, and `재발` when a `고침` or `안정` concept is answered wrong again.

| Event | New status | `다음 재시험` |
|---|---|---|
| Wrong, or right but the reasoning is wrong | `틀림` (`재발` if it was `고침`/`안정`) | Later in this session, and tomorrow (+1일) |
| After the walk-through, a fresh variant answered with reasoning | `고침` | +1일 |
| Retest on a later day answered with reasoning | `안정` | Next step on the ladder: 1 → 3 → 7 → 21일 |
| The 21-day retest passed | `안정`, mark `장기` | `—`; propose promotion to an Evergreen note |
| Right without reasoning | Unchanged until the reasoning is checked | Unchanged |

- `안정` needs a pass on a different day from the one where it was fixed; same-session passes move a concept only up to `고침`.
- Measure the current step as `다음 재시험` minus `마지막 확인`. A `재발` restarts the ladder at 1일.
- If the state note has a `시험일` before the next retest, set the retest to the exam morning.

## State Note Template

```markdown
---
맥락: 일반 학습
유형: 학습
생성일: YYYY-MM-DD
---

# <과목> 학습 상태

시험일: YYYY-MM-DD (없으면 줄을 지운다)
범위와 출제 순서: [[<빈출·범위 노트>]]

## 개념 상태

| 개념 | 상태 | 오답 패턴 | 마지막 확인 | 다음 재시험 |
| --- | --- | --- | --- | --- |
| 스칼라 서브쿼리 0행 | 재발 | 0행을 0으로 봄 → 안쪽 쿼리 행 수부터 센다 | 2026-11-14 | 2026-11-15 |
| [[윈도우 함수 기본 프레임]] | 안정 · 장기 | RANGE 동점 포함을 놓침 | 2026-12-05 | — |

## 오답 패턴

과목 안에서 여러 개념에 걸쳐 반복된 판단 실수를 묶는다. 각 패턴에는 다음에 쓸 판단 순서를 한 줄로 둔다.

- **행 단위 평가를 전체 판단으로 뭉뚱그림**: 행 수 → 평가 단계 → NULL 순서로 따라간다. 관련 개념: …
```

- One row per concept, including prerequisites found during the session. A promoted concept's cell links its Evergreen note.
- `오답 패턴` holds the latest pattern and the judgment order that fixed it, not a question-by-question history; that goes in the session record.

## Session Record Template

Newest session on top. This is the user's own record, so dates are kept.

```markdown
## YYYY-MM-DD · cram 40분 (또는 deep: <개념>)

- 푼 것: ✅ 6 · △ 2 · ❌ 3 — 개념별 한 줄씩
  - ❌ CUBE 행 수: (DEPT), (JOB)만 나열 → 모든 부분집합 2^n. 실행 확인 안 함(Oracle 문법)
- 나온 패턴: 0행·NULL 결과 재발, 처음 보는 키워드(`PRECEDING`)로 막힘 → 선수 개념으로 내려감
- 다음에 할 것: 재시험 큐 — 스칼라 서브쿼리 0행(내일), CUBE(내일), ROWS frame(3일 뒤)
```

## Cross-Subject Pattern Note

`공부/반복 사고 패턴.md` collects thinking mistakes that do not depend on the subject, so the next subject's session reads them at start and watches for them.

```markdown
## 행 단위 평가를 전체 판단으로 뭉뚱그림

- 증상: 결과 행 수나 집계 범위를 행·그룹마다 따지지 않고 한 번에 답한다
- 판단 순서: 평가 단위(행·그룹·전체)를 먼저 정한다 → 단위마다 따라간다
- 나온 곳: [[SQLD 학습 상태]] (스칼라 서브쿼리, GROUP BY 집계)
```

## Promotion and Log

- Promote a `안정 · 장기` concept by writing the note with `note` and saving it with `obsidian-save` in the subject folder, then replace the row's concept cell with a `[[link]]`. Write the note only after the user agrees.
- Update the vault log once per session with the session record as the note and a one-line summary; the same date and note replace the summary.
