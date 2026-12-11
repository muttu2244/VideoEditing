"""Probe the presenter crop: where the denim jacket sits in HSV.

Prints a hue histogram (and a mask preview) for the torso band so the
recolour thresholds in scripts/wardrobe.py are measured, not guessed.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "wardrobe"
W, H = 432, 246


def frame_at(png: Path):
    img = cv2.imread(str(png), cv2.IMREAD_COLOR)
    return cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA)


def main():
    for name in ("src_2.0.png", "src_6.0.png", "src_11.8.png"):
        img = frame_at(OUT / name)
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
        h, s, v = cv2.split(hsv)
        band = slice(150, H)  # torso band of the 432x246 crop
        hb, sb, vb = h[band], s[band], v[band]

        print("==", name)
        strong = sb > 70
        hist = np.bincount(hb[strong].ravel(), minlength=180)
        top = np.argsort(hist)[::-1][:8]
        for idx in top:
            print("   hue %3d  px %5d  (mean S %3d  V %3d)"
                  % (idx, hist[idx],
                     int(sb[strong][hb[strong] == idx].mean()),
                     int(vb[strong][hb[strong] == idx].mean())))

        # Candidate mask: blue denim hue window, moderate saturation.
        mask = ((hb >= 95) & (hb <= 125) & (sb >= 55) & (vb >= 40))
        print("   blue-ish px in band: %d / %d (%.1f%%)"
              % (mask.sum(), mask.size, 100.0 * mask.sum() / mask.size))

        full = np.zeros((H, W), np.uint8)
        full[band] = mask.astype(np.uint8) * 255
        prev = img.copy()
        prev[full > 0] = (40, 40, 44)  # BGR charcoal
        cv2.imwrite(str(OUT / ("probe_" + name)), np.vstack([img, prev]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
