---
name: fault-injection
description: Run the faults that work-reviewer or code-reviewer proposed, and judge or plan fault-injection runs, including 결함 주입 실행, 결과 판정, 재검증 범위. Use when a review returns fault-injection proposals or when the user asks about fault-injection outcomes or scope.
---

# Fault Injection

Reviewers propose a fault only where reading the tests cannot tell whether they would catch a high-harm violation (`review-standards.md`, "깊은 테스트와 가짜 red"). This skill runs those proposals and judges the results. The main agent runs it; reviewers stay read-only.

## Choose what to run

- Merge both reviewers' proposals and run at most eight faults per task in total, across every step and review round, choosing those with the highest impact. Eight is a cap, not a target. Rerunning a fault after fixing its test gap does not count as another. Report the rest as unverified.
- For a multi-step goal, collect each step's proposals and run them together once after the last implementation step, before the final review.
- Reuse prior evidence unless the relevant implementation, tests, or dependent behavior changed.
- Before running, check that each fault is a plausible defect that changes the behavior the invariant protects, and drop changes that leave behavior the same.

## Run

1. Confirm each target test set passes once as the baseline.
2. Save a copy of each file before injecting.
3. Inject faults whose target tests do not overlap together in one run. Within a step, run only the affected tests; run the full suite once with the batch. Run it in the background, and do not edit code in that working tree until the faults are restored.
4. Restore each file from its saved copy, not with `git checkout`, which also discards uncommitted work, and confirm the tests pass again.
5. Rerun a fault alone when its targets overlap another fault's or the failure reasons mix.

## Judge each fault

| Result | Verdict |
|---|---|
| The intended assertion fails | Detection confirmed |
| Fails only through a domain guard or another exception | Not confirmed; check with a variant only the assertion would catch |
| Green with the fault exercised | Test gap |
| Compile, fixture, or environment error | Invalid attempt; correct the injection or setup and rerun, or report it as unverified |
| Not run, even with no static finding | Unverified |

Fix a test gap with a test of the behavior the invariant protects, at a public boundary, not one aimed only at that fault. Then rerun that fault.

## Report

For each fault, give the invariant, the test, and the verdict. Static review never substitutes for running a proposed fault.
