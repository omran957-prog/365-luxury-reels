"""Finishes the night-scene experiment: cold shadows, warm light, a little vignette and grain.

    python3 src/grade_scene.py IN.png OUT.jpg
"""
import sys
import numpy as np
from PIL import Image

a = np.asarray(Image.open(sys.argv[1]).convert("RGB"), np.float32) / 255
lum = a.mean(2, keepdims=True)
a = a + (1 - lum) ** 3 * np.array([-.012, .004, .045]) + lum ** 1.5 * np.array([.035, .012, -.03])   # shadows to blue, lights to warm
a = np.clip(a, 0, 1); a = a * a * (3 - 2 * a) * .55 + a * .45                                         # a little contrast
h, w = a.shape[:2]; y, x = np.mgrid[0:h, 0:w]; r = np.hypot((x - w / 2) / w, (y - h * .58) / h)
a *= (1 - .55 * np.clip(r - .28, 0, 1) ** 1.6)[..., None]
a += np.random.default_rng(3).normal(0, .008, (h, w, 1))
Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).save(sys.argv[2], quality=93)
