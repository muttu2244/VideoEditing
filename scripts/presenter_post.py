"""Dress the new take in a plain tee and give the face a light "younger" pass.

The new take (WIN_20261207_00_43_07_Pro.mp4) is a 1280x720 webcam shot: he wears
a dark printed tee against a bright wall. Two passes run per frame:

  dress    the garment is the dark, near-neutral thing below his collar. Rather
           than cutting it at a fixed height -- which leaves a straight edge and
           a rim of the old shirt at the shoulders -- the top of the garment is
           measured per column: the first row (from y=460) whose dark run lasts
           30 px and reaches y=540. Skin and beard are removed from the dark
           mask first, so the scan lands on the collar under his chin and on the
           shoulder slope at the sides. Every column is then carried to the
           bottom edge, because the shirt runs off the frame -- that also covers
           the printed graphic, which the frame cuts and holes cannot fill.
  face     skin chroma (YCrCb) inside the head window, edge-preserving bilateral
           smoothing so pores and creases soften while eyes and brows stay
           sharp, then a small lift and warmth. No geometry changes.

Writes out/new/presenter.mp4 (560x700, 10 fps, silent) for
scripts/build_post_video.py, and out/new/check/preview_face.jpg to eyeball.
`--probe` renders three stills only.
"""

import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "WIN_20261207_00_43_07_Pro.mp4"
OUT = ROOT / "out" / "new"
CHECK = OUT / "check"

# head-and-shoulders crop out of the 1280x720 frame, 0.8 aspect to match the card
CROP_X, CROP_Y, W, H = 352, 0, 576, 720
FPS = 10

# --- shirt -----------------------------------------------------------------
SHIRT_V_MAX = 176         # lit shoulders sit near 160; the wall behind is 205+
SHIRT_S_MAX = 118         # fabric is near-neutral; skin and wood are saturated
SCAN_Y0 = 460             # nothing above this is garment
RUN_MIN = 24              # a garment row must stay dark for this many rows
REACH_Y = 535             # ... and still be dark this far down
TOP_SMOOTH = 81           # neighbourhood the boundary must agree with, px
TOP_TOLERANCE = 12        # how far above that neighbourhood a column may start
COLLAR_LIFT = 14          # the collar rim sits this far above the dark run
DEVIATION = 16            # how far one frame may sit from the take's own curve

SHADE_IN_LO, SHADE_IN_HI = 20.0, 140.0
SHADE_OUT_LO, SHADE_OUT_HI = 40.0, 92.0
TINT = np.array([1.0, 0.745, 0.552], np.float32)   # BGR of a slate navy tee
SMOOTH_SIGMA = 8.0

# --- face ------------------------------------------------------------------
HEAD_X0, HEAD_X1 = 120, 480
HEAD_Y0, HEAD_Y1 = 100, 620
SMOOTH_MIX = 0.80
LIFT = 1.10
WARM = np.array([-3.0, 3.0, 6.0], np.float32)      # BGR: less blue, more red

CARD_W, CARD_H = 560, 700


