"""Eyeball the dressed presenter at zoom, with the shirt's real pixel values.

Writes out/wardrobe/check/zoom_tee_<frame>.png: source crop above, dressed
crop below, at 2.4x, for a few frames. Prints the mean/max luminance of the
shirt so "is it blown out" is a number, not a guess.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "wardrobe" / "check"
SRC = ROOT / "input" / "final.mp4"
DRESSED = ROOT / "out" / "wardrobe" / "presenter.mp4"

W, H = 432, 246
CROP = "crop=%d:%d:1406:754" % (W, H)
FRAMES = (25, 100, 200, 300)
Z = 2.4


def frame(path, n, crop):
    vf = ",".join(x for x in (crop, "select=eq(n\\,%d)" % n) if x)
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
           "-vf", vf, "-vsync", "0", "-frames:v", "1",
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, check=True, capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(H, W, 3).copy()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = []
    for n in FRAMES:
        before = frame(SRC, n, CROP)
        after = frame(DRESSED, n, None)
        sub = slice(96, H), slice(30, 402)
        b = cv2.resize(before[sub], None, fx=Z, fy=Z, interpolation=cv2.INTER_NEAREST)
        a = cv2.resize(after[sub], None, fx=Z, fy=Z, interpolation=cv2.INTER_NEAREST)
        gap = np.full((b.shape[0], 10, 3), 255, np.uint8)
        cv2.imwrite(str(OUT / ("zoom_tee_%d.png" % n)), np.hstack([b, gap, a]))
        # shirt interior only: chest strip, away from the white undershirt
        chest = after[170:230, 70:150]
        lum = cv2.cvtColor(chest, cv2.COLOR_BGR2HSV)[:, :, 2]
        print("frame %3d  shirt luma mean %.0f  max %.0f  clipped %.1f%%"
              % (n, lum.mean(), lum.max(), 100.0 * (lum >= 252).mean()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
