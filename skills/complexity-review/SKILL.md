---
name: complexity-review
description: Review or simplify code when asked about over-engineering, unnecessary classes, or hard-to-follow structure, including 과설계 검토 and 구조 단순화. Exclude routine implementation and general correctness reviews.
---

# Complexity Review

Reduce the cost of understanding and changing the requested code while preserving its required behavior. Follow the requested operation: report findings for a review; implement changes when the user requests refactoring or fixes.

## Scope and evidence

Start with the supplied diff, files, or behavior and trace the callers, tests, and rules that could change a recommendation. Inspect the whole repository only when the user requests a repository-wide complexity audit. Do not turn a broad request such as “review this code” into a complexity-only review.

For a PR, distinguish complexity introduced by the change from pre-existing structure. A new file, a single implementation, or a long method is a reason to inspect its role, not evidence that it should be removed.

Look for concrete costs: a behavior split across pass-through classes, ambiguous names, repeated representations without a useful distinction, speculative flexibility, or compressed code that hides the flow. Compare with an existing, simpler pattern where one fits.

## Make the recommendation

Identify the responsibility a class or abstraction actually owns. Keep boundaries that enforce invariants, transaction or failure isolation, compatibility, or a needed external dependency seam. Do not merge raw and normalized data merely because their fields match.

Prefer a local change that makes the affected behavior easier to follow. An internal helper may belong in a private method; a shared validator with meaningful state may deserve its own class. Do not replace one unnecessary abstraction with a new framework or generic abstraction.

A proposed simplification must preserve relevant input validation, authorization, failure handling, concurrency behavior, and tests. Check only the risks on the affected path. If behavioral equivalence is uncertain, explain that uncertainty instead of presenting removal as safe.

## Result

Lead each finding with the file and line, the observed structure, its concrete cost, and the smallest useful improvement. Distinguish correctness problems from maintainability improvements and preferences. Include an important boundary to retain when a superficially similar simplification would break it.

Use as much explanation as the recommendation needs; do not force one-line findings, a finding count, or a line-reduction score. If there are no supported findings, say so within the inspected scope without implying a full correctness approval.

For requested fixes, use the project's existing checks to verify affected behavior and likely regressions. Report what was checked and what remains unverified. Keep the result in chat unless the user requests a saved report or an applicable repository instruction requires one.
