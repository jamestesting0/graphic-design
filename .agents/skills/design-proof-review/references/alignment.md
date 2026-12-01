# Alignment that suits the graphic

Viewers notice an edge that almost lines up long before they can say why the piece looks cheap. The eye detects a sideways step between two line segments far smaller than one receptor, and judges tilt most finely near horizontal and vertical. Generated images often bend lines that should be straight and mix cameras, which is one of the clearest signs of unedited AI output. Alignment therefore needs a plan, but not the same plan for every graphic. A bracket's slots carry data and must be exact. A cape, a cloud or a hand-lettered title should not be measured at all.

## Five rules for every graphic

1. **Exact or clearly deliberate.** Related elements either share the edge, centre or baseline, or differ by an amount large enough to read as a choice.
2. **Level means level.** Horizons, rails, sign edges and text baselines that are meant to be level or plumb are. A deliberate tilt is large enough to read and shared by everything in its group.
3. **Same role, same treatment.** Elements doing the same job share type size, stroke, plate size and spacing.
4. **Optical before mathematical where the shape demands it.** Round and pointed forms overshoot flat ones, a triangle or trophy centres by its visual mass, and a circle needs more size than a square to look equal. Record the adjustment so a reviewer does not undo it.
5. **The scene agrees physically.** Supports carry weight at a visible contact, composited layers share a horizon and camera, parts of one object share their axis, and the weight of a figure is held up by its plumb line or by visible effort.

## Choose a profile for each zone

A graphic can combine profiles. The bracket poster has a data board below and a character scene above.

| Profile | Relationships that carry meaning | How to check |
|---|---|---|
| Data and structure: brackets, tables, scoreboards, charts | Flow from feeders to result, row rhythm, column axes, numbers aligned for comparison, one type size per tier | Exact, from the editable source or renderer coordinates |
| Type-led: titles, logos, lockups | Baseline, cap height, overshoot, optical centring, optical margins | Overlay guides, then judge by eye at delivery size |
| Characters and scenes | Horizon and camera, contact with supports, plumb line, prop axes, shared head or eye lines where the brief makes figures equals | Landmarks marked on the render, measured, then judged in place |
| Dynamic: hype cards, action shots, comic panels | One declared tilt or perspective that the whole group shares | A scatter of small unrelated tilts is the defect |
| Icons, badges, avatars | Keyline shapes, optical size, whole-pixel snapping at the delivered size | At the actual size, beside its neighbours |

## Write the plan with the drawing

In the graphic's brief, record for each zone: the profile, the named guides, the relationships that matter, deliberate exceptions with their reason, and the formats the plan must hold in. Leave organic shapes undeclared; they are judged by eye. The user's style can relax any rule, such as a hand-drawn layout that should wobble.

Set tolerance for this graphic rather than copying a number:

- **Built geometry** such as plates, connectors and frames costs nothing to place exactly in an editor. Allow at most the rounding of the renderer, usually 1 px at master size.
- **Marked landmarks** on generated art carry marking error. A landmark you can place to ±2 px on a 150 px segment gives about ±1.5° of angle noise, so a tighter angle tolerance would only measure your clicking. Lengthen the segment or loosen the tolerance.
- **Visibility** comes from the surfaces people use. A miss invisible in the 500 px preview can still be obvious when someone opens the full image. Check every surface where viewers look.

## Check it

Measure only the declared relationships, from the source where one exists. For raster work, mark the landmarks on the exact render and run the bundled script. Use the `alignment_check.py` usage in the review skill. The JSON lists `points` as `[x, y]` render pixels, the graphic's `tolerance_px` and/or `tolerance_deg` for the units its checks use, and `checks` of these kinds:

| Kind | Declares | Example |
|---|---|---|
| `same` + `axis` | Points share one x or y | A column of plates, a baseline, two rival head lines |
| `between` + `point` + `axis` | A point sits midway between two others, optionally shifted by an optical `offset` in pixels (positive is right or down) | A bracket slot between its feeders, a title centred between margins |
| `even` + `axis` | Consecutive gaps are equal | Row rhythm in a table |
| `angle` + `expect` | A line has the intended angle, in degrees counterclockwise on screen; direction does not matter, so a line rising to the right is positive and one rising to the left is negative | A level rail at 0, a plumb edge at 90, a drill rising to the right at 12, a crossbow rising to the left at −12 |
| `parallel` | Two lines share an axis | A drill bit and its housing, a bottle cap and its neck |

A check can carry its own `tolerance`. A plan for a centred title raised 3 px for optical balance, a level rail and a tool whose parts share an axis:

```json
{"tolerance_px": 1, "tolerance_deg": 1.5,
 "points": {"margin_left": [120, 90], "margin_right": [1480, 90], "title": [800, 90],
            "rail_left": [140, 700], "rail_right": [1460, 700],
            "housing_back": [300, 520], "collar": [460, 486], "tip": [560, 465]},
 "checks": [
  {"name": "Title centred between margins", "between": ["margin_left", "margin_right"], "point": "title", "axis": "x"},
  {"name": "Rail is level", "angle": ["rail_left", "rail_right"], "expect": 0},
  {"name": "Bit follows housing", "parallel": [["housing_back", "collar"], ["collar", "tip"]]}]}
```

Before measuring, compare the plan with the profile table. A relationship the profile names that the plan leaves out, a tolerance with no stated reason, or a "deliberate" tilt too small to read as a choice is itself a finding. Open the overlay before reading the numbers: a point on the wrong landmark makes a precise measurement meaningless. Then flip the image horizontally and look again, turn it upside down, and view a small grayscale copy. Familiarity hides tilt and lopsided masses; the flipped view brings them back. Repeat for every delivered format, because a layout can be exact in one and off in another.

A miss on a declared relationship is a finding. Fix it, or record that the user accepted it. It does not become a suggestion in the handoff.

## Worked example: one bracket, two formats

In the Clan Capital bracket, the board is a data zone: each slot should sit midway between the two slots feeding it. The full-size poster's nine relationships pass within half a pixel. The bot export's slot centres are fixed in the bot's renderer, and six of the nine miss: the semifinals by 10.5, 8.5 and 3.5 px, the finalists by 9.5 and 6.5 px, and the champion by 34 px. No artwork that respects those coordinates can be exact; the unequal fork arms are the only way to connect those plates. The finding therefore goes to whoever owns the coordinates. The options are to move them in a renderer update, use a connector style that does not promise midpoints, or record the user's acceptance of the compromise. The earlier QA confirmed only that every name fitted inside its field, which proves containment, not alignment. The repository's `examples/alignment` folder holds both plans and overlays.

Above the board, the scene profile applies. The final drill's upward pitch is a deliberate choice; declaring it as an `angle` stops a reviewer from flagging it as tilt. Drafts Z and AA would fail `parallel`: the bit diverged 26–29° from the housing. Draft AB, which restored the construction, measured 1.1° apart. The forearm's support is the board's level rail, so a block added under the elbow breaks the plan instead of fixing the contact. The brief made the two rivals equals, so the helmet top and hood top share one `same` line. Nothing on the fire, cape or clouds is measured.
