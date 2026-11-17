---
name: task-framing
description: Frame an implementation or investigation task before work and report it afterward. Use at the start of any non-trivial code change, bug fix, or design task (작업 시작 정리, 목표 먼저 말하기, 최종 보고 형식), and when about to ask the user a "which approach" question that running something could answer (프로토타입으로 결정). Skip fully specified one-line edits and pure Q&A.
---

# Task Framing

Three habits, no subagents. They add a few sentences of output, not extra agent runs.

## 1. Open with goal, problem, smallest change

Before the first edit, say in your own words, without waiting for confirmation:

- **Goal.** What the user wants to be true afterward.
- **Problem.** What is wrong or missing today.
- **Smallest change.** The least that meets the goal, if the task ships a change.

If what you find rules out the change the user asked for, show that evidence and stop instead of building it anyway. Restate the goal in any subagent brief you write.

## 2. Settle observable forks by running them

Before asking "which approach" or "what should this do", classify the question.

- **A fact you can observe** (behavior, timing, output, query plan, layout, whether a test separates two designs): do not ask. Write a throwaway experiment, run it, and let the result decide.
- **A product or preference call no experiment settles**: ask, following the ask-only-when-it-matters rule in AGENTS.md.

Experiment rules:

- State the one decision it exists to make. No decision, no experiment.
- Put it in the scratchpad or another throwaway directory, outside production source. No abstractions, no tests. Speed over polish.
- Comparing alternatives: run them side by side on the same input.
- The observation is the evidence. Print the output or timing and read it.
- Report the variants, what you observed, a recommendation, and the path. Say plainly that the experiment is throwaway. Then build the real change through the normal flow.

## 3. Final report shape

Open with the goal restated in one sentence, then only the sections that have content:

1. **Impact.** Who is affected and what changes for them, then what the next maintainer inherits.
2. **Result.** What changed, by behavior first and files second.
3. **Verification.** What you ran and saw. State what is still unverified.
4. **Decisions and assumptions.** Each consequential choice with its reason, including forks settled by an experiment.
5. **Open items.** Follow-ups and anything you did not act on.

When the report mixes checked claims with inferred or guessed ones, mark each inferred or guessed claim as such in the same sentence; checked claims need no label. Never hand the user a check you could have run. Keep it short: a small change gets a few lines, not five headed sections.
