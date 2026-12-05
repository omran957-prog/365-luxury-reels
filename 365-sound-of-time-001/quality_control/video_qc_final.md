# Video QC (final) - output/365_The_Sound_of_Time_001_Submariner_Final.mp4

AUTOMATED MEASUREMENTS ONLY (ffprobe, decoded-pixel statistics, onset detection). Nothing was watched or listened to.

| Check | Measured | Required | Result |
|---|---|---|---|
| width | 1080 | 1080 | PASS |
| height | 1920 | 1920 | PASS |
| frame rate | 60.0 | 60.0 | PASS |
| frame count (decoded) | 900 | 900 | PASS |
| video duration s | 15.0 | 15.0 | PASS |
| video codec | h264 | h264 | PASS |
| pixel format | yuv420p | yuv420p | PASS |
| colour primaries | bt709 | bt709 | PASS |
| transfer | bt709 | bt709 | PASS |
| matrix | bt709 | bt709 | PASS |
| colour range | tv | tv | PASS |
| container | True | True | PASS |
| container duration s | 15.0 | 15.0 | PASS |
| audio codec | aac | aac | PASS |
| audio sample rate | 48000 | 48000 | PASS |
| audio channels | 2 | 2 | PASS |
| hard cuts found at frames | [150, 330, 510, 690] | [150, 330, 510, 690] | PASS |
| frame 810 is not a cut (continuous take) | {'difference': 0.869, 'correlation': 0.998} | correlation >= 0.6 | PASS |
| black frames | 0 | 0 | PASS |
| held frames (a frame much closer to its predecessor than both neighbours are) | 0 | 0 for the final (about 450 where only every 2nd frame was rendered) | PASS |
| title bright pixels inside safe area (x) | [288, 790] | [100, 900] | PASS |
| title baseline inside safe area (y) | 1492 | [250, 1500] | PASS |
| logo artwork drawn from a supplied file | DERIVED white: supplied green PNG, colour changed to white, alpha unchanged | a supplied file (never redrawn) | PASS |
| logo artwork inside safe area (x0, y0, x1, y1) | [387, 603, 684, 1139] | [100, 250, 900, 1500] | PASS |
| logo contrast at frame 880 (ink vs brightest 5 % of the picture around it) | {'ink_luma': 253.4, 'background_p95_luma': 46.0, 'ratio': 13.4} | ratio >= 7 | PASS |
| logo contrast at frame 899 (ink vs brightest 5 % of the picture around it) | {'ink_luma': 253.4, 'background_p95_luma': 46.0, 'ratio': 13.4} | ratio >= 7 | PASS |
| true peak of decoded AAC (dBTP) | -1.209 | <= -1.0 | PASS |
| audio events within one frame of the timeline (decoded AAC) | 64/64 | all | PASS |
| integrated loudness (LUFS) vs -16 reference | -33.53 | about -16 (flexible reference) | FAIL |

## Not verified by any tool

- perceived smoothness and realism of motion
- whether the sounds are convincing or pleasant
- perceived picture/sound sync (only sample/frame positions were measured)
- appearance on a phone screen and through phone speakers
