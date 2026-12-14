# Design system — личный календарь

## Direction

Reading this as: a personal planning dashboard for Russian-speaking individuals, in an editorial paper-and-ink visual language, with ENERGY 2 / RHYTHM 2 / MOTION 1.

The approved product direction is a compact, responsive calendar workspace: pale paper, dark ink, terracotta for primary actions, and muted sage for completed habits. The month grid is the main focal area; a second column holds real news and clearly labelled entertainment. On narrow screens the same regions form one vertical reading flow.

## Concept

- Accepted full-screen concept: `docs/design/dashboard-concept.png`.
- The image is a visual reference only. Its generated headlines, dates and sample personal information are not product data.
- The desktop view sets the hierarchy; the narrow inset guides the mobile stacking and touch targets.

## Tokens and reasons

- Paper `#F7F4EE`: matches the approved paper-like direction while keeping surfaces bright and readable.
- Ink `#2D2925`: provides a calm, high-contrast reading color for dates and long Russian headlines.
- Terracotta `#B85E42`: reserves the strongest color for the selected date and primary actions.
- Sage `#71845D`: marks completed habits and does not compete with the terracotta action color.
- Warm divider `#DED7CE`: separates calendar cells and editorial rows without boxing every element.
- Serif display + system sans UI: gives the calendar its editorial character while keeping small controls familiar and legible.
- Fine borders and selective soft surfaces: distinguish workflow regions without a stack of nested cards.
- Motion is limited to short hover/press feedback and is disabled for `prefers-reduced-motion`.

## Interaction rules

- All displayed controls use native links, buttons, forms, or inputs and work without JavaScript.
- Hover, pressed, disabled, and visible keyboard-focus states are explicit.
- Calendar selection is terracotta; habit completion is sage; loading, empty, and error messages remain distinguishable.
- Dice output and Tarot draw are shown only after their corresponding POST action.
