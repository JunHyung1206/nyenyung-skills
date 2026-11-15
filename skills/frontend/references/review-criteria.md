# UI Review Criteria

Criteria to consult while judging. Do not create issues just to fill every item. Each criterion carries its basis type and how to check it.

## Contents

- Basis Types: notation and default severity
- A. Visual Hierarchy
- B. Layout and Spacing
- C. Text and Readability
- D. Color and Accessibility
- E. Mobile Usability
- F. States, Feedback, and Forms
- G. Layers and Action Flow
- H. Defaults, Request Timing, and Deceptive Patterns

## Basis Types

| Notation | Meaning | Default severity |
|---|---|---|
| `WCAG x.x.x A·AA` | A WCAG 2.2 success criterion | 높음 |
| `전자상거래법` | The online dark-pattern prohibitions of the Electronic Commerce Act (in force since February 2025; the Fair Trade Commission's six types) | 높음 |
| `플랫폼` | Apple HIG, Material Design guidelines | 중간 |
| `프로젝트` | The project's design tokens and shared components | 중간 |
| `실무` | Quality standards this skill uses. Not WCAG requirements | 낮음 |

When a `실무` criterion differs from the project standard, follow the project standard.

## A. Visual Hierarchy

Check all of these by `관찰`. Decorative effects and repeated phrases can also be found in code.

- The information the user must see first is clear.
- Information is placed in the user's decision order, and information read together (amount and change rate, product name and rating) is not separated.
- The Primary Action reads as the one core action and does not compete with Secondary Actions for attention. It is also not exaggerated with all caps, excessive size, or decorative effects.
- Titles, body text, and metadata are distinguishable levels.
- Hierarchy remains without color. Key figures and titles are distinguished by size and weight, and color is used for status and primary actions.
- Decorative elements are not stronger than important information. Shadows, gradients, glow, and inner shadow do not stack across many elements and scatter attention.
- Light elements such as menu or settings layers are not emphasized as much as core information.
- There are no labels obvious from context ("가격" before an amount), phrases repeated on every Card, or duplicate words inside Badges.
- Completed or inactive items stay readable for the information needed, even when dimmed.
- One screen does not have too many Badges, Chips, or accent colors, and one accent color does not carry several meanings at once.

When writing an issue, write both what the user must see first and the elements currently competing with it.

## B. Layout and Spacing

| Criterion | Basis | Check |
|---|---|---|
| Same-role components use the same alignment, and left and right alignment lines do not waver | 실무 | 관찰 |
| Spacing between groups is wider than spacing within groups, so groupings are visible (spacing between Sections is distinct from spacing inside components) | 실무 | 관찰 |
| Repeated elements (List Item, Card, Row) have consistent height, internal alignment, and Padding | 실무 | 관찰, 코드 |
| Groups with few items are not stretched to fill space. Same-role Card sizes do not vary with their count | 실무 | 관찰, 코드 (widths such as `flex: 1` that grow with the count) |
| Space for hover and selection backgrounds is reserved from the default state, so items do not shift and alignment lines do not waver when the state changes | 실무 | 코드 (padding, margin, or border width that changes only in `:hover`), 측정 |
| Density fits the screen type. Dashboards and admin screens do not use wide whitespace and large controls like an ordinary web page, and on any screen excessive whitespace does not break the connection between Sections | 실무 | 관찰, 측정 |
| Dividers appear only where whitespace cannot separate, and are not darker than the content | 실무 | 관찰 |
| Icons use one style (filled or outline, weight, size) | 실무 | 관찰, 코드 |
| Spacing values follow the project scale (for example, 4px or 8px unit tokens), and arbitrary values do not repeat | 프로젝트 | 코드 (arbitrary values such as `mt-[13px]`, inline px) |
| Wrapping all content in Cards does not make the structure more complex | 실무 | 관찰 |
| On mobile, there is a margin between the screen edge and the content (commonly 16~20px) | 실무 | 측정 |
| A bottom CTA or Navigation does not cover the last content (check at the end of the scroll) | 실무 | 측정 |

If you could not confirm the project scale, point out only the visual inconsistency and do not make up px discrepancies.

## C. Text and Readability

| Criterion | Basis | Check |
|---|---|---|
| Korean body text is 14~16px or larger | 실무 | 측정 |
| Buttons and primary Labels are 14px or larger | 실무 | 측정 |
| Even secondary text does not go below 12px | 실무 | 측정 |
| Multi-line body text has a line height of 1.4~1.6 | 실무 | 측정 |
| One screen does not have unnecessarily many font sizes and weights | 실무 | 측정, 관찰 |
| Small text and low contrast are not used together | 실무 | 측정 |
| Important information does not use excessive letter spacing | 실무 | 측정 |
| Korean sentences do not break in the middle of a word (whether `word-break: keep-all` is set) | 실무 | 코드, 관찰 |
| Ellipses do not hide key information such as names, amounts, and dates (check with long data) | 실무 | 측정 |
| Same-role Labels and Captions do not use different sizes on different screens | 프로젝트 | 코드 |
| At 200% browser zoom, no content or functionality is lost | WCAG 1.4.4 AA | 측정 |
| Text is not clipped when the user changes line height to 1.5 and letter spacing to 0.12em (suspect a fixed height on a text container combined with `overflow: hidden`) | WCAG 1.4.12 AA | 코드 |

## D. Color and Accessibility

| Criterion | Basis | Check |
|---|---|---|
| Normal text contrast is 4.5:1 or higher | WCAG 1.4.3 AA | 측정 |
| Large text (24px or larger, or bold 18.66px or larger) contrast is 3:1 or higher | WCAG 1.4.3 AA | 측정 |
| UI components and state graphics, such as input borders, focus indicators, and icons that convey meaning, have 3:1 contrast or higher | WCAG 1.4.11 AA | 측정 |
| The disabled state is distinguishable from the normal state while its Label stays readable (WCAG exempts disabled elements from contrast requirements) | 실무 | 측정 |
| Priority, Status, Error, selected state, and links are not distinguished by color alone | WCAG 1.4.1 A | 관찰 |
| An Error states in text, beyond color, what went wrong | WCAG 3.3.1 A | 코드, 관찰 |
| Icon-only Buttons have an accessible name (`aria-label`, hidden text, etc.) | WCAG 4.1.2 A | 코드, 측정 |
| Meaningful images have alternative text | WCAG 1.1.1 A | 코드 |
| Every function is reachable by keyboard, in an order that matches the screen flow | WCAG 2.1.1 A, 2.4.3 A | 측정 (Tab navigation) |
| The focus indicator is visible (suspect `outline: none` without a replacement) | WCAG 2.4.7 AA | 코드, 측정 |
| A fixed header or bottom bar does not fully cover the focused element | WCAG 2.4.11 AA | 측정 |
| An open modal keeps Tab focus inside it, closes with Escape, and returns focus to the control that opened it | WAI-ARIA APG Dialog pattern | 측정 (Tab navigation) |
| No important information exists only on Hover (touch devices have no Hover) | 실무 | 코드 |
| Icons and text placed on images are visible on both bright and dark images (translucent background, outline). If contrast falls short on the current image, judge by the WCAG criterion; if it falls short only on other images, judge by the 실무 criterion | WCAG 1.4.3·1.4.11 AA, 실무 | 측정 (swap images), 코드 |

Without exact color values or measurement results, do not calculate and write a contrast ratio. If contrast looks visually suspect, write `대비 부족 가능성` and add how to check it.

## E. Mobile Usability

| Criterion | Basis | Check |
|---|---|---|
| Touch targets are 24×24 CSS px or larger. Exceptions: targets spaced so that 24px circles around them do not overlap, or inline links in body text | WCAG 2.5.8 AA | 측정 |
| Primary touch targets are 44×44 or larger (Apple HIG 44pt, Material 48dp) | 플랫폼 | 측정 |
| Content reads without horizontal scrolling at 320px width (tables, maps, and code blocks are exceptions) | WCAG 1.4.10 AA | 측정 |
| There are no signs of a desktop layout simply shrunk down (small text, multiple columns kept, clipped tables) | 실무 | 관찰 |
| Long Cards, Tables, and Metadata are not overcrowded on small screens | 실무 | 관찰 |
| Frequently used Actions are not clustered only at the top, and can be reached with one hand | 실무 | 관찰 |
| Bottom Navigation and a bottom CTA do not overlap or conflict | 실무 | 측정 |
| Bottom-fixed elements account for the safe area (`env(safe-area-inset-bottom)`, `viewport-fit=cover`) | 플랫폼 | 코드 |
| Using `100vh` for screen height does not cut content off behind mobile browser UI (consider `dvh`·`svh`) | 실무 | 코드 |
| When the virtual keyboard opens, the field being edited and the CTA are not covered | 실무 | 측정 on a real device or simulator; `검증 필요` in a desktop browser |
| The keyboard matching the input type appears (`type="email"`, `type="tel"`, `inputmode="numeric"`) | 실무 | 코드 |
| A Bottom Sheet does not take up excessive screen height, and how to close it is clear | 실무 | 관찰 |

A touch target may have been enlarged with a pseudo-element such as `::before`. Even if the measured value is small, if such code exists, check the code before judging. If you cannot confirm it, write something like `아이콘은 작지만 실제 터치 영역은 확인되지 않음`.

## F. States, Feedback, and Forms

| Criterion | Basis | Check |
|---|---|---|
| Asynchronous data has a loading state | 실무 | 코드, 재현 |
| During submission, the Button shows progress and prevents duplicate submission | 실무 | 코드 |
| An empty screen gives the reason and the next action | 실무 | 코드, 재현 |
| The input method fits input frequency and precision. Numbers entered often and precisely (quantity, weight, amount) are not taken only through sliders or wheels | 실무 | 코드 (`type="range"`, wheel or picker components), 관찰 |
| An error screen tells what failed and how to retry | 실무 | 코드, 재현 |
| Raw server errors (HTTP status, exception messages) are not shown as is | 실무 | 코드 |
| Every input has a Label visible on screen, not replaced by a Placeholder alone | WCAG 3.3.2 A | 코드, 관찰 |
| Labels are linked to inputs in code (`for`·`id`, `aria-labelledby`) | WCAG 1.3.1 A | 코드 |
| Input errors are shown as text near the field, together with how to fix them when that is known | WCAG 3.3.1 A, 3.3.3 AA | 코드, 재현 |
| Status messages such as save completion or errors can be read by screen readers (`role="status"`, `aria-live`) | WCAG 4.1.3 AA | 코드 |
| Personal information inputs such as name, phone number, and address have `autocomplete` | WCAG 1.3.5 AA | 코드 |
| Irreversible operations ask for confirmation or provide undo | 실무 | 코드, 재현 |
| The layout holds with long names, large numbers, zero items, and many items | 실무 | 재현 |

## G. Layers and Action Flow

| Criterion | Basis | Check |
|---|---|---|
| Dropdown and popover layers are distinguishable from the background (border, shadow, background color difference) | 실무 | 관찰, 코드 |
| Dropdowns and popovers do not put a full-screen dim or strong blur behind them as with modals | 실무 | 코드, 관찰 |
| Layers do not overflow the screen even with the most content (max height, internal scrolling) | 실무 | 재현 |
| Controls used together sit together (quantity selector and purchase button, filters and result count) | 실무 | 관찰 |
| Actions that cost money or affect multiple items show the result before pressing (the total inside the purchase button, the selected count for bulk processing) | 실무 | 관찰 |
| On long screens, the primary action does not drift away after scrolling | 실무 | 측정 |
| Entering the search box shows recent searches or frequently searched items instead of a blank screen. For a product with no such data to show, do not raise this as an issue | 실무 | 재현, 코드 |
| Status-tracking screens (order, delivery, application processing) show the current status and the next expected time first, and the history appears in step order | 실무 | 관찰 |

## H. Defaults, Request Timing, and Deceptive Patterns

| Criterion | Basis | Check |
|---|---|---|
| Values the system already knows (last shipping address, last chosen option) are not asked again through empty input fields | 실무 | 코드 (loadable data exists but the initial value is empty), 관찰 |
| Part of the result the user will get is shown before sign-up or payment is required. Sign-up is not required first while the result is blurred or locked | 실무 | 관찰, 재현 |
| Paid options, marketing consent, and subscriptions are not preselected | 전자상거래법(특정옵션의 사전선택) | 코드 (`checked`, initial state), 관찰 |
| Differences in the size, color, or position of accept and decline options do not steer the user toward the choice they do not want. Suspect a decline button that exists only as a faint text link | 전자상거래법(잘못된 계층구조) | 관찰, 측정 |
| The first price shown does not look lower by leaving out required costs (shipping, fees) | 전자상거래법(순차공개 가격책정) | 관찰, 재현 (proceed to the payment step) |
| A free trial's conversion to paid, or a subscription price increase, is announced on screen in advance and consent is obtained | 전자상거래법(숨은갱신) | 코드, 관찰 |
| Free trial and subscription screens show, before payment, the first charge date and amount, whether a reminder is sent before the end, and how to cancel. If a reminder is promised, check that code or settings actually send it | 실무 | 관찰, 코드 |
| Canceling or deleting an account is as easy as signing up. It does not add steps, hide menus, or leave only a connection to support | 전자상거래법(취소·탈퇴 등의 방해) | 재현, 관찰 |
| A popup or request the user declined is not shown again in the same flow | 전자상거래법(반복간섭) | 코드, 재현 |
| Decline copy does not blame the user who declines ("혜택을 포기할게요", "위험을 감수할게요") | 실무 | 관찰 |
| Countdowns, remaining stock, progress, and pre-discount prices are connected to real data. Suspect timers that restart on refresh, stock as a fixed string, and progress unrelated to the actual steps | 실무 | 코드 |

Judge `전자상거래법` criteria by whether the case fits the type, not as a confirmed violation, and add "해당 가능성, 법무 확인 필요" in the result. Raise even a `실무` criterion to 중간 when the flow can make the user lose money, such as payment amounts or subscriptions.
