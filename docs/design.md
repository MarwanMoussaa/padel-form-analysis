# Design

## Colours

The [FIP Rules of Padel](https://www.padelfip.com/wp-content/uploads/2025/12/FIP_Rules-of-Padel.pdf) name green, blue and terracotta as the colours for a court. The palette is those three, plus the ball and the steel frame around the court. Each has one meaning, on every page:

| Name | Main step | Comes from | Means |
|---|---|---|---|
| Court | `#155ce6` | Blue turf | Something you can press, the court itself, and "now" in a comparison |
| Turf | `#0a7643` | Green turf | In the good range |
| Clay | `#b54710` | Terracotta turf | Needs your attention: a fix, out of range, or a problem |
| Ball | `#e0f838` | The ball | The hit: the ball, the hitting arm and the moment of contact. Only on the court |
| Steel | `#0c1118` to `#ffffff` | The frame and fence | Text, surfaces, lines, "then" in a comparison, and "not sure" |

Rules:

- `web/src/styles/theme.css` is the only file that names colours. Its first half holds the steps of each colour, and its second half gives them roles such as `--ink` or `--fix`. Other files use the roles.
- `theme.test.ts` fails when another file names a colour, or when text or marks get too faint in the light or dark theme.
- Over a video the lines are thin and the head is left open, so that they show the player's body and don't cover it.
- Colour never stands alone. Good and bad come with an icon or words, and "then" is hollow or a wide ghost where "now" is solid.
- A new meaning reuses one of these five or goes without colour.

`web/public/icon.svg` and the `theme-color` lines in `web/index.html` can't read the stylesheet, so they repeat the values. Change them together.

## Type

Mona Sans for everything, slightly widened for headings.

## Layout

- **The app opens on a welcome page.** It says what the app does and offers the ways in, without any results. It has no menu, because the options are the menu.
- **Pages start short.** What the player came for is open. The rest is one press away: `Fold` for a whole part of a page, and one line per measurement. Only what needs attention starts open.
- **Navigation** is a side bar on a computer, a slim rail on a tablet, and tabs under the thumb on a phone.
- **The player stays in view** while you read about the shot: beside the text on a computer, and above it on a phone.
- **Anything you can press is at least 44 pixels high**, apart from links in text and the smallest labels.
- **Pages adapt to the room they have**, not to the device, with container queries in `pages.css`.
