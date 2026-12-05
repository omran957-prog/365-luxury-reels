# Sync report - automated measurement

**These are automated measurements of the audio file, not listening tests.** Nobody auditioned this mix.

File: `/home/user/365-luxury-reels/365-sound-of-time-001/output/365_The_Sound_of_Time_001_mix.wav`

AUTOMATED MEASUREMENT, not a listening test. Envelope = max(|L|, |R|) per sample. Onset: first sample within +/-1200 samples of the intended position that is within 12 dB of the local peak (threshold_crossing_sample), walked back up to 64 samples to the first sample above max(-36 dB re local peak, 2x the preceding level) (detected_sample). Pass: |detected - intended| <= 800 samples (one video frame at 60 fps).

## Summary

| Check | Result |
|---|---|
| Events checked / detected / passed | 61 / 61 / 61 |
| All within 800 samples (1 frame) | yes |
| Worst error | 1 samples = 0.0208 ms = 0.00125 frames (wind_1_last_click) |
| Worst threshold-crossing error | 11 samples |
| Events with zero error | 60 of 61 |
| Escapement ticks detected | 51 of 51 |
| Inter-tick interval min / mean / max | 6000 / 6000.0 / 6000 samples (expected 6000) |
| All intervals exactly 6000 samples | yes |
| Global sample peak | -1.461 dBFS at sample 192009 (bezel_3) |
| Global true peak | -1.214 dBTP (bezel_3) |
| Safety catch | not in this cut (shot 3 removed); the strongest transient is bezel_3 |
| Length | 576000 samples at 48000 Hz, 2 ch (exact: yes) |
| Max abs sample | 0.8451751 (below full scale: yes) |
| First non-zero sample | 9600 = frame 12.0 (not before the first stroke: yes) |
| First ratchet click | 0.227833 s (before 0.250 s: yes) |
| Last non-zero sample | 565422 = 11.779625 s, 29.625 ms after the final tick |
| Only decay after the final tick | yes |
| Last 100 ms digitally silent | yes |
| Digital silence between events | yes (79.3 % of the file is exactly zero) |
| Inter-channel correlation | 0.99216 |

## Peak level per event

| Event | Sample peak dBFS | True peak dBTP |
|---|---:|---:|
| wind_1 | -6.153 | -6.139 |
| wind_2 | -6.623 | -6.494 |
| bezel_1 | -2.409 | -2.133 |
| bezel_2 | -1.686 | -1.563 |
| bezel_3 | -1.461 | -1.214 |
| bezel_4 | -2.43 | -2.43 |
| escapement_shot_4 | -6.482 | -6.414 |
| escapement_shot_5 | -13.714 | -13.579 |
| escapement_shot_6 | -15.996 | -15.645 |

## Every synced event

