---
name: workflow-improvement
description: Recommend or add reusable instructions, scripts, checks, or skills when repeated setup or verification friction, or recurring missed project rules, is observed, including when the user asks to stop a mistake they have pointed out before from happening again (같은 지적 반복, 다시는 안 그러게). Exclude one-off errors and fixes, routine completion, and learning-note suggestions.
---

# Workflow Improvement

Turn demonstrated recurring friction into a small, reviewable improvement. Complete the requested work first where possible. Loading this skill is not permission to create extra files or change configuration.

## Establish the need

Use evidence from the current task, available relevant project records, or the user's account of recurring work. Identify what was repeatedly rediscovered, missed, or executed incorrectly and the concrete cost. Several retries of the same failure in one attempt count as one incident. Task length, a new concept, or a generic opportunity to automate is insufficient.

Only when the user asks for evidence of repeated corrections or rule reminders from past Claude Code sessions, run `scripts/triage_turns.py --cwd <project> --sessions <n>`. For a project other than this harness, also pass that project's instruction files and the harness `AGENTS.md` and `claude/CLAUDE.md` with `--rules`, since any `--rules` replaces the defaults. It sends each user turn and the Claude reply before it from that project's transcripts to TypeSafe Jev, so first tell the user how many sessions will be sent and that conversation text leaves the machine, and wait for approval; `--dry-run` shows the requests without sending them. It needs `TYPESAFE_API_KEY`. Read the per-rule counts on stderr (`missed` means the user pointed out a broken rule, `restated` means the user repeated an existing rule) and the flagged turns on stdout, not the transcripts themselves. Treat an exit code of `1` as some turns unjudged, and report them as unverified.

Inspect the relevant existing documentation, commands, scripts, and skills before proposing anything. Do not scan unrelated projects or private history beyond that approved run, maintain a suggestion ledger, or create learning notes. If the issue was isolated, already addressed, or unlikely to recur, finish normally without a reusable-change suggestion. Respect a user's decision to defer or decline; revisit it only if new evidence materially changes the need.

## Choose the smallest useful change

For a recurring correction or missed rule, stop it at the strongest layer that can, in this order: structure that makes the mistake impossible to write (module boundaries, types); a mechanical check that fails on it (lint, hook, test); a rule in a project instruction file; a skill; a style note. Restating the rule in more words is not a fix. Use text only when the rule needs judgment that no check can encode; then place it where it is read and add an example of the failure. When structure or a check covers the rule, do not also restate the rule as an instruction; a pointer to where it is enforced is fine.

A proposed check names the actual past mistake it must catch. When you add the check, show that it fails on that mistake (the reverted change, the code from the transcript, or a minimal reproduction of it) and passes on the corrected code. If you could not run it, say so instead of reporting the mistake as prevented.

- Fix a defect or environment problem directly when that is the actual cause. Do not encode an avoidable bug, permission bypass, or skipped verification as a workflow.
- Update an existing project document for stable facts such as setup commands, constraints, or where a rule is enforced.
- Use a script for a repeatable mechanical operation that benefits from reliable execution.
- Use a skill for a recurring workflow that needs task-dependent judgment, non-obvious guidance, or coordinated tools and references. Generic advice the model already follows is insufficient.
- Keep project-specific knowledge with that project. Suggest personal or global guidance only when its cross-project scope is supported. Extend existing guidance before duplicating it.

If several forms could work, recommend the one that stops the demonstrated failure at the strongest applicable layer with the least upkeep. Do not offer a catalog of speculative improvements.

## Propose before adding scope

After the task result, offer only a high-value, evidence-backed improvement. Briefly show the recurring problem, the proposed destination, and the actual small edit or command. For a proposed skill, show its trigger, scope, and core workflow so the user can review a concrete proposal before being asked whether to apply it.

Ask for approval only when the reusable change adds work beyond the current authorization. A request to create or update it is already authorization; do not ask again. Necessary documentation and fixes already within the task remain part of completing that task. Do not interrupt ordinary work with an improvement interview or append a habitual "make this a skill?" offer.

Once approved, implement only the agreed change and verify the affected behavior or workflow. Preserve existing permission boundaries. If approval is absent, stop after the proposal without writing the suggested instructions, script, skill, report, or tracking record.
