# Render pass consistency

The 900 frames were rendered in two passes: even frames first, then odd
frames, over several process restarts, with lighting and camera edits to the
closing take in between. If the two sets disagreed, the film would flicker at
30 Hz. This was measured on the rendered PNGs (270 x 480 luma).

Method, per shot: for every frame, the mean absolute difference between it and
the average of its two neighbours ("residual"), and the signed difference in
mean brightness. Both are split by even and odd frame number. Matching numbers
mean the two passes show the same scene.

| Shot | Residual, even | Residual, odd | Brightness offset, even | Brightness offset, odd |
|---|---|---|---|---|
| 1 | 0.189 | 0.189 | +0.002 | -0.002 |
| 2 | 0.322 | 0.322 | -0.040 | +0.040 |
| 3, frames 330-414 | 0.384 | 0.401 | -0.007 | +0.013 |
| 3, frames 416-509 | 0.167 | 0.170 | -0.001 | +0.001 |
| 4 | 0.279 | 0.277 | 0.000 | 0.000 |
| 5 | 0.099 | 0.099 | 0.000 | 0.000 |
| 6 | 0.159 | 0.159 | -0.001 | -0.001 |

Units are 8-bit levels (0-255). The largest brightness offset is 0.04 of one
level. Frames 690-899 were all rendered after the last camera change (file
times checked); the earlier versions of those frames were set aside and are
not in the film.

Frame numbers on this page are render frames. Shot 3 was rendered and is
measured here, but it is not in the delivered 12-second film.

This is a measurement, not a viewing. Nobody watched the film for flicker.
