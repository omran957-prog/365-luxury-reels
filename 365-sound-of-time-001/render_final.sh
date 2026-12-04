#!/bin/bash
# Final 1080x1920 render, resumable (existing frames are skipped).
# Pass 1 renders every second frame, so a complete frame-doubled film can be
# composited at the halfway mark; pass 2 fills in the remaining frames.
cd "$(dirname "$0")" || exit 1
python3 src/render.py frames --quality final --step 2 >> renders_final.log 2>&1
python3 src/render.py frames --quality final --step 1 >> renders_final.log 2>&1
echo "[render_final] done: $(ls renders/final | wc -l) frames" >> renders_final.log
