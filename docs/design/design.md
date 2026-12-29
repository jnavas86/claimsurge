# Design

Approved by Jose on December 23, 2026. Every screen follows this file. Use the `frontend-design` skill when building a screen, and treat this file as the brief it works within.

**The idea: quiet, so the decision stands out.** Modern, minimal and clean. White space, one typeface and almost no lines. Black is the only action color. Color appears only where it carries meaning.

## References in this folder

| File | What it is |
| --- | --- |
| `decision-view.png` | The adjuster's decision view, approved. Match it. For the assistant and the claim history, the sections below replace what it shows |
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
| Blue | `#3B5BFD` | Sources and links only, with one exception: where the guided tour points |
| Green | `#12A150` | Established, as a dot |
| Amber | `#F5A524` | Unsure, as a dot |
| Red | `#E5484D` | Missing or refused, or a deadline in its last 10 days, as a dot |
| Urgency chip | text `#92400E` on `#FEF3C7` | Unlivable and Destroyed labels |

Rules:

- Black is the only fill for a primary action. There is one primary action per screen.
- Status is a 10 px dot plus a word in gray. Never a colored word, and never color alone.
- Blue is never used for buttons.
- There is one deliberate exception to "blue is for sources and links only": blue also marks where the guided tour is pointing (its two rings and the current step's dot), and nothing else (Jose, December 29).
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
- Lines: 1 px hairlines between rows only. Never a border around a box, except the assistant's card, its question field and outline buttons (1 px `#D4D4D8`). The claim history's marks are joined by a 1 px hairline.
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

- Two columns on a wide screen: the main column for the decision, the checklist and the evidence; a narrower column for the assistant's card and the claim history.
- On a narrow screen the second column moves below the first. Nothing scrolls sideways.
- The policyholder view is a single column at phone width, using the same parts.

## The assistant's card

Jose's change from his try-out on December 28 (task 16b).

- One card holds the whole assistant: 1 px outline `#D4D4D8`, corner radius 20, padding 24, white. No shadow, and no second soft panel.
- Header: a 32 px agent mark (the claim history's), then the title "Ask the assistant" (20, medium), then one gray line: "It answers from this claim's records and can ask the agents to get more. It can't approve, deny or pay."
- Under the header, three starter questions as outline pill buttons (1 px `#D4D4D8`, at least 44 tall, 13 medium): "Why this amount?", "What is still missing?" and "Ask her for a photo", with the policyholder's first name in place of "her" where the claim has one. Pressing one sends it. A starter that makes no sense for the claim's state is hidden. They stay after the conversation starts.
- The question field: white, 1 px outline `#D4D4D8`, a pill, with the black round send button inside it.
- Messages and source links are as in "Parts".

## Claim history

It replaces "What the agents did" and the separate list of decisions (task 16b).

- Title "Claim history", with the agents' total time and model cost at the right ("Agents: 27 seconds · $0.0018") and one gray line under it: "Everything that happened on this claim, in order: rules, agents and people."
- One timeline, oldest first, joined by a 1 px `#ECECEE` line through the marks. Each row: a 28 px round mark, the actor's name (14, medium), at the right a 12 px gray tag with the kind and the time ("Agent · 10:51 PM"), then the text (14, gray) with its "Why:" where there is one.
- It holds: the case being opened, what the policyholder did (confirmed, sent photos), every rule and agent step in the log, requests waiting for the supervisor, the adjuster's questions to the assistant, the adjuster's decisions, and each write to the claims system with its blue source link.
- An adjuster's decision is the one row whose text is ink and medium weight. Nothing else is emphasized.

Marks are simple inline line shapes, with no emoji and no product logos. They're decoration for screen readers: the tag says the kind in words.

| Who | Mark |
| --- | --- |
| Agent | White circle, 1.5 px ink outline, a four-point spark inside: `M7 1.5L8.3 5.7L12.5 7L8.3 8.3L7 12.5L5.7 8.3L1.5 7L5.7 5.7Z` on a 14 by 14 box, stroke ink 1.3, no fill. The assistant's 32 px header mark is the same shape |
| Rule | White circle, 1 px `#D4D4D8` outline, a gray check (`#6B6F76`) |
| Policyholder | Circle filled `#F6F6F7`, their initials in ink |
| Adjuster, supervisor and SIU investigator | Circle filled ink, white initials, like the role button at the top right |

## Guided tour

Task 24. It walks a visitor through the demo run and never decides anything for them.

- From 1,000 px wide, a white side panel 320 px wide at the right, with a 1 px `#ECECEE` line at its left. The page narrows beside it, with 32 px margins. Narrower, a bottom sheet of at most 55% of the screen, with 20 px top corners and a 1 px `#D4D4D8` line, that shrinks to one line.
- The steps are rows: a 10 px dot, the number and title, and the word "Done" at the right. The dot is a gray outline until the step is done, then green, and blue for the current step, done or not. What to do first has an amber dot.
- The current step's title is larger, and opens to the role, one button to switch to it when needed, "Do", "Notice" and "Today" with their words, then "Back" and "Next step".
- Every button in it is secondary, so each screen keeps its one black button. It has no shadow, and no motion but the ring's pulse.
- **What the step points at** is highlighted, so the panel's words have a place on the page:
  - A 3 px blue ring 4 px out from it, following its corners (16 px where it has none), and a pale ring around that: 8 px of the same blue at 20%. No shadow.
  - Everything else is dimmed with 35% ink. What's pointed at and both rings stay at full brightness, so its text keeps its contrast and the blue ring keeps at least 3 to 1 against what it touches: 5.1 to 1 against white and 3.9 against the pale ring (4.7 and 3.6 on a soft panel). The dim has to start outside the pale ring, since over the dim the blue would fall to 1.8 to 1.
  - While dimmed, gray text elsewhere reads at about 3.4 to 1. That's the one exception to the 4.5 rule, and it ends when the tour closes.
  - The panel is never dimmed. Every click goes through the rings and the dim, and both are hidden from screen readers. They go when the tour closes.
  - The page scrolls it into view once, at once. When the ring moves to something new, the pale ring pulses once, gently; with reduced motion it doesn't.
  - The script's "Points at" notes say what each step rings. When another role comes first, the panel's button that switches is ringed the same way, and the page isn't dimmed, so it can still be read. When something else has to happen first, it's the control that does it, or nothing.
- Its words are `docs/design/tour-script.md`.

## States every screen needs

- **Loading:** soft gray blocks in the shape of the content.
- **Empty:** one gray sentence saying what will appear and what causes it. No illustration.
- **Error:** one sentence in ink saying what went wrong and one action to fix it.
- **Agent is working:** the newest row of the claim history shows what the agent is doing now, with a gently pulsing dot in place of its mark's content. Rows appear one at a time as steps finish.

## Accessibility

- Text contrast is at least 4.5 to 1. The gray and the blue above meet this on white and on soft gray. Do not lighten them. The one exception is the dim around what the guided tour points at.
- Every control is at least 44 px tall and reachable by keyboard, with a visible focus ring.
- Use real buttons, links, inputs and labels.
- Respect the reduced-motion setting: no pulsing or sliding when it is on.

## Words on screen

- Plain words, sentence case, no jargon. "What must be true", not "Validation checklist".
- Say who did what: "The agents prepared this", "Only you can decide".
- Label everything made up as made up, and every AI-generated image as AI-generated.
