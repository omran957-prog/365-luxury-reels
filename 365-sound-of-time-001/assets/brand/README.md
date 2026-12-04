# Brand assets

| File | What it is |
|------|------------|
| `365_Luxury_Logo.png` | The logo as supplied: green artwork (RGB 23, 76, 62) on a transparent 2600 × 3900 canvas. Byte-for-byte the uploaded file. |
| `derived/365_Luxury_Logo_white_from_supplied_png.png` | The same file with every pixel's colour set to white. The alpha channel is identical to the supplied file, so no shape, proportion or spacing changed. Made by `src/logo_prepare.py`. |
| `derived/365_Luxury_Logo_white_from_supplied_png.json` | Checksum of the source and proof that the alpha channel is unchanged. |

The brief asks for `365_Luxury_Logo_White.svg` (or `365_Luxury_Logo_White.png`).
Neither was supplied. The closing shot is black, and the green logo on black
has a contrast ratio of about 2 : 1, so the film uses the derived white file.

**To use the official white logo instead:** put `365_Luxury_Logo_White.svg`
(or `.png`) in this folder and run `python3 src/composite.py --quality final`.
The compositor prefers the official file automatically. Nothing is
re-rendered; it takes about two minutes.

The logo is never redrawn, re-typeset, cropped or stretched. It is scaled
uniformly and placed centred at (540, 875) px on the 1080 × 1920 frame.
