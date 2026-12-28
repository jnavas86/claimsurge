# Design

Approved by Jose on December 23, 2026. Every screen follows this file. Use the `frontend-design` skill when building a screen, and treat this file as the brief it works within.

**The idea: quiet, so the decision stands out.** Modern, minimal and clean. White space, one typeface and almost no lines. Black is the only action color. Color appears only where it carries meaning.

## References in this folder

| File | What it is |
| --- | --- |
| `decision-view.png` | The adjuster's decision view, approved. Match it |
| `design-tokens.png` | Colors, type and parts on one sheet |
| `decision-view.reference.html` | The markup of the approved design, with every style written inline. Read it for exact values. It is a design reference, not app code, and it does not run by itself |

## Color

| Name | Value | Use |
| --- | --- | --- |
| Ink | `#111114` | Text, and the one action color |
| Gray | `#6B6F76` | Secondary text |
| Hairline | `#ECECEE` | Lines between rows |
| Soft | `#F6F6F7` | Panels, secondary buttons, assistant replies |
| White | `#FFFFFF` | Page background |
| Blue | `#3B5BFD` | Sources and links only |
| Green | `#12A150` | Established, as a dot |
| Amber | `#F5A524` | Unsure, as a dot |
| Red | `#E5484D` | Missing or refused, or a deadline in its last 10 days, as a dot |
| Urgency chip | text `#92400E` on `#FEF3C7` | Unlivable and Destroyed labels |

Rules:

- Black is the only fill for a primary action. There is one primary action per screen.
- Status is a 10 px dot plus a word in gray. Never a colored word, and never color alone.
- Blue is never used for buttons.
- No gradients, no shadows, no colored backgrounds other than the urgency chip.

## Type

One typeface: **DM Sans**, from Google Fonts, weights 300, 400, 500 and 600. Numbers use tabular figures (`font-variant-numeric: tabular-nums`) so amounts line up. No monospaced face.

| Role | Size | Weight | Letter spacing |
| --- | --- | --- | --- |
| Amount | 56 | 300 | -0.04em |
| Page title | 40 | 500 | -0.025em |
| Card title | 22 | 500 | -0.01em |
| Section title | 20 | 500 | -0.01em |
| Row title | 16 | 500 | 0 |
| Body | 15 | 400 | 0 |
| Small body, messages | 14 | 400 | 0 |
| Secondary | 13 | 400 | 0 |
| Chip | 12 | 500 | 0 |

Body line height is 1.55. Headings are sentence case. Nothing is set in capitals.

## Space and shape

- Spacing in steps of 8. Use 56 between sections and 64 between the two columns.
- Page padding: 48 at the sides, 48 above, 72 below. At phone width (600 or less), 24 at the sides, in the top bar too. Content is at most 1280 wide.
- Corners: full (999) for buttons, chips and the question box. 20 for panels and message bubbles. 16 for images.
- Lines: 1 px hairlines between rows only. Never a border around a box.
- No shadows.

## Parts

- **Primary button:** black fill, white text, fully rounded, at least 48 tall, text 15 at weight 500.
- **Secondary button:** soft gray fill on white, or white fill on a soft panel. No border.
- **Outline button:** white, 1 px `#D4D4D8` border, fully rounded. Used for an action an assistant offers.
- **Panel:** soft gray, 20 px corners, 32 padding. Used once per screen, for what matters most.
- **Row:** a dot, a title, a line of detail, a source link, and the status word at the right. A hairline below.
- **Source link:** blue, 13, followed by an arrow. It sits directly under the fact it supports.
- **Messages:** the person's are black with white text, aligned right. The assistant's are soft gray, aligned left, with the source link beneath.
- **Top bar:** white, with a hairline below. The product mark at the left. At the right, the access time left and the current role as a soft pill with initials.

## Layout

- Two columns on a wide screen: the main column for the decision, the checklist and the evidence; a narrower column for the assistant and the agents' log.
- On a narrow screen the second column moves below the first. Nothing scrolls sideways.
- The policyholder view is a single column at phone width, using the same parts.

## States every screen needs

- **Loading:** soft gray blocks in the shape of the content.
- **Empty:** one gray sentence saying what will appear and what causes it. No illustration.
- **Error:** one sentence in ink saying what went wrong and one action to fix it.
- **Agent is working:** the newest row of the log shows a gently pulsing dot and what the agent is doing now. Rows appear one at a time as steps finish.

## Accessibility

- Text contrast is at least 4.5 to 1. The gray and the blue above meet this on white and on soft gray. Do not lighten them.
- Every control is at least 44 px tall and reachable by keyboard, with a visible focus ring.
- Use real buttons, links, inputs and labels.
- Respect the reduced-motion setting: no pulsing or sliding when it is on.

## Words on screen

- Plain words, sentence case, no jargon. "What must be true", not "Validation checklist".
- Say who did what: "The agents prepared this", "Only you can decide".
- Label everything made up as made up, and every AI-generated image as AI-generated.
