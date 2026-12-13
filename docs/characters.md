# Your own character

Claude Hands can show **a pixel character made from your own picture** instead of the little Claude guy. She (or he, or it) breathes, blinks, talks with her mouth, waves, hops, puts on glasses for notes and types on a tiny keyboard, using the same moods as the Claude guy.

A character is a folder on **your PC only**:

```
%USERPROFILE%\.claudehands\characters\<id>\
    character.json
    head.png  torso.png  hand.png          the layers
    eyes_closed.png  eyes_happy.png ...    faces drawn over the head
    mouth_open.png   mouth_smile.png ...
    icon.png  icon.ico                     the tray icon and the shortcut icon
```

Nothing in it is part of the program or this repository. Pick it in **Settings > Character**, or right-click him > **Character**.

## The pictures

Every picture is the **same canvas, one picture pixel per cell** (for example 30 x 30 pixels). The app scales them up in whole screen pixels so the edges stay sharp, and moves them in whole cells, like real pixel-art animation.

| Layer | What it is | How it moves |
|:--|:--|:--|
| `head` | Hair, face, everything above the shoulders | Sinks one cell and back when she breathes; nods |
| `torso` | Shoulders and clothes | Still; drawn in front of the head's bottom edge |
| `hand` | An optional waving hand | Slides out below the frame when she isn't waving. Draw the wrist two rows past the bottom edge so a raised hand never shows a cut |

Faces are transparent except for the cells they change:

| Eyes | Used for |
|:--|:--|
| *(the head's own)* | idle, listening, working, excited |
| `closed` | blinks, asleep |
| `happy` (^ ^) | happy, love, laughing |
| `half` | typing, taking notes, thinking, sorry |
| `wink` | waving hello, confused |

| Mouth | Used for |
|:--|:--|
| *(the head's own)* | idle, waving hello |
| `open` `mid` `flat` `smile` `o` | talking cycles through these |
| `o` | listening, asleep |
| `flat` | thinking, working, typing |
| `open` / `smile` / `grin` | happy / love, taking notes / excited, laughing |
| `frown` / `wavy` | sorry / confused |

A missing face falls back to the head's own.

## character.json

```json
{
  "name": "Pixel girl",
  "cells": [30, 30],
  "shown_rows": 27,
  "cell_per_size": 21,
  "layers": { "head": "head.png", "torso": "torso.png", "hand": "hand.png" },
  "eyes":   { "closed": "eyes_closed.png", "happy": "eyes_happy.png", "half": "eyes_half.png", "wink": "eyes_wink.png" },
  "mouths": { "open": "mouth_open.png", "smile": "mouth_smile.png", "...": "..." },
  "hand_top_row": 17,
  "glasses": [[8.45, 12.55, 5.25, 4.45], [15.55, 13.55, 4.95, 4.45]],
  "glasses_bridge": [13.7, 14.2, 1.85],
  "glasses_arms": [[7.6, 13.6, 0.85], [20.5, 14.6, 0.9]],
  "paper": [10.2, 21.4, 9.6, 6.0],
  "pen": [18.6, 21.0],
  "keyboard": [5.0, 24.4, 20.0, 3.0],
  "emote": [21.0, 1.2],
  "icon": "icon.png"
}
```

- `shown_rows`: rows below this are cut off (the bottom edge of the picture).
- `cell_per_size`: bigger means smaller cells. At size Medium, 21 gives 4-pixel cells.
- `hand_top_row`: the hand's highest row, so the app knows how far to drop it out of view.
- Positions are in cells, `[x, y, width, height]`: the note-taker's glasses (two lenses, a bridge `[x, y, width]` and arms), the sheet of paper and pen, the keyboard, and where emotes pop up.

A character that is missing a picture, or names a file outside its folder, is left out and the Claude guy stays.
