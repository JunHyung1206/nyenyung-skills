# External record format

Use this only when saving records was requested or within the scope of an agreed ongoing recording. The default is updating the short current summary of an existing record. The following is an example for choosing what is needed, not a form whose every field must be filled.

## Minimal file

A new project can start with a single `memory_dir/PROJECT.md`, returned by the path helper. Keep project identification, user constraints, and the context needed for the next task together.

```markdown
# {프로젝트 이름}

- 프로젝트 ID: {project_id}
- Git 공통 경로: {git_common_dir}
- 확인한 checkout: {repo_root}
- 기록 위치: {memory_dir}

## 사용자 제약

- {사용자가 명시한 저장·공유 제약과 기록 정책, 출처}

## 현재 맥락

{사용자가 얻으려는 결과와 현재 도달한 상태를 짧은 문단으로 설명한다.}

다음 작업: {먼저 볼 파일·심볼과 구체적인 행동 또는 필요한 입력}

{결과를 바꾼 결정과 확인된 이유를 연결해 쓴다. 재개에 필요하지 않으면 생략한다.}

- 확인한 동작: {실제 검사 방법과 결과, 해석에 필요한 코드 기준}
- 확인하지 못한 부분: {미실행·실패·검증 한계 중 해당하는 내용, 없으면 생략}

## 필요한 원본

- {확인한 경로·심볼·링크} — {참조할 이유}
```

If the project's purpose or source map can already be checked elsewhere, link to it instead of copying it. Update the current summary with the latest results, but do not delete important decision changes or the failure evidence needed to resume. Do not keep adding repeated runs of the same work as separate entries.

Do not invent content to fill the number or layout of items in the example. Split checks or next actions that are independent of each other, and number only actions that must be performed in order. Do not turn even the paragraphs that explain reasons into lists or tables.

## When splitting files

- If an existing `tasks/작업ID.md` covers the work, update that file. Do not create a new logical task merely because the branch changed.
- Split into per-task files only when independent tasks are hard to tell apart in one summary. Use an identifiable name, such as `issue-번호-주제.md` when there is a confirmed issue or `주제.md` otherwise, and check for name collisions.
- Add `INDEX.md` when work has become hard to find, and keep only topic, status, and link in it. Do not copy the current summary or verification details into the index.
- `pitfalls.md` and `decisions.md` in `knowledge/` are managed by the wrap-up step ([knowledge records](knowledge.md)). Add other knowledge-organizing files and `archive/` only when requested or required by an agreed policy. Do not bulk-move or rewrite existing records to fit a new format.

Use relative Markdown links between external records. Write repository sources as paths and symbols based on the checked checkout. For links the user will open, use the checked absolute path.

## When detailed tracking is requested

If condition-by-condition tracking was agreed, manage completion condition IDs, implementation status, verification status, and evidence in one table. Do not repeat the same content in a status summary and in several tables.

- Use only settled required conditions as the denominator, and compute `구현 M/N, 검증 V/N`. When the scope changes, record the reason for the change. If the conditions are not settled, do not produce ratios.
- For verification, keep the actual command, result, and limits, plus the execution location, environment, and code baseline as far as needed to reproduce. Do not claim that HEAD identifies uncommitted code. Use a digest, diff, or separate evidence file only when there is an identification problem.
- When the related code or environment changes, preserve the earlier result but mark the current condition as needing recheck. Do not use expected output or a past "passed" summary as evidence of an actual run.
- `done` means the conditions of the current scope and the required quality gates are met. Use `active` for incomplete, `paused` for on hold by the user, and `blocked` for a stop that has an external dependency and a condition for unblocking. Do not confuse implementation, verification, deployment, and operational status.

Repository documents and existing plans are sources to reference. Do not write status into those files just because you are keeping personal records.