| Event | Intended sample | Frame | Detected sample | Error samples | Error ms | Error frames | Pass |
|---|---:|---:|---:|---:|---:|---:|---|
| wind_1_onset | 9600 | 12.0 | 9600 | 0 | 0.0 | 0.0 | pass |
| wind_1_first_click | 10936 | 13.6699 | 10936 | 0 | 0.0 | 0.0 | pass |
| wind_1_last_click | 24441 | 30.5513 | 24442 | 1 | 0.0208 | 0.00125 | pass |
| wind_2_onset | 57600 | 72.0 | 57600 | 0 | 0.0 | 0.0 | pass |
| wind_2_first_click | 59001 | 73.7517 | 59001 | 0 | 0.0 | 0.0 | pass |
| wind_2_last_click | 73867 | 92.3338 | 73867 | 0 | 0.0 | 0.0 | pass |
| bezel_1 | 144000 | 180.0 | 144000 | 0 | 0.0 | 0.0 | pass |
| bezel_2 | 168000 | 210.0 | 168000 | 0 | 0.0 | 0.0 | pass |
| bezel_3 | 192000 | 240.0 | 192000 | 0 | 0.0 | 0.0 | pass |
| bezel_4 | 225600 | 282.0 | 225600 | 0 | 0.0 | 0.0 | pass |
| tick_044 | 264000 | 330.0 | 264000 | 0 | 0.0 | 0.0 | pass |
| tick_045 | 270000 | 337.5 | 270000 | 0 | 0.0 | 0.0 | pass |
| tick_046 | 276000 | 345.0 | 276000 | 0 | 0.0 | 0.0 | pass |
| tick_047 | 282000 | 352.5 | 282000 | 0 | 0.0 | 0.0 | pass |
| tick_048 | 288000 | 360.0 | 288000 | 0 | 0.0 | 0.0 | pass |
| tick_049 | 294000 | 367.5 | 294000 | 0 | 0.0 | 0.0 | pass |
| tick_050 | 300000 | 375.0 | 300000 | 0 | 0.0 | 0.0 | pass |
| tick_051 | 306000 | 382.5 | 306000 | 0 | 0.0 | 0.0 | pass |
| tick_052 | 312000 | 390.0 | 312000 | 0 | 0.0 | 0.0 | pass |
| tick_053 | 318000 | 397.5 | 318000 | 0 | 0.0 | 0.0 | pass |
| tick_054 | 324000 | 405.0 | 324000 | 0 | 0.0 | 0.0 | pass |
| tick_055 | 330000 | 412.5 | 330000 | 0 | 0.0 | 0.0 | pass |
| tick_056 | 336000 | 420.0 | 336000 | 0 | 0.0 | 0.0 | pass |
| tick_057 | 342000 | 427.5 | 342000 | 0 | 0.0 | 0.0 | pass |
| tick_058 | 348000 | 435.0 | 348000 | 0 | 0.0 | 0.0 | pass |
| tick_059 | 354000 | 442.5 | 354000 | 0 | 0.0 | 0.0 | pass |
| tick_060 | 360000 | 450.0 | 360000 | 0 | 0.0 | 0.0 | pass |
| tick_061 | 366000 | 457.5 | 366000 | 0 | 0.0 | 0.0 | pass |
| tick_062 | 372000 | 465.0 | 372000 | 0 | 0.0 | 0.0 | pass |
| tick_063 | 378000 | 472.5 | 378000 | 0 | 0.0 | 0.0 | pass |
| tick_064 | 384000 | 480.0 | 384000 | 0 | 0.0 | 0.0 | pass |
| tick_065 | 390000 | 487.5 | 390000 | 0 | 0.0 | 0.0 | pass |
| tick_066 | 396000 | 495.0 | 396000 | 0 | 0.0 | 0.0 | pass |
| tick_067 | 402000 | 502.5 | 402000 | 0 | 0.0 | 0.0 | pass |
| tick_068 | 408000 | 510.0 | 408000 | 0 | 0.0 | 0.0 | pass |
| tick_069 | 414000 | 517.5 | 414000 | 0 | 0.0 | 0.0 | pass |
| tick_070 | 420000 | 525.0 | 420000 | 0 | 0.0 | 0.0 | pass |
| tick_071 | 426000 | 532.5 | 426000 | 0 | 0.0 | 0.0 | pass |
| tick_072 | 432000 | 540.0 | 432000 | 0 | 0.0 | 0.0 | pass |
| tick_073 | 438000 | 547.5 | 438000 | 0 | 0.0 | 0.0 | pass |
| tick_074 | 444000 | 555.0 | 444000 | 0 | 0.0 | 0.0 | pass |
| tick_075 | 450000 | 562.5 | 450000 | 0 | 0.0 | 0.0 | pass |
| tick_076 | 456000 | 570.0 | 456000 | 0 | 0.0 | 0.0 | pass |
| tick_077 | 462000 | 577.5 | 462000 | 0 | 0.0 | 0.0 | pass |
| tick_078 | 468000 | 585.0 | 468000 | 0 | 0.0 | 0.0 | pass |
| tick_079 | 474000 | 592.5 | 474000 | 0 | 0.0 | 0.0 | pass |
| tick_080 | 480000 | 600.0 | 480000 | 0 | 0.0 | 0.0 | pass |
| tick_081 | 486000 | 607.5 | 486000 | 0 | 0.0 | 0.0 | pass |
| tick_082 | 492000 | 615.0 | 492000 | 0 | 0.0 | 0.0 | pass |
| tick_083 | 498000 | 622.5 | 498000 | 0 | 0.0 | 0.0 | pass |
| tick_084 | 504000 | 630.0 | 504000 | 0 | 0.0 | 0.0 | pass |
| tick_085 | 510000 | 637.5 | 510000 | 0 | 0.0 | 0.0 | pass |
| tick_086 | 516000 | 645.0 | 516000 | 0 | 0.0 | 0.0 | pass |
| tick_087 | 522000 | 652.5 | 522000 | 0 | 0.0 | 0.0 | pass |
| tick_088 | 528000 | 660.0 | 528000 | 0 | 0.0 | 0.0 | pass |
| tick_089 | 534000 | 667.5 | 534000 | 0 | 0.0 | 0.0 | pass |
| tick_090 | 540000 | 675.0 | 540000 | 0 | 0.0 | 0.0 | pass |
| tick_091 | 546000 | 682.5 | 546000 | 0 | 0.0 | 0.0 | pass |
| tick_092 | 552000 | 690.0 | 552000 | 0 | 0.0 | 0.0 | pass |
| tick_093 | 558000 | 697.5 | 558000 | 0 | 0.0 | 0.0 | pass |
| tick_094 | 564000 | 705.0 | 564000 | 0 | 0.0 | 0.0 | pass |
