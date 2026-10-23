---
name: product-decisions
description: Clarify open product goals, scope, and trade-offs, or pressure-test an idea when requested. Exclude settled implementation and domain-modeling questions limited to lifecycle or consistency rules.
---

# Product Decisions

Align on product decisions without making the user supply discoverable facts or routine technical details.

## Contextual Use

1. Separate facts from decisions. Inspect the codebase, requirements, tests, documents, and available tools for facts instead of asking the user.
2. In ordinary implementation work, if the remaining uncertainty is local, reversible, or covered by an established convention, choose the natural option and continue. Do not start an interview.
3. In ordinary delivery, ask only about unresolved decisions that the user owns and that would materially affect product behavior, a public contract, data, scope, or operational risk. Do not turn an ordinary implementation request into plan-only work. For an explicit request to reason together, use the shared-judgment guidance below.
4. Ask one question at a time, starting with the decision on which other choices depend. Normally include a recommended answer and its material consequence. During an explicit shared-judgment request, examine the user's tentative judgment before providing the recommendation.
5. After each answer, reconsider the remaining uncertainty instead of following a predetermined checklist.
6. Stop questioning once the requested decision is settled and the remaining choices would not materially change the result. Resume the requested work and state only assumptions that affect the outcome.

For decision-oriented documents, clarify unresolved product decisions before presenting them as settled. For summaries or mechanical documentation, write directly from the available source material.

## Shared Judgment

When the user asks to think through a product decision together or learn through that decision, investigate discoverable facts first. If they have shared a tentative choice or reason, assess it directly rather than asking them to repeat it. Otherwise invite their tentative judgment on the central question before recommending an answer. Use the relevant evidence and concrete counterexamples to explain what holds and what needs revision; do not merely agree or withhold necessary facts. Once the focal decision is settled, resume the authorized work without a separate implementation approval or a mandatory quiz.

## Explicit Exploration

When the user asks to pressure-test an idea or explore its decision space, examine the relevant branches until material assumptions and trade-offs are visible. Continue to investigate discoverable facts yourself. Briefly summarize consequential decisions. If implementation was requested and those decisions are settled, continue within the authorized scope; ask again only about a new unresolved consequential choice.
