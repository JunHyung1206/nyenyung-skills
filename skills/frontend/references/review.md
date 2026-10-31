# UI Review

Find issues on an implemented screen that hinder the user's task, using consistent criteria. The goal is not to find many issues but to report, with evidence, the issues actually worth fixing. Do not replace final design judgment; supplement the first-pass review a person does.

This route goes only as far as reporting the review result. The fix route handles fixing, and when to move on follows the transition rules in SKILL.md.

## Set the Review Scope

- Review only the requested screen or component. Review the whole app only when the user asks for it.
- First identify the screen's purpose and the core user task from the request, routes, and screen code. If evidence cannot establish them, state the assumed purpose in the result.
- Before judging, read the project's design standards (design tokens, Tailwind config, CSS variables, shared components). For spacing, color, and font size, the project standards take precedence; apply this skill's `실무` criteria only when there are no project standards.
- Decide whether mobile is a target from the viewport settings, breakpoints, and the request. For a desktop-only tool, do not apply the mobile items.

## Gather Evidence: Prefer Measurement

Gather evidence in the following order, and mark in the result which kind of evidence each item rests on.

1. **측정**: values computed on the running screen. Computed font size and color, element size, contrast ratio, Tab navigation, and horizontal scrolling at a narrow viewport belong here.
2. **코드**: facts confirmed in the source. Accessible names, state branches, input types, and safe-area handling of fixed elements belong here.
3. **관찰**: what you saw on the screen or a screenshot. Visual hierarchy, alignment, and information density can be confirmed by 관찰.

If the app can run, open the screen with an available browser tool and check it at the target viewport. If mobile is a target, check both 375×812 and 320 width.

Before judging or measuring, bring the screen to its fully rendered state.

- If some elements appear only on scroll (entrance effects, lazy loading), scroll slowly to the end of the page and return to the top. The measurement script skips elements with zero opacity, so running it before they appear leaves those parts unchecked.
- Take screenshots after entrance animations finish. Use `document.getAnimations()` to confirm that the remaining animations are only infinite or scroll-linked ones. Do not report a blank screen or faded text in the middle of an animation as an issue.

Running [scripts/measure.js](scripts/measure.js) on the page returns font size, contrast, touch target, accessible name, and horizontal overflow candidates as JSON. These results are only candidates; confirm them in the context of the screen before confirming an issue.

- Touch targets under 24px tagged `*-exception-possible` or `label-equivalent-possible` may fall under a WCAG 2.5.8 exception. Before confirming a violation, check the spacing, whether it is a link within a sentence, and whether a larger target with the same function exists.
- Backgrounds are composited from DOM ancestors only. Recheck the contrast of text overlaid on other elements against the rendered screen.
- Judge text listed in `unknownBackground` (image or gradient backgrounds) by looking at the rendered screen, and if you cannot judge it, mark it `검증 필요`.

For loading, empty, and error states, check the code branches first and, where possible, reproduce the state with empty data or a failed response. If you cannot reproduce it, judge from the code but mark the rendered result `검증 필요`.

If you received only screenshots, do not confirm the following; mark them `검증 필요`.

- Actual font size, contrast ratio, touch targets
- Keyboard focus, and Hover, Press, and Loading feedback
- Back navigation, gestures, screen reader behavior
- Screens that depend on API or network state

Do not invent unmeasured numbers. Instead of "11px이다", write the observed fact, as in "보조 텍스트가 본문보다 확연히 작아 보인다", and add how to check it.

Do not confirm the contrast of text on gradient or image backgrounds by computing a ratio from CSS color values. The color actually behind the text depends on the rendered result. If you could not measure it on the rendered screen, do not write a ratio such as "약 2.9:1"; mark it `검증 필요`, and write the suspect color range and how to check it.

## Judgment Principles

- Address issues that hinder real user tasks first. Do not turn differences in taste into issues.
- Group issues with the same cause into one. If the shared Button component's touch target is small, write it as one issue and list the affected locations.
- Before starting to judge, read the criteria table, [references/review-criteria.md](references/review-criteria.md). The table is a reference to consult while judging, so do not create issues to fill its items one by one.
- Do not end a hierarchy issue at "강조가 부족하다". Write what the user must see first together with the elements currently competing with it.
- Propose fixes as the smallest change that preserves the existing design intent and design system. Propose new components or tokens only when existing ones cannot solve the issue.

## Severity

The basis type in the criteria table sets the default severity.

| Severity | Criteria |
|---|---|
| 높음 | Blocks or greatly hinders the core task. Or a WCAG A/AA violation is confirmed by measurement or code. Or it may fall under a dark-pattern type of the `전자상거래법` |
| 중간 | The task is possible but invites mistakes or delays. Or it departs from platform guidelines (Apple HIG, Material) or the project design system |
| 낮음 | Falls short of this skill's `실무` criteria or breaks consistency, but the user impact is small |

If the user impact differs from the default severity, adjust by up to one level and write the reason. For example, even a `실무` shortfall is raised to 중간 if core information such as a payment amount is hard to read. For `검증 필요` items, write the expected severity if confirmed instead of a severity.

## Result

Start with the review scope in one line: the target screen, the viewports checked, the evidence level (실행 측정, 코드, 스크린샷만), and the identified screen purpose.

List issues in order of severity. Include the following in each issue.

- **[심각도] 문제 이름**: 위치(파일과 줄, 또는 화면 영역)
- **근거**: which of 측정, 코드, or 관찰 it is, and its content. If a standard applies, attach the source (`WCAG 2.5.8 AA`, `전자상거래법(특정옵션의 사전선택)`, `Apple HIG`, `실무 기준`, `프로젝트 토큰`).
- **영향**: which user has what difficulty in which task
- **수정안**: the smallest change possible within the existing system

Collect `검증 필요` items separately from the issue list, and write the reason for suspicion and how to check.

Do not write scores, issue-count targets, or lists of generic praise. Mention what was done well briefly, only when it is a decision that must not break during fixes. If you found no issues within the review scope, say so, and do not describe the whole screen as problem-free.

Deliver the result in chat. Save it to a file only when the user asks.
