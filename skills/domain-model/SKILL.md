---
name: domain-model
description: Model domain changes that add or alter entity states or lifecycle transitions, including 상태 전이, 취소, 삭제 대신 상태 보존, even when the request already states the change. Also design rules that turn data another system owns into domain records (원천 데이터 매칭·연결 규칙, 정규화, 기준 원천 정하기, 행 분할·병합), and resolve unclear business rules or transaction ownership. Exclude changes that leave states and rules as they are, such as adding a query filter, and UI-only work.
---

# Domain Model

Turn product intent into the smallest domain model that makes the affected behavior precise and implementable. Treat modeling as part of delivery, not as a separate ceremony.

## Start From Evidence

Start with the request and the code or tests that own the disputed rule. Consult requirements, public contracts, persistence, or domain documentation when they could change that decision. Distinguish:

- behavior the product already guarantees;
- behavior the request intends to change;
- assumptions not established by evidence.

Use the repository's established language where it is coherent. Surface contradictions between prose, tests, code, and data rather than silently choosing one.

## When the Model Comes From Source Data

When records come from data another system owns (public APIs, partner feeds, documents), that data decides whether a matching, merging, or normalization rule holds; the code only shows what was assumed about it.

- Measure each candidate rule, including one the user proposes, on real records before it goes into a design: all of them when small, otherwise a sample that covers every source and the cases already known to be hard. Show matched, wrongly matched, ambiguous, and unmatched counts per rule, with a real example for each failing kind.
- Give every kind of record the chosen rule leaves behind a destination before building screens for it: the model absorbs it (a better rule or a new concept), an operator resolves it (what they see, why it appeared, and which action ends it), or it is left unlinked and reported. "Manual review" without the operator's action is not a destination.
- When new data breaks a settled rule, add those records to the sample and measure again before patching the rule or the screen. Patching cases one at a time on the screen is the failure this prevents: a matching rule was adopted from a few examples, real connections then failed in many shapes, and admin screens absorbed each failure until the model had to be redesigned.

## Model the Affected Slice

Begin with one concrete scenario in domain language: who intends to do what, to which concept, under what conditions, and what fact becomes true afterward. Model only what is needed to explain that scenario and its material failure paths.

Identify as relevant:

- canonical terms, with rejected aliases where ambiguity would leak into code;
- entities whose identity and lifecycle matter;
- value objects whose validity can be enforced at construction;
- state transitions, including forbidden transitions;
- invariants and the single place responsible for enforcing each one;
- aggregate or transaction boundaries required for immediate consistency;
- ownership boundaries and contracts for behavior that crosses them;
- domain events only when another part of the product reacts to a fact that has occurred.

An aggregate is a consistency boundary, not a convenient object graph. A bounded context is a language and ownership boundary, not a synonym for a package or service. A database table, API DTO, or framework class is not automatically a domain concept.

## Pressure-Test the Model

Use a few concrete counterexamples that could invalidate the proposed rules. Choose only those relevant to the affected path, such as duplicate delivery, concurrent commands, retries, out-of-order events, cancellation, partial failure, authorization, or historical changes.

For mutations whose rules or consistency are affected, resolve the relevant questions:

- which authority decides whether it is allowed;
- what must be true before and after it;
- what is atomic;
- how rejection is represented;
- what may become eventually consistent.

If a scenario cannot be classified cleanly, refine the model before adding more implementation structure.

## Decide at the Right Level

Prefer domain behavior close to the concept that owns the rule. Keep orchestration in the application layer and external mechanisms behind existing seams. Let invariants drive transaction and persistence choices; do not derive the model from the current tables alone.

Choose the smallest complete design for the current product. Split types around rules, state, or boundaries they actually own, not line counts or a catalog of DDD patterns. Compare pass-through helpers with a private method in the caller. Preserve transaction and failure boundaries, and distinguish raw data from normalized views through meaningful names. Preserve existing public behavior and data compatibility unless the request requires a change.

Find discoverable facts yourself. Ask the user only when an unresolved choice materially changes product behavior, a public contract, stored data, scope, or operational risk. Ask every decision that can be answered now in one round, each with the recommended option that best fits the evidence, and continue once the consequential choice is settled. When the user explicitly wants to reason together or pressure-test the product idea beyond its domain representation, follow the shared-judgment and exploration guidance in the applicable `AGENTS.md`.

## Connect the Model to Delivery

When implementation is requested, do not stop after presenting a model. Translate the decisions into the smallest coherent code change:

- names match the settled domain language;
- types make invalid values or states difficult to represent where practical;
- the transaction boundary protects the stated invariants;
- errors distinguish business rejection from operational failure;
- tests demonstrate allowed transitions, forbidden transitions, and material edge cases through observable behavior.

Explain only the domain decisions that materially shaped the result. Create a glossary, ADR, diagram, or design document when requested or required by an applicable repository rule. Update existing documentation when the change would make it incorrect; the mere presence of similar documents does not require another one.

## Completion

Stop when the requested modeling work is complete and the relevant domain decisions are explicit. When implementation is requested, complete the affected behavior and executable verification proportional to the change. Report remaining domain uncertainty.
