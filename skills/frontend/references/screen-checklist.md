# Screen Checklist

After finishing implementation, check only the applicable items and fix them. Do not add elements just to satisfy an item.

## 1. Task and Order

- What the user must see first is visible first.
- Information is placed in the user's decision order. For product detail: what it is → rating → price → quantity → purchase; for admin screens: status to handle → target → details.
- Copy matches the facts. Do not fix user-changeable values (quantity, period) into titles.
- Keep light elements light. Do not bold or color attribute values in menu and profile layers to emphasize them as much as core information. Make only the one action to emphasize a button.

## 2. Subtract

- If meaning remains after removing a decorative effect (shadow, gradient, glow, inner shadow), remove it.
- If you keep an effect, use it only on small-area elements, faintly enough to go unnoticed. Glow on a large area makes the whole screen heavy.
- The direction of depth matches the hierarchy. Bases (toggle track, progress bar background) look recessed, and active elements (toggle knob, progress bar) look raised. If both look raised, the hierarchy disappears.
- Use color only where it carries meaning. Keep status badge and chart colors, because they are needed for distinction. Saturated colors are not seen before the content. To emphasize a status, darkening only the border color, without filling the background, is enough.
- Use dividers only when whitespace cannot separate, and keep them lighter than the content. Default-state borders do not look like hover.
- Removed labels obvious from context ("가격" before an amount), phrases repeated on every card ("전월 대비"), and duplicate words and icons inside badges ("20% 할인 혜택" + icon → "20%").

## 3. Hierarchy

- Hierarchy remains without color. Enlarge key figures through size, and keep supporting information small and light.
- Use one font family, and build hierarchy with size, weight, color, and line height. Use mostly Regular and Medium, and use bold only for titles and key figures. Raise text that looks thin on dark backgrounds to Medium or heavier.
- The primary action stands out most without being exaggerated. Do not emphasize it with all caps, excessive size, or decorative effects.
- Body text is readable without competing with titles. Keep line height around 1.5 and color weaker than titles.

## 4. Density and Spacing

- Density fits the screen type. Operational screens hold a lot of information, so using large whitespace and controls like an ordinary web page reduces the information visible on one screen.
- Spacing between groups is wider than spacing within groups. If cards are 12px apart but the spacing inside a card is wider, each card does not read as one group.
- All elements follow the same alignment lines. If content starts 24px from the left, the whole screen uses the same margin.
- Whitespace is not so wide that it breaks the connection between sections. More whitespace is not better; whitespace is a means of showing the relationships between elements.
- Checked at actual size. Do not split cards that fit on one line on a wide screen into multiple lines from the start; wrap only when the screen narrows.

### Starting Values

Use these values when neither project standards nor a component library is available. If project standards exist, follow them.

| Item | Operational screen | Service mobile screen |
|---|---|---|
| Screen edge margin | 12~16px | 16~24px |
| Gap between cards | 12~16px | 12~16px |
| Card and panel padding | 16~24px | 16~20px |
| Button height | 32~36px (16px left/right, 8px top/bottom) | 44~48px |
| Body, button, and table text | 14px | 15~16px |
| Tab and secondary text | 12~13px | 13~14px |
| Panel and layer titles | 16px | 18~20px |
| Corner radius | Cards 8px, small elements 4px | Cards 12px |
| Dropdown layer width | Menus 280~320px, notification lists 480px or less | Screen width |

## 5. Format and Consistency

- Repeated elements (cards, rows, notifications) follow the same format. The position and arrangement direction of time, status, and icons do not vary between instances.
- The same role uses the same component and the same form. Among same-kind lists on one screen, one is not card-style while another is full-width.
- Do not stretch groups with few items to fill space. Same-role card sizes do not vary with their count.
- Components handle variants. Button icons can go before or after the label, and long text does not break the component.
- Icons use one style (filled or outline, weight, size). Do not give each icon a different color.
- Images fit together within a list. Background, lighting, and composition are consistent, and photos match the selling unit (do not use a single-piece photo for a product sold by weight).

## 6. States and Boundaries

- Space for hover and selection backgrounds is reserved from the default state. Adding padding only on hover pushes just that item inward and disturbs alignment.
- Floating layers are distinguishable from the background. If the tone matches the background, add a thin border. Even if it looks busy, without a visible boundary you cannot tell that the layer is floating.
- Do not put a full-screen dim or strong blur behind dropdowns and popovers as with modals.
- Icons and text on images stay visible on any image. Add a translucent background or a thin outline.
- On desktop screens, design hover; in all cases, focus, disabled, and loading states exist.

## 7. Real Data

- Filled the data to the limit. Check many items, zero items, long text, and large numbers.
- With zero items, the empty state shows the reason and one next action. Give first-time users a create button; when search or filter results are empty, show how to loosen the conditions. Do not stop at "데이터가 없습니다".
- Swapped the changing content. Try bright and dark images, and short and long names.
- Layers do not overflow the screen even with the most content. Set a max height, internal scrolling, and a margin from the screen edge.

## 8. Action Flow

Check these especially on service screens.

- Controls used together sit together: quantity selector and purchase button, filters and result count. Put units (kg, 개) inside the control.
- Results are visible before pressing: the total inside the purchase button, the selected count on a bulk-action button.
- On long screens, the primary action does not drift away after scrolling.
- Scrolling does not lose the current subject (product name, order number).
- Frequently chosen values can be chosen in one step. Add presets only when real usage data exists, and keep direct input.
- The input method fits input frequency and precision. Take numbers entered often and precisely (quantity, weight, amount) through a number input or stepper. Use wheels and sliders only for bounded values entered once at sign-up.
- Tapping the search box does not show a blank screen. Show recent searches or frequently searched items, and do not block users who type immediately.
- For free trials and subscriptions, show the first charge date and amount, a reminder before it ends, and how to cancel, as a schedule near the payment button. Promise a reminder only if one is actually sent.
- Values the system knows are prefilled as defaults. Consent, paid options, and subscriptions are not preselected.
- Part of the result is actually shown before sign-up or payment is required. Do not require sign-up while hiding the result.
- Declining is as easy as accepting. Do not make close or decline buttons hard to find by making them small or faint, and use neutral copy such as "나중에" or "괜찮습니다". Do not blame users who decline, as in "혜택을 포기할게요".
- Show only real values for time remaining, stock, progress, and pre-discount prices. Do not leave required costs (shipping, fees) out of the first price shown.

If the items on keeping the primary action close, keeping the current subject, presets, defaults, request timing, or the search first screen call for features beyond the requested scope, propose them instead of implementing them. Follow the decline and real-value items regardless of scope.
