"""Build the swarm-post video: his take on the left, the post's slides on the right.

Layout is a 1920x1080 dark card. The presenter (plain tee, light skin pass from
scripts/presenter_post.py) sits in a rounded 560x700 card on the left; the white
panel on the right shows one of the post's own figures at a time, cut on the
sentence where he starts talking about it.

Slide boundaries come from out/new/transcript.md:

  0.00 - 13.10  headline card           "someone built a small experiment ..."
 13.10 - 38.48  s1 score bars           "a score on 27 tasks ... 31% ... 42%"
 38.48 - 58.30  s2 score plain          "score moving from 31% to 42%, still short"
 58.30 - 73.88  s3 proposed vs merged   "one rule: merged only if it passes a test"
 73.88 - 78.94  s4 676 posts grid       "676 posts"
 78.94 - 101.46 s1 score bars           "finally the results ... normal tool 63%"
101.46 - 111.28 s5 measurement table    "scores move by 5.6 points ... agents sat idle"
111.28 - 133.86 s6 takeaway            "more agents is not the answer"

Each segment is composed to a full 1920x1080 still first, and the stills are
joined with the concat filter; a single overlay then drops the presenter card
over the whole timeline. Audio is his recording, only highpassed and levelled.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
NEW = ROOT / "out" / "new"
SLIDES = NEW / "post" / "slides"
SRC = ROOT / "WIN_20261207_00_43_07_Pro.mp4"
DST = ROOT / "out" / "swarm-agents.mp4"
FRAMES = NEW / "frames"

FW, FH = 1920, 1080
FPS = 25
TOTAL = 133.86

PANEL_X, PANEL_Y, PANEL_W, PANEL_H = 700, 120, 1150, 840
CARD_X, CARD_Y, CARD_W, CARD_H = 80, 200, 560, 700
RADIUS = 26

SEGMENTS = [
    ("headline", 0.00, 13.10),
    ("s1_score_bars", 13.10, 38.48),
    ("s2_score_grey", 38.48, 58.30),
    ("s3_proposed_merged", 58.30, 73.88),
    ("s4_posts_grid", 73.88, 78.94),
    ("s1_score_bars_b", 78.94, 101.46),
    ("s5_table", 101.46, 111.28),
    ("s6_takeaway", 111.28, TOTAL),
]


def rounded(w, h, r):
    """Filled rounded rectangle: the two full-length bands plus four corner discs.

    The discs must sit *inside* the shape at the inset corners -- placing them on
    the outer corners leaves half a circle sticking out past the card edge.
    """
    m = np.zeros((h, w), np.float32)
    m[r:h - r, :] = 1.0
    m[:, r:w - r] = 1.0
    yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
    disc = ((xx ** 2 + yy ** 2) <= r * r).astype(np.float32)
    for cx, cy in ((r, r), (w - 1 - r, r), (r, h - 1 - r), (w - 1 - r, h - 1 - r)):
        m[cy - r:cy + r + 1, cx - r:cx + r + 1] = np.maximum(
            m[cy - r:cy + r + 1, cx - r:cx + r + 1], disc)
    return m


def make_bg():
    top, bot = np.array([26, 20, 15], np.float32), np.array([54, 42, 32], np.float32)
    ramp = np.linspace(0.0, 1.0, FH, dtype=np.float32)[:, None, None]
    bg = np.repeat(top[None, None, :] * (1 - ramp) + bot[None, None, :] * ramp, FW, axis=1)

    shadow = np.zeros((FH, FW), np.float32)
    shadow[PANEL_Y + 10:PANEL_Y + PANEL_H + 18, PANEL_X + 10:PANEL_X + PANEL_W + 18] = 1.0
    shadow = cv2.GaussianBlur(shadow, (0, 0), 26)
    bg *= (1.0 - 0.55 * shadow[:, :, None])

    panel = rounded(PANEL_W, PANEL_H, RADIUS)[:, :, None]
    region = bg[PANEL_Y:PANEL_Y + PANEL_H, PANEL_X:PANEL_X + PANEL_W]
    bg[PANEL_Y:PANEL_Y + PANEL_H, PANEL_X:PANEL_X + PANEL_W] = (
        region * (1 - panel) + 250.0 * panel)

    shadow = np.zeros((FH, FW), np.float32)
    shadow[CARD_Y + 8:CARD_Y + CARD_H + 14, CARD_X + 8:CARD_X + CARD_W + 14] = 1.0
    shadow = cv2.GaussianBlur(shadow, (0, 0), 22)
    bg *= (1.0 - 0.5 * shadow[:, :, None])

    return np.clip(bg, 0, 255).astype(np.uint8)


def make_mask():
    cv2.imwrite(str(NEW / "mask.png"), (rounded(CARD_W, CARD_H, RADIUS) * 255).astype(np.uint8))


def fit(img, box_w, box_h, pad=0):
    bw, bh = box_w - 2 * pad, box_h - 2 * pad
    h, w = img.shape[:2]
    s = min(bw / w, bh / h)
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    r = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.full((box_h, box_w, 3), 250, np.uint8)
    y0, x0 = (box_h - nh) // 2, (box_w - nw) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = r
    return canvas


def make_frames(bg):
    FRAMES.mkdir(parents=True, exist_ok=True)
    out = []
    for n, (name, _, _) in enumerate(SEGMENTS):
        if name == "headline":
            src = cv2.imread(str(NEW / "post" / "headline.png"))
            panel = fit(src, PANEL_W, PANEL_H, pad=150)
        else:
            src = cv2.imread(str(SLIDES / (name + ".png")))
            if src is None:
                sys.exit("missing slide " + name)
            panel = fit(src, PANEL_W, PANEL_H, pad=38)
        m = rounded(PANEL_W, PANEL_H, RADIUS)[:, :, None]
        panel = np.clip(panel.astype(np.float32) * m + 250.0 * (1 - m), 0, 255).astype(np.uint8)

        frame = bg.copy()
        frame[PANEL_Y:PANEL_Y + PANEL_H, PANEL_X:PANEL_X + PANEL_W] = panel
        path = FRAMES / ("%02d.png" % n)
        cv2.imwrite(str(path), frame)
        out.append(path)
    return out


def main():
    bg = make_bg()
    make_mask()

    # the second showing of the score chart gets its own copy of the slide
    cv2.imwrite(str(SLIDES / "s1_score_bars_b.png"),
                cv2.imread(str(SLIDES / "s1_score_bars.png")))
    frames = make_frames(bg)

    # --- pass A: one still per segment, joined on their own durations
    inputs = []
    for path, (_, start, end) in zip(frames, SEGMENTS):
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "%.3f" % (end - start),
                   "-i", str(path)]
    chain = "".join("[%d:v]" % i for i in range(len(frames)))
    filt = "%sconcat=n=%d:v=1:a=0,format=yuv420p[vout]" % (chain, len(frames))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs + [
        "-filter_complex", filt, "-map", "[vout]", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
        str(NEW / "_slides2.mp4")], check=True, cwd=str(ROOT))
    print("slides track written")

    overlay()
    return 0


def overlay():
    # --- pass B: presenter card over the slides, his audio underneath
    subprocess.run([
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-i", str(NEW / "_slides2.mp4"),
        "-i", str(NEW / "presenter.mp4"),
        "-loop", "1", "-i", str(NEW / "mask.png"),
        "-i", str(SRC),
        "-filter_complex",
        "[1:v]fps=%d,scale=%d:%d,setsar=1,format=rgba[pr];"
        "[2:v]format=gray[mk];"
        "[pr][mk]alphamerge[pm];"
        "[0:v][pm]overlay=%d:%d:shortest=1,format=yuv420p[v];"
        "[3:a]highpass=f=70,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
        % (FPS, CARD_W, CARD_H, CARD_X, CARD_Y),
        "-map", "[v]", "-map", "[a]", "-t", "%.2f" % TOTAL,
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(DST)], check=True, cwd=str(ROOT))
    print("master written:", DST)


if __name__ == "__main__":
    if "--overlay" in sys.argv:
        overlay()
        sys.exit(0)
    sys.exit(main())
