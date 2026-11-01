---
name: frontend
description: Use when building a new web screen in code or substantially restructuring a screen, or when reviewing an implemented screen or a screenshot. Covers product screens such as dashboards, admin, settings, orders, and product detail (대시보드, 관리자, 설정, 주문, 상품 상세), landing, marketing, and portfolio pages (랜딩, 마케팅, 포트폴리오), and UI/UX, accessibility, mobile usability, and dark-pattern reviews (접근성, 모바일 사용성, 다크 패턴). Handle small edits, such as adding one column to an existing table, as ordinary implementation.
---

# Frontend Screens

Start each request with one route below, and move to the next route according to the transition rules. Read a route's file when entering that route. Paths are relative to this skill folder.

## Routes

| Route | Handles | File to read |
|---|---|---|
| `screen` | Build a new product screen or substantially restructure a screen | `references/screen.md` |
| `landing` | Build or redesign a landing, marketing, or portfolio page | `references/landing.md` |
| `review` | Review an implemented screen or a screenshot | `references/review.md` |
| `fix` | Fix the issues `review` confirmed | `references/fix.md` |

Start in-product introduction and marketing screens with `landing`, and all other product screens with `screen`.

## Reference Files

Route files tell you when to read these; they are listed here so each one is reachable directly from this file. Read a reference only when its condition applies.

| Route | File | Read when |
|---|---|---|
| `screen` | `references/screen-checklist.md` | After implementation, and for starting values when no component library can be used |
| `landing` | `references/landing/redesign.md` | Before editing an existing landing surface |
| `landing` | `references/landing/design-direction.md` | Inferring dials, use-case presets, fonts, or palette examples |
| `landing` | `references/landing/design-systems.md` | A real design system is requested |
| `landing` | `references/landing/layout-patterns.md` | Choosing new layout alternatives |
| `landing` | `references/landing/block-library.md` | Only when adding reusable blocks is requested |
| `landing` | `references/landing/scroll-patterns.md` | A sticky stack, horizontal pan, or staged reveal is requested |
| `review` | `references/review-criteria.md` | Before starting to judge issues |

## Transition Rules

| Now | Next | Condition |
|---|---|---|
| `screen`·`landing` | `review` | Always. Report the result only after finishing `review` |
| `review` (continuing from a build) | `fix` | When `높음` or `중간` issues are confirmed. Do not ask, because this is part of completing the requested screen |
| `review` (started from a review request) | `fix` | When the user asked for fixes in the same request. Report the review result first |
| `review` (started from a review request) | End | When fixes were not requested. Do not change files |
| `fix` | `review` | Check once more that the fixed issues are actually resolved |
| Second `review` | `fix` | Only regressions introduced by the first `fix`. Do not review again after fixing them; state in the result that these fixes are unreviewed |
| Second `review` | End | Do not fix remaining issues that are not regressions; list them in the result |

- Do not pass `낮음` and `검증 필요` items to `fix`; list them in the result.
- If another route becomes necessary partway through a route (for example, a review finds a problem serious enough to require redesigning the screen), do not switch; propose it to the user.
- For a request that started as a build, the result includes the build route's result items plus a short note of the issues fixed in review and the issues left.

## Leave Review of a Built Screen to a Fresh Context

The builder ends up viewing the screen through its own decisions. Delegate a `review` that continues from a build to the `ui-reviewer` subagent, and pass only the following. For a re-review, also call a new `ui-reviewer`, and pass the previous review result and the list of fixed issues with it. Continuing by messaging the earlier subagent makes the result arrive asynchronously and cuts the response off midway.

- Target files, change diff, how to run (if any), target viewport
- The core task and decision order set in `screen`. Do not pass why it was built that way

If `ui-reviewer` is unavailable, pass a general-purpose subagent the same content, plus the absolute path of this skill folder and an instruction to read `references/review.md` relative to that folder and not to modify files. If subagents are unavailable, read `references/review.md` and review it yourself. In that case, set aside the intent behind the build and rely only on the screen and the code.
