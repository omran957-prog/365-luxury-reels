# Sync report - automated measurement

**These are automated measurements of the audio file, not listening tests.** Nobody auditioned this mix.

File: `/home/user/365-luxury-reels/365-sound-of-time-001/output/365_The_Sound_of_Time_001_mix.wav`

AUTOMATED MEASUREMENT, not a listening test. Envelope = max(|L|, |R|) per sample. Onset: first sample within +/-1200 samples of the intended position that is within 12 dB of the local peak (threshold_crossing_sample), walked back up to 64 samples to the first sample above max(-36 dB re local peak, 2x the preceding level) (detected_sample). Pass: |detected - intended| <= 800 samples (one video frame at 60 fps).

## Summary

| Check | Result |
|---|---|
| Events checked / detected / passed | 64 / 64 / 64 |
| All within 800 samples (1 frame) | yes |
| Worst error | 1 samples = 0.0208 ms = 0.00125 frames (wind_1_last_click) |
| Worst threshold-crossing error | 11 samples |
| Events with zero error | 62 of 64 |
| Escapement ticks detected | 51 of 51 |
| Inter-tick interval min / mean / max | 6000 / 6000.0 / 6000 samples (expected 6000) |
| All intervals exactly 6000 samples | yes |
| Global sample peak | -1.746 dBFS at sample 384001 (safety_catch) |
| Global true peak | -1.243 dBTP (safety_catch) |
| Safety catch holds the maximum | yes |
| Margin over next strongest (clasp_fold) | 3.645 dB true peak, 3.499 dB sample peak |
| Length | 720000 samples at 48000 Hz, 2 ch (exact: yes) |
| Max abs sample | 0.8179102 (below full scale: yes) |
| First non-zero sample | 9600 = frame 12.0 (not before the first stroke: yes) |
| First ratchet click | 0.227833 s (before 0.250 s: yes) |
| Last non-zero sample | 709421 = 14.779604 s, 29.604 ms after the final tick |
| Only decay after the final tick | yes |
| Last 100 ms digitally silent | yes |
| Digital silence between events | yes (79.9 % of the file is exactly zero) |
| Inter-channel correlation | 0.99379 |

## Peak level per event

| Event | Sample peak dBFS | True peak dBTP |
|---|---:|---:|
| wind_1 | -11.435 | -11.42 |
| wind_2 | -11.904 | -11.776 |
| bezel_1 | -7.455 | -7.166 |
| bezel_2 | -7.125 | -7.071 |
| bezel_3 | -6.847 | -6.637 |
| bezel_4 | -7.829 | -7.801 |
| bracelet_shift | -17.02 | -17.019 |
| clasp_fold | -5.245 | -4.888 |
| safety_catch | -1.746 | -1.243 |
| escapement_shot_4 | -11.763 | -11.695 |
| escapement_shot_5 | -18.996 | -18.861 |
| escapement_shot_6 | -21.278 | -20.926 |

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
| bracelet_shift | 283200 | 354.0 | 283201 | 1 | 0.0208 | 0.00125 | pass |
| clasp_fold | 331200 | 414.0 | 331200 | 0 | 0.0 | 0.0 | pass |
| safety_catch | 384000 | 480.0 | 384000 | 0 | 0.0 | 0.0 | pass |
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
| tick_095 | 570000 | 712.5 | 570000 | 0 | 0.0 | 0.0 | pass |
| tick_096 | 576000 | 720.0 | 576000 | 0 | 0.0 | 0.0 | pass |
| tick_097 | 582000 | 727.5 | 582000 | 0 | 0.0 | 0.0 | pass |
| tick_098 | 588000 | 735.0 | 588000 | 0 | 0.0 | 0.0 | pass |
| tick_099 | 594000 | 742.5 | 594000 | 0 | 0.0 | 0.0 | pass |
| tick_100 | 600000 | 750.0 | 600000 | 0 | 0.0 | 0.0 | pass |
| tick_101 | 606000 | 757.5 | 606000 | 0 | 0.0 | 0.0 | pass |
| tick_102 | 612000 | 765.0 | 612000 | 0 | 0.0 | 0.0 | pass |
| tick_103 | 618000 | 772.5 | 618000 | 0 | 0.0 | 0.0 | pass |
| tick_104 | 624000 | 780.0 | 624000 | 0 | 0.0 | 0.0 | pass |
| tick_105 | 630000 | 787.5 | 630000 | 0 | 0.0 | 0.0 | pass |
| tick_106 | 636000 | 795.0 | 636000 | 0 | 0.0 | 0.0 | pass |
| tick_107 | 642000 | 802.5 | 642000 | 0 | 0.0 | 0.0 | pass |
| tick_108 | 648000 | 810.0 | 648000 | 0 | 0.0 | 0.0 | pass |
| tick_109 | 654000 | 817.5 | 654000 | 0 | 0.0 | 0.0 | pass |
| tick_110 | 660000 | 825.0 | 660000 | 0 | 0.0 | 0.0 | pass |
| tick_111 | 666000 | 832.5 | 666000 | 0 | 0.0 | 0.0 | pass |
| tick_112 | 672000 | 840.0 | 672000 | 0 | 0.0 | 0.0 | pass |
| tick_113 | 678000 | 847.5 | 678000 | 0 | 0.0 | 0.0 | pass |
| tick_114 | 684000 | 855.0 | 684000 | 0 | 0.0 | 0.0 | pass |
| tick_115 | 690000 | 862.5 | 690000 | 0 | 0.0 | 0.0 | pass |
| tick_116 | 696000 | 870.0 | 696000 | 0 | 0.0 | 0.0 | pass |
| tick_117 | 702000 | 877.5 | 702000 | 0 | 0.0 | 0.0 | pass |
| tick_118 | 708000 | 885.0 | 708000 | 0 | 0.0 | 0.0 | pass |
