# 365 Luxury · episode 6 · out of the catalogue

A 32 second reel: the GMT-Master II "Pepsi" (ref. 126710BLRO) left Rolex's catalogue in 2026, what that did and did
not do to its price, and a question about the new ten-colour Oyster Perpetual 41 (ref. 134300): the "bubbles" dial came in 2023 and left in 2026, will this one go the same way?

**Status: voiced (Sultan, ElevenLabs), sound effects made in code, checks passed; nobody has listened to it or watched it in motion.** No voice, no sound yet. Caption timing is estimated until a voice take is aligned.

## What the film claims, and where each claim comes from

| On screen | Source | Strength |
|---|---|---|
| The Pepsi left the catalogue in 2026 | several watch sites and Wikipedia; Rolex published no list | reported, not announced |
| The price rose about 12% in the first quarter of 2026, then eased after the news | WatchCharts Rolex report, as quoted by a third site | market estimates, not audited sales |
| "Who gained was not who bought after the news" | the same report: the rise came before the April news, prices eased after it | follows from the row above |
| Not every discontinued watch rises | two dealer blogs | general statement, no watch named |
| The bubbles dial: launched 2023, out in 2026 | launch is public; the exit is in one or two watch sites | reported, not announced |
| The ten-colour dial may go the same way | **no source**: it is the shop's own question | put as a question to the viewers; at the owner's request the film carries no "not official" line |

365 Luxury is an independent retailer. Nothing here is an official Rolex statement, and the film says "predictions
only, no official announcement".

## Build

    PY=<python with bpy, numpy, shapely> sh src/render_layers.sh
    python3 src/build_page.py
    node src/render.js            # build/picture.mp4

The watches are 3D models built from measurements (src/watch3d.py) and rendered with Cycles. The measurements were
read off Rolex's catalogue pictures; the pictures are not in the repository and not in the film.
