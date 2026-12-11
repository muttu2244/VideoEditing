"""Dress the presenter in a plain white t-shirt for the intro footage.

The intro (0.00 - 12.28s) is the only place he is on camera, and he wears a
blue denim jacket open over a white t-shirt. Two things are done to the
jacket so the result reads as "just a plain tee":

  mask        hue 96-118, S >= 55, V >= 32 (measured: jacket at hue 101-108),
              biggest blobs only, holes filled, grown into the specular edges
  bridge      the gap the open jacket leaves down the middle of his chest is
              closed, with a slight arc at the top for a neckline -- otherwise
              the result is two panels with a white strip between them, which
              reads as an open jacket rather than a single t-shirt
  flatten     the garment's own luminance is replaced by a heavily smoothed
              version of itself, so stitching, seams, the chest pocket and the
              button placket disappear and only body curvature is left
  tint        that smooth shade is mapped onto one flat cotton colour

Nothing else in the frame is touched, and the audio path is untouched.

Writes out/wardrobe/presenter.mp4 (432x246, 25fps, silent) for
scripts/build_timeline.py, plus out/wardrobe/preview.jpg to eyeball.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "wardrobe"
SRC = ROOT / "input" / "final.mp4"

W, H = 432, 246           # the presenter inset inside the source export
CROP = "crop=%d:%d:1406:754" % (W, H)
FPS = 25
END = 12.28
FRAMES = int(round(END * FPS))

# hue window + torso window, in the 432x246 crop. The x bounds are the jacket
# itself: wider lets the dark frame behind his shoulders into the mask.
HUE_LO, HUE_HI = 96, 118
SAT_MIN, VAL_MIN = 55, 32
ROI_X0, ROI_X1 = 58, 372
ROI_Y0 = 118

GAP_MAX = 64              # widest hole in the garment that gets bridged, px
NECK_DROP = 10.0          # how far the neckline dips at the centre, px

# plain cotton t-shirt: near-black, kept at the jacket's own brightness so a
# missed fold reads as a fold instead of a stray patch.
TINT_DIR = np.array([0.98, 1.0, 1.02])     # BGR direction of the black
SHADE_IN_LO, SHADE_IN_HI = 42.0, 100.0     # jacket shade range in the source
SHADE_OUT_LO, SHADE_OUT_HI = 26.0, 78.0    # t-shirt shade range on screen
SMOOTH_SIGMA = 9.0        # how hard the denim texture is wiped out


def read_frames():
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-i", str(SRC), "-t", "%.2f" % END,
           "-vf", "%s,fps=%d" % (CROP, FPS),
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    while True:
        buf = proc.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
    proc.stdout.close()
    proc.wait()


def garment_mask(bgr):
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)

    m = ((h >= HUE_LO) & (h <= HUE_HI) & (s >= SAT_MIN) & (v >= VAL_MIN))
    m = m.astype(np.uint8) * 255

    roi = np.zeros((H, W), np.uint8)
    roi[ROI_Y0:H, ROI_X0:ROI_X1] = 255
    m = cv2.bitwise_and(m, roi)

    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))

    # keep the big blobs (the jacket) and drop background speckle
    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n > 1:
        areas = stats[1:, cv2.CC_STAT_AREA]
        keep_area = areas.max()
        out = np.zeros_like(m)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] >= max(120, 0.12 * keep_area):
                out[labels == i] = 255
        m = cv2.morphologyEx(out, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))

    # Fill the shadowed panels the folds leave behind. Only contours that are
    # enclosed by the garment outline count -- a plain corner flood-fill also
    # catches the background below the jacket and paints it shirt-coloured.
    contours, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hier is not None:
        for i, c in enumerate(contours):
            if hier[0][i][3] != -1:            # has a parent: interior hole
                cv2.drawContours(m, [c], -1, 255, -1)

    # Highlights and specular edges drop below SAT_MIN but keep the denim hue;
    # grow into them or a blue rim survives along the collar and shoulders.
    edge = cv2.dilate(m, np.ones((6, 6), np.uint8))
    edge = cv2.bitwise_and(edge, roi)
    near = ((h >= HUE_LO - 6) & (h <= HUE_HI + 8) & (s >= 28) & (v >= 25))
    edge = cv2.bitwise_and(edge, near.astype(np.uint8) * 255)
    m = cv2.bitwise_or(m, edge)

    return m


def bridge_front(m):
    """Close the gap the open jacket leaves down his chest, with a neckline.

    Each row is scanned for a hole that is flanked by garment on both sides and
    is narrower than GAP_MAX; those holes are the white t-shirt he wears
    underneath. The fill starts a little lower towards the middle of the hole,
    so the top edge curves like a crew neck instead of cutting straight across.
    """
    out = m.copy()
    for y in range(H):
        row = m[y]
        x = 0
        while x < W:
            if row[x] == 0:
                s = x
                while x < W and row[x] == 0:
                    x += 1
                e = x - 1
                if (s > 0 and e < W - 1 and row[s - 1] > 127
                        and row[e + 1] > 127 and (e - s + 1) <= GAP_MAX):
                    cx = 0.5 * (s + e)
                    half = max(1.0, 0.5 * (e - s + 1))
                    for xx in range(s, e + 1):
                        t = (xx - cx) / half
                        drop = NECK_DROP * max(0.0, 1.0 - t * t)
                        yy = int(round(y + drop))
                        if yy < H:
                            out[yy, xx] = 255
            else:
                x += 1
    return cv2.morphologyEx(out, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))


def shade_map(bgr, mask):
    """Smoothed luminance of the garment: shape kept, denim texture gone."""
    v = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 2].astype(np.float32)
    mf = (mask.astype(np.float32) / 255.0)
    # mask-aware blur: normalising by the blurred mask stops the background
    # from bleeding into the garment's edges
    num = cv2.GaussianBlur(v * mf, (0, 0), SMOOTH_SIGMA)
    den = cv2.GaussianBlur(mf, (0, 0), SMOOTH_SIGMA) + 1e-6
    return num / den


def dress(bgr, mask, shade):
    # map the garment's shade into the band a white cotton tee occupies, so the
    # folds still read but nothing clips to pure white
    t = np.clip((shade - SHADE_IN_LO) / (SHADE_IN_HI - SHADE_IN_LO), 0.0, 1.0)
    luma = SHADE_OUT_LO + t * (SHADE_OUT_HI - SHADE_OUT_LO)
    tint = luma[:, :, None] * TINT_DIR[None, None, :]

    alpha = cv2.GaussianBlur(mask, (5, 5), 0).astype(np.float32) / 255.0
    alpha = np.clip((alpha - 0.18) / 0.62, 0.0, 1.0)[:, :, None]

    out = bgr.astype(np.float32) * (1.0 - alpha) + tint * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    dst = OUT / "presenter.mp4"

    enc = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (W, H),
         "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "slow", "-crf", "15",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)],
        stdin=subprocess.PIPE)

    prev_core = prev_full = None
    stills = {}
    n = 0
    for bgr in read_frames():
        core = garment_mask(bgr)
        full = bridge_front(core)

        # ease both masks over time so their edges do not crawl between frames
        if prev_core is None:
            ema_core = core.astype(np.float32)
            ema_full = full.astype(np.float32)
        else:
            ema_core = 0.62 * prev_core + 0.38 * core
            ema_full = 0.62 * prev_full + 0.38 * full
        prev_core, prev_full = ema_core, ema_full

        soft_core = cv2.GaussianBlur(np.clip(ema_core, 0, 255).astype(np.uint8), (3, 3), 0)
        soft_core = cv2.morphologyEx(soft_core, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        soft_full = cv2.GaussianBlur(np.clip(ema_full, 0, 255).astype(np.uint8), (3, 3), 0)
        soft_full = cv2.morphologyEx(soft_full, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))

        # shade is measured on the jacket only, so the bright undershirt that
        # the bridge paints over does not become a hotspot in the middle
        res = dress(bgr, soft_full, shade_map(bgr, soft_core))

        enc.stdin.write(res.tobytes())
        if n in (25, 100, 200, 300):
            stills[n] = (bgr.copy(), res, soft_full.copy())
        n += 1

    enc.stdin.close()
    enc.wait()
    if enc.returncode:
        raise SystemExit("encode failed")

    rows = []
    for k in sorted(stills):
        before, after, mask = stills[k]
        overlay = before.copy()
        overlay[mask > 127] = (0.35 * overlay[mask > 127]
                               + 0.65 * np.array([0, 255, 0], np.float32)).astype(np.uint8)
        cells = [before, np.full((H, 8, 3), 255, np.uint8), after,
                 np.full((H, 8, 3), 255, np.uint8), overlay]
        rows.append(np.hstack(cells))
        rows.append(np.full((8, rows[0].shape[1], 3), 255, np.uint8))
    cv2.imwrite(str(OUT / "preview.jpg"), np.vstack(rows),
                [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("frames:", n, "->", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
