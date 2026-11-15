# Product Screen Design

Decide what to place on the screen, in what order, and how to keep it consistent, then correct the built result yourself against those criteria. Most AI-built screens look awkward for three reasons: every element has decorative effects, every element is emphasized, and each repeated element has a different layout. Designers fix such spots after seeing the result, but without judgment criteria the work stops at the first result. This skill applies those criteria before and after building.

Do not decide visual direction such as color, typography, or brand. Follow the project's existing style and shared components, and handle a new visual direction only when the user requests it. Build only the requested screen, and do not use this skill's items as grounds for adding features that were not requested.

## 1. Decide the Screen's Task and Order

Identify the following from the request, routes, API and domain code, and similar existing screens.

- **Screen type**: operational (dashboards, admin, settings, list and editing tools) or service (screens where the user judges and acts, such as product detail, orders, and sign-up)
- **Core task**: the one thing the user wants to do on this screen. Example: find orders that need handling and change their status
- **Decision order**: what the user checks in sequence to do that task. Example: what is it → is it trustworthy → how much is it → how many to buy → add to cart
- **Target viewport**: desktop only, or mobile as the primary target

If the core task or decision order cannot be determined from evidence and the answer would substantially change the layout, ask once before implementing. Attach the answer inferred from the code as a recommendation so the user can proceed by just saying "응", and include the reference pattern from step 2 in the same question. Do not ask about color, spacing values, style preferences, or facts the code can confirm.

## 2. Choose a Reference Pattern

Pick one familiar pattern that already solves the same task well, and follow its layout. Users get lost less in a familiar structure.

- Account and profile menu: vertical layout, icons before items, grouping by section (Google and YouTube account menus)
- Product detail: image → product name and rating → price → options, quantity, and purchase button
- Admin list: processing-status filter → list → in-row processing actions
- Status tracking (order, delivery, application processing): one-sentence current status and expected time → step timeline → details and contact actions

Follow only the layout; take the style from the project. State the chosen pattern in one line in the result so the user can change it if they want a different pattern.

## 3. Read Existing Standards

First read the design tokens, Tailwind config, CSS variables, shared components, and similar existing screens. If buttons, inputs, cards, tabs, or badges already exist, use them as they are instead of making new ones. When same-role elements look different on each screen, users read them as different features.

If existing screens differ in style, take the shared components and tokens as the standard, and do not copy screens heavy with decorative effects.

If there are no project standards, take one component library as the standard and build every element with it. Use a library already in the dependencies first; if one must be newly installed, include one that fits the stack as a recommendation in the step 1 question. Do not mix elements from multiple libraries or reference screens. Use the starting values in [references/screen-checklist.md](references/screen-checklist.md) only when no library can be used either.

## 4. Layout First, Style Later

Before applying style, place the information in the decision order from step 1.

- The first information in the decision order is visible first. On admin screens, the status that decides whether to act (cancellation request, urgent) comes before the date.
- Keep related information together. Put the change rate next to the amount, the rating next to the product name, and chart summary figures inside the chart.
- Keep controls used together next to each other. Put the purchase button next to the quantity selector, and the result count next to the filters.
- Keep light elements light across the whole screen. When everything is emphasized, nothing is.
- Prefill values the system already knows. Make the last order's shipping address, the option the user last chose, and the value most users choose the defaults, and show that they can be changed. Each input field adds one more decision for the user. Do not preselect values the user must decide directly, such as consent, paid options, and subscriptions.
- Give results before making demands. On screens that require sign-up or payment, first actually show part of the result the user will get, and require it at the point where more is needed, such as saving or viewing everything. Do not require sign-up first while blurring out the result.
- Every status or warning the screen shows (확인 필요, 미연결, 실패) says next to the item why it appeared and what action clears it, and selecting it takes the user to the place where they clear it. Before building, list each such status with its cause and clearing action. A status with no clearing action is not ready to show; write it as an open item in the result instead. The failure this prevents: an admin correction screen showed only a '확인 필요' badge, and the operator could not tell why it appeared or what to change.

If there is no data to supply defaults, or no flow to move a guest's results to an account, do not build one; write it as a proposal.

## 5. Settle One Format and Replicate It

For repeated elements such as cards, list rows, and notifications, finish one first and use the same structure for every instance. A finished format handles:

- Minimum, typical, and maximum data: long names, large numbers, empty values
- Space for hover and selection backgrounds. If it is not reserved from the default state, that item later falls off the alignment line.
- Icon position (before or after) and slots for meta information (time, status)

Do not stretch items to fill space when there are few. Same-role cards use the same size regardless of count, and leftover space stays empty.

## 6. Style Only Where It Carries Meaning

- Build hierarchy with size and weight first. What matters must be visible even with color removed.
- Use color for status (success, warning, error), primary actions, and selected state. On screens where charts and status badges already use color, keep cards, buttons, icons, and menus achromatic.
- Do not use shadows, gradients, glow, or inner shadow by default. If the project already uses them, use the same values, only on small-area elements, and faintly enough to go unnoticed.
- Add dividers when whitespace alone cannot separate, and keep them lighter than the content. Floating layers (dropdowns, popovers) are the opposite: if their tone matches the background, add a border.
- Cut copy. Remove labels obvious from context ("가격" before an amount), phrases repeated on every card, and duplicate words and icons inside badges.
- Meet WCAG AA for font size, contrast, touch targets, and accessible names.

## 7. Check With Real Data and Real Sizes

- Fill the data to the limit. Check many items, zero items, long text, and large numbers.
- Swap the changing content. Icons and text on images must be visible on both bright and dark images.
- Give layers a max height and internal scrolling so they do not overflow the screen even with the most content.
- If the app can run, open it at the target viewport with an available browser tool and check it with screenshots. If it cannot run, state the unchecked items in the result.

After implementation, read [references/screen-checklist.md](references/screen-checklist.md), then check and fix the applicable items.

## Result

Along with the implementation, briefly write:

- The core task and decision order you set, and the reference pattern you followed
- Assumptions that need user confirmation
- What you could not check (did not see the running screen, no real data, etc.)

Do not list checklist items one by one. Do not implement improvements that appear to go beyond the scope (a sticky bottom purchase area, quantity presets, etc.); write them only as proposals.
