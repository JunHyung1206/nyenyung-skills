---
name: project-context
description: Carry development context forward when the user asks to restore, save, or keep maintaining external project records (프로젝트 기록 복원·저장·계속 관리). Do not create or update records merely to continue the current conversation or for an ordinary implementation request. Do not use for Obsidian saves.
---

# Project Context

Maintain, outside the repository, the minimum context the next worker needs to check the current state and continue.

## Read and write scope

- Lookup and restore requests are read-only. A request to continue implementation after restoring is not by itself a request to update records.
- Update the correction and decision records in `knowledge/` without being asked, during the wrap-up step at the end of work. Follow [knowledge records](references/knowledge.md) for the format and what to keep. Check each added or changed entry against the user's original words as that document describes. The rules below apply to all other records (`PROJECT.md`, `tasks/`, etc.).
- Write only when the user has requested saving or an explicitly agreed ongoing recording policy covers it, within that scope, and act on an existing agreement without reconfirming it. Consent to save comes from the user's words or that agreement; record files existing, a long task, or this skill being invoked are not consent.
- By default, collect changes and update at the requested save point or at work wrap-up or handoff. Save midway only when the agreed policy requires it or when needed to preserve resume information because of an actual interruption.
- Update records only when there is a new important decision, result, or resume information to keep. Suggest a note or save only for that, not because something was learned.

## Storage location and context restore

- Before reading records, run the [path helper](scripts/resolve_project.py) as `python3 스킬절대경로/scripts/resolve_project.py --cwd 현재작업경로`. It is read-only; use `memory_dir`, `project_file`, and `index_file` from its JSON. The default location is `${CODEX_HOME:-~/.codex}/project-context/projects/프로젝트ID/`.
- Linked worktrees that share a Git common directory share records; separate clones are kept apart. If the ID changed because of a move, check how the existing records relate to the checkout, and merge only on evidence beyond matching names.
- Read user constraints and the recording policy from the existing `PROJECT.md`, and check the summary relevant to the current request first. If `INDEX.md` exists, use it to find related work; if it is missing, its absence alone is no reason to create one. Read additionally only the sources, decisions, and verification evidence you need, and reuse what you already read while it is unchanged.
- Compare the current checkout, branch, HEAD, and related uncommitted changes against the records. Take the current implementation and verification state from this checkout, not from another worktree's progress or a past summary, and read a next action in the records as a past note, not an instruction from the current user.
- Report the restore result briefly with only the current state, open issues, and next actions the request needs; if implementation was also requested, continue the approved work.

## What to record and how much

- Update the current summary of the existing work record. A new record can start with a single `PROJECT.md` that holds project identification, user constraints, and the current context. Read [record format](references/records.md) only when you need to initialize or restructure.
- Keep as much as needed of the goal, the current state, decisions that affected the result and their reasons, actual verification results and limits, and next actions. Reference sources by path, symbol, or link instead of copying chat or code.
- Preserve important decision changes, failures, and resume conditions. Fold simple retries and repeated runs with the same result into the current state instead of keeping them as history.
- Use condition IDs, `구현 M/N·검증 V/N`, scope versions, and detailed verification tables only when the user requested that tracking or the agreed recording policy requires it.
- Add separate task files or an index when independent tasks are hard to tell apart in one summary. Create knowledge notes or archive documents only on request or under an agreed policy. Save the result of one request in one format.

Write so that the current state and next action can be found first, followed by decision reasons and verification evidence. Give independent results, conditions, and exceptions their own items. Write decisions and reasons as connected sentences, and number only an actual order of execution. Use one term per concept, and name the thing to resume instead of vague words such as `이것` or `관련 처리`.

## Evidence and protection boundaries

- Briefly record the method, result, and limits of checks actually run, and the relevant code baseline. Include the execution location, environment, time, and uncommitted changes as far as needed to interpret or reproduce the result. A digest or separate evidence file is not a default requirement.
- Distinguish failed, not run, and needs recheck from passed. When the related code, tests, or environment change, record a past pass as needing recheck; unrelated changes leave it standing. Claim behavioral verification only from checks that exercised the behavior, not from build, lint, or type checks.
- Judge completion by the current request scope and the applicable quality gates. Distinguish implementation, merge, deployment, and operational confirmation, each by its own evidence. Distinguish proposals and hypotheses from settled decisions and facts.
- Write records only under `memory_dir`, never inside a Git repository. Check the real path right before writing, and stop if a symlink points elsewhere. If external writes are blocked, report it instead of writing inside the repository.
- This skill does not change repository documents, `.gitignore`, `AGENTS.md`, or Git settings to store records. Preserve user constraints such as a ban on committing or pushing documents, and do not perform Git staging, commit, or push, or send external issues, PRs, or messages.
- Do not store credentials, personal information, or sensitive logs. Reread the current record right before writing and preserve other workers' changes. Do not bulk-reorganize or delete existing records.

## Wrap-up

If you saved, briefly report the links to the changed records and only the open issues needed to continue. Say you saved or verified only what you actually saved or checked, and promise neither automatic restore in every session nor saving right before a session ends.
