"""Inventory the slides inside a looping video track.

Decodes the whole file small and greyscale, then:
  * finds the repeat period (an explainer whose visuals loop while the narration
    runs on is a broken export -- this measures the loop instead of guessing),
  * splits the loop into segments at visual changes,
  * groups segments that show the same slide,
  * picks a representative, settled frame for each slide.

Writes out/slides.json for the rebuild step.
"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "input" / "final.mp4"
W, H = 96, 54
FPS = 25
CHANGE = 0.40          # per-frame mean abs change that counts as a transition
SAME_SLIDE = 2.5       # segments closer than this are the same slide


def decode():
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(SRC),
           "-vf", f"scale={W}:{H},format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (W * H)
    return np.frombuffer(raw[: n * W * H], dtype=np.uint8).reshape(n, H, W).astype(np.int16)


def main():
    fr = decode()
    n = len(fr)
    print(f"decoded {n} frames = {n / FPS:.2f}s")

    diff = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))

    # --- repeat period: lag with the smallest average mismatch -------------
    # Bounded search over a window, comparing a slice rather than the whole
    # file: a full quadratic scan over 6550 frames takes minutes.
    window = 600
    lo, hi = 20 * FPS, min(40 * FPS, n - window)
    lags = []
    for lag in range(lo, hi):
        d = np.abs(fr[:window] - fr[lag:lag + window]).mean()
        lags.append((d, lag))
    lags.sort()
    period = lags[0][1]
    worst = max(d for d, _ in lags)
    print(f"loop period: {period / FPS:.2f}s "
          f"(mismatch {lags[0][0]:.2f}/255 over {window}f; worst in window {worst:.2f})")
    print("   next best lags: " + ", ".join(f"{l / FPS:.2f}s={d:.2f}" for d, l in lags[1:4]))

    # --- split one loop into segments at visual changes --------------------
    loop = fr[:period]
    moves = [i for i in range(1, len(loop)) if diff[i - 1] > CHANGE]
    bounds = [0] + moves + [len(loop)]
    segments = [(bounds[i], bounds[i + 1]) for i in range(len(bounds) - 1)]
    print(f"\n{len(segments)} segments in the loop "
          f"(threshold {CHANGE}/255; {len(moves)} transitions)")

    # --- group segments showing the same slide ----------------------------
    groups = []
    for a, b in segments:
        if b - a < 3:
            continue
        mean = loop[a:b].mean(axis=0)
        for g in groups:
            if np.abs(g["mean"] - mean).mean() < SAME_SLIDE:
                g["segments"].append((a, b))
                break
        else:
            groups.append({"mean": mean, "segments": [(a, b)]})

    print(f"{len(groups)} distinct slides\n")
    out = []
    for i, g in enumerate(groups, 1):
        # representative: middle of the longest, steadiest segment
        best = max(g["segments"], key=lambda s: s[1] - s[0])
        rep = (best[0] + best[1]) // 2
        total = sum(b - a for a, b in g["segments"]) / FPS
        print(f"  slide {i}: rep frame {rep:5d} ({rep / FPS:6.2f}s)  "
              f"on screen {total:5.2f}s  segments {len(g['segments'])}  "
              f"spans {', '.join(f'{a / FPS:.1f}-{b / FPS:.1f}' for a, b in g['segments'][:6])}")
        out.append({"index": i, "frame": rep, "time": rep / FPS,
                    "total_seconds": round(total, 2),
                    "segments": [[a / FPS, b / FPS] for a, b in g["segments"]]})

    (ROOT / "out" / "slides.json").write_text(json.dumps(
        {"period": period / FPS, "frames": n, "slides": out}, indent=2), encoding="utf-8")
    print("\nwrote out/slides.json")


if __name__ == "__main__":
    sys.exit(main())