def skin_mask(bgr, blur=0.0):
    ycc = cv2.cvtColor(bgr, cv2.COLOR_BGR2YCrCb)
    y, cr, cb = cv2.split(ycc)
    m = ((cr >= 132) & (cr <= 178) & (cb >= 74) & (cb <= 130) & (y >= 50))
    m = m.astype(np.uint8) * 255

    roi = np.zeros((H, W), np.uint8)
    roi[HEAD_Y0:HEAD_Y1, HEAD_X0:HEAD_X1] = 255
    m = cv2.bitwise_and(m, roi)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))

    n, labels, stats, _ = cv2.connectedComponentsWithStats(m, 8)
    if n > 1:
        big = int(np.argmax(stats[1:, cv2.CC_STAT_AREA])) + 1
        m = ((labels == big).astype(np.uint8)) * 255

    contours, hier = cv2.findContours(m, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    if hier is not None:
        for i, c in enumerate(contours):
            if hier[0][i][3] != -1:
                cv2.drawContours(m, [c], -1, 255, -1)
    if blur:
        m = cv2.GaussianBlur(m, (0, 0), blur)
    return m


def down_run(ok):
    """Consecutive-True count starting at each row, downwards (vectorised)."""
    run = np.zeros_like(ok, dtype=np.int32)
    acc = np.zeros(ok.shape[1], np.int32)
    for y in range(ok.shape[0] - 1, -1, -1):
        acc = np.where(ok[y], acc + 1, 0)
        run[y] = acc
    return run


def garment_top(bgr, skin):
    """Per-column top of the garment, from its own silhouette."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    v, s = hsv[:, :, 2], hsv[:, :, 1]

    not_skin = cv2.dilate(skin, np.ones((7, 7), np.uint8)) == 0
    dark = ((v < SHIRT_V_MAX) & (s < SHIRT_S_MAX) & not_skin)

    # where does the garment start, column by column
    run = down_run(dark)
    ys = np.arange(H, dtype=np.int32)[:, None]
    ok = (run >= RUN_MIN) & (ys + run >= REACH_Y) & (ys >= SCAN_Y0)
    has = ok.any(axis=0)
    top = np.where(has, np.argmax(ok, axis=0), H).astype(np.int32)

    # Dark pieces of the room behind him (door beam, the shadow under his chin)
    # make a few columns start far higher than their neighbours, which draws a
    # navy spike up into the wall. A real neckline only ever dips *lower* than
    # the shoulders, so any column that starts well above its wide neighbourhood
    # median is wrong: pull it down to just under that median.
    valid = top[top < H]
    if valid.size:
        fill = int(np.median(valid))
        top = np.where(top < H, top, fill).astype(np.int32)
        k = TOP_SMOOTH
        pad = np.pad(top, (k // 2, k // 2), mode="edge")
        med = np.median(np.lib.stride_tricks.sliding_window_view(pad, k), axis=1)
        top = np.maximum(top, med - TOP_TOLERANCE).astype(np.int32)

        # The old tee's collar sits a little above the first dark run, which left
        # a grey rim under his chin. Lift the whole boundary by a fixed amount --
        # following the skin instead spikes up whenever his hand passes his face.
        top = np.maximum(top - COLLAR_LIFT, SCAN_Y0).astype(np.int32)

        # columns the neighbourhood test dropped: interpolate from the neighbours
        col_ok = has & (top < H)
        if col_ok.any():
            xs = np.arange(W)
            lo, hi = int(xs[col_ok].min()), int(xs[col_ok].max())
            top = np.interp(xs, xs[col_ok], top[col_ok]).astype(np.int32)
            top[:lo] = H
            top[hi + 1:] = H
            has = (xs >= lo) & (xs <= hi)
    return np.where(has, top, H).astype(np.int32)


def shirt_mask(bgr, skin, curve=None):
    top = garment_top(bgr, skin)
    if curve is not None:
        # one stable curve for the whole take, with only a little per-frame give:
        # his hands and the shadow under his chin otherwise pull single columns
        # into spikes up the wall
        live = top < H
        top = np.where(live, np.clip(top, curve - DEVIATION, curve + DEVIATION), H)
        has = live
    else:
        has = top < H
    top = np.where(has, top, H).astype(np.int32)

    m = ((np.arange(H, dtype=np.int32)[:, None] >= top[None, :]) & has[None, :])
    m = (m.astype(np.uint8)) * 255

    # drop speckle above the garment (a dark wall line should not become fabric)
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    return m


def shade_map(bgr, mask):
    v = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)[:, :, 2].astype(np.float32)
    mf = mask.astype(np.float32) / 255.0
    num = cv2.GaussianBlur(v * mf, (0, 0), SMOOTH_SIGMA)
    den = cv2.GaussianBlur(mf, (0, 0), SMOOTH_SIGMA) + 1e-6
    return num / den


def dress(bgr, mask):
    shade = shade_map(bgr, mask)
    t = np.clip((shade - SHADE_IN_LO) / (SHADE_IN_HI - SHADE_IN_LO), 0.0, 1.0)
    luma = SHADE_OUT_LO + t * (SHADE_OUT_HI - SHADE_OUT_LO)
    tint = luma[:, :, None] * TINT[None, None, :]

    alpha = cv2.GaussianBlur(mask, (7, 7), 0).astype(np.float32) / 255.0
    alpha = np.clip((alpha - 0.16) / 0.64, 0.0, 1.0)[:, :, None]

    out = bgr.astype(np.float32) * (1.0 - alpha) + tint * alpha
    return np.clip(out, 0, 255).astype(np.uint8)


def younger(bgr, skin):
    m = (cv2.GaussianBlur(skin, (0, 0), 7).astype(np.float32) / 255.0)[:, :, None]
    smooth = cv2.bilateralFilter(bgr, 15, 120, 120).astype(np.float32)
    out = bgr.astype(np.float32) * (1.0 - SMOOTH_MIX * m) + smooth * (SMOOTH_MIX * m)
    out = out * (1.0 + (LIFT - 1.0) * m) + WARM[None, None, :] * m
    return np.clip(out, 0, 255).astype(np.uint8)


def build_curve():
    """Median garment top per column over the whole take, median-smoothed."""
    rows = []
    n = 0
    for bgr in frames():
        t = garment_top(bgr, skin_mask(bgr))
        rows.append(t)
        n += 1
        if n % 200 == 0:
            print("curve: %d frames" % n, flush=True)
    arr = np.array(rows, np.float32)
    arr[arr >= H] = np.nan
    curve = np.nanmedian(arr, axis=0)
    k = 31
    pad = np.pad(curve, (k // 2, k // 2), mode="edge")
    curve = np.median(np.lib.stride_tricks.sliding_window_view(pad, k), axis=1)
    np.save(str(OUT / "collar_curve.npy"), curve.astype(np.float32))
    print("curve from %d frames: %.0f..%.0f" % (len(rows), curve.min(), curve.max()))
    return curve.astype(np.float32)


def process(bgr, prev, curve=None):
    skin = skin_mask(bgr)
    core = shirt_mask(bgr, skin, curve)
    ema = core.astype(np.float32) if prev is None else 0.65 * prev + 0.35 * core

    soft = cv2.GaussianBlur(np.clip(ema, 0, 255).astype(np.uint8), (5, 5), 0)
    soft = cv2.morphologyEx(soft, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))

    res = younger(dress(bgr, soft), skin)
    return res, soft, ema


def frame_at(t):
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % t,
           "-i", str(SRC), "-frames:v", "1",
           "-vf", "crop=%d:%d:%d:%d" % (W, H, CROP_X, CROP_Y),
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    raw = subprocess.run(cmd, capture_output=True).stdout
    if len(raw) < W * H * 3:
        raise SystemExit("no frame at %.1fs" % t)
    return np.frombuffer(raw, np.uint8)[:W * H * 3].reshape(H, W, 3).copy()


def frames():
    cmd = ["ffmpeg", "-hide_banner", "-loglevel", "error",
           "-i", str(SRC), "-vf", "crop=%d:%d:%d:%d" % (W, H, CROP_X, CROP_Y),
           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    while True:
        buf = proc.stdout.read(W * H * 3)
        if len(buf) < W * H * 3:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3).copy()
    proc.stdout.close()
    proc.wait()


def check_sheet(stills):
    rows = []
    for _, (a, b, c) in sorted(stills.items()):
        rows.append(np.hstack([a, np.full((CARD_H, 10, 3), 255, np.uint8), b,
                               np.full((CARD_H, 10, 3), 255, np.uint8), c]))
        rows.append(np.full((10, rows[-1].shape[1], 3), 255, np.uint8))
    cv2.imwrite(str(CHECK / "preview_face.jpg"), np.vstack(rows),
                [cv2.IMWRITE_JPEG_QUALITY, 92])


def probe():
    curve = np.load(str(OUT / "collar_curve.npy"))
    stills = {}
    for t in (6, 45, 100):
        bgr = frame_at(t)
        res, soft, _ = process(bgr, None, curve)
        small_src = cv2.resize(bgr, (CARD_W, CARD_H), interpolation=cv2.INTER_AREA)
        small_res = cv2.resize(res, (CARD_W, CARD_H), interpolation=cv2.INTER_AREA)
        msk = cv2.resize(soft, (CARD_W, CARD_H), interpolation=cv2.INTER_NEAREST)
        overlay = small_src.copy()
        overlay[msk > 127] = (0.4 * overlay[msk > 127].astype(np.float32)
                              + 0.6 * np.array([0, 255, 0], np.float32)).astype(np.uint8)
        stills[t] = (small_src, small_res, overlay)
    check_sheet(stills)
    print("probe written")
    return 0


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CHECK.mkdir(parents=True, exist_ok=True)
    dst = OUT / "presenter.mp4"

    curve = np.load(str(OUT / "collar_curve.npy"))

    enc = subprocess.Popen(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
         "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", "%dx%d" % (CARD_W, CARD_H),
         "-r", str(FPS), "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "16",
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)],
        stdin=subprocess.PIPE)

    prev = None
    stills = {}
    n = 0
    for bgr in frames():
        res, soft, prev = process(bgr, prev, curve)
        res = cv2.resize(res, (CARD_W, CARD_H), interpolation=cv2.INTER_AREA)
        enc.stdin.write(res.tobytes())

        if n in (60, 450, 900):
            small_src = cv2.resize(bgr, (CARD_W, CARD_H), interpolation=cv2.INTER_AREA)
            msk = cv2.resize(soft, (CARD_W, CARD_H), interpolation=cv2.INTER_NEAREST)
            overlay = small_src.copy()
            overlay[msk > 127] = (0.4 * overlay[msk > 127].astype(np.float32)
                                  + 0.6 * np.array([0, 255, 0], np.float32)).astype(np.uint8)
            stills[n] = (small_src, res, overlay)
        n += 1

    enc.stdin.close()
    enc.wait()
    if enc.returncode:
        raise SystemExit("encode failed")

    check_sheet(stills)
    print("frames:", n, "->", dst)
    return 0


if __name__ == "__main__":
    sys.exit(probe() if "--probe" in sys.argv else main())
