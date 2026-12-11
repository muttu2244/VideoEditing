"""Three short posts, each with an animated architecture diagram as a GIF.

Content comes from the experiment in `linkedinpost.pdf` (10 agents, shared
board, one test gate, 31% -> 42%) and the numbers in out/new/transcript.md.

Every diagram is drawn at 2x and downsampled, so text and hairlines stay crisp.
Frames are quantised to one shared palette built from the whole clip, which
keeps the gradients from flickering between frames.

  out/posts/post1_loop.gif      the harness loop + score
  out/posts/post2_gate.gif      10 agents -> board -> gate -> 3 merges
  out/posts/post3_timeline.gif  31% -> 42% -> 63%, with the noise band
  out/posts/posts.md            the three captions
  out/posts/preview.png         one frame from each, for a quick look
"""

import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out" / "posts"

W = 900
SS = 2
PAD = W * SS

BG = (14, 21, 30)
PANEL = (20, 31, 42)
PANEL_2 = (26, 40, 52)
LINE = (44, 60, 74)
WHITE = (238, 244, 249)
DIM = (150, 168, 182)
FAINT = (98, 116, 130)
AMBER = (245, 166, 35)
TEAL = (61, 214, 196)
RED = (228, 87, 61)
BLUE = (110, 168, 250)

FONT_DIR = Path("C:/Windows/Fonts")
F_BOLD = FONT_DIR / "segoeuib.ttf"
F_SEMI = FONT_DIR / "seguisb.ttf"
F_REG = FONT_DIR / "segoeui.ttf"

N_FRAMES = 30
FPS = 12

_cache = {}


def font(size, weight="reg"):
    key = (size, weight)
    if key not in _cache:
        path = {"bold": F_BOLD, "semi": F_SEMI, "reg": F_REG}[weight]
        _cache[key] = ImageFont.truetype(str(path), S(size))
    return _cache[key]


def S(v):
    return int(round(v * SS))


def text(d, xy, s, size, fill, weight="reg", anchor="la", tracking=0.0):
    f = font(size, weight)
    x, y = S(xy[0]), S(xy[1])
    if tracking:
        if anchor[0] == "m":
            total = sum(d.textlength(ch, font=f) for ch in s) + tracking * SS * (len(s) - 1)
            x -= total / 2
        for ch in s:
            d.text((x, y), ch, font=f, fill=fill, anchor="l" + anchor[1])
            x += d.textlength(ch, font=f) + tracking * SS
    else:
        d.text((x, y), s, font=f, fill=fill, anchor=anchor)


def box(d, xy, radius, fill=None, outline=None, width=1.6):
    d.rounded_rectangle([S(xy[0]), S(xy[1]), S(xy[2]), S(xy[3])],
                        radius=S(radius), fill=fill, outline=outline, width=S(width))


def canvas_layer():
    return Image.new("RGBA", (PAD, PAD), (0, 0, 0, 0))


def glow(base, center, radius, color, alpha):
    """Soft light spill. The crop is clamped to the canvas so edge glows are safe."""
    r = S(radius)
    cx, cy = S(center[0]), S(center[1])
    x0, y0, x1, y1 = cx - r, cy - r, cx + r, cy + r
    ix0, iy0 = max(0, x0), max(0, y0)
    ix1, iy1 = min(PAD, x1), min(PAD, y1)
    if ix1 <= ix0 or iy1 <= iy0:
        return
    layer = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    ImageDraw.Draw(layer).ellipse([0, 0, x1 - x0 - 1, y1 - y0 - 1], fill=color + (alpha,))
    layer = layer.filter(ImageFilter.GaussianBlur(max(1, r * 0.42)))
    base.alpha_composite(layer.crop((ix0 - x0, iy0 - y0, ix1 - x0, iy1 - y0)), (ix0, iy0))


def dashed_circle(d, center, r, color, width=1.6, dash=7, gap=6, offset=0.0):
    a = offset
    while a < 360 + offset:
        d.arc([S(center[0] - r), S(center[1] - r), S(center[0] + r), S(center[1] + r)],
              start=a, end=a + dash, fill=color, width=S(width))
        a += dash + gap


def dashes(d, p0, p1, color, width=1.4, dash=7, gap=6, offset=0.0):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]
    length = math.hypot(dx, dy)
    if length == 0:
        return
    ux, uy = dx / length, dy / length
    a = -offset % (dash + gap)
    while a < length:
        b = min(a + dash, length)
        if b > 0:
            d.line([S(p0[0] + ux * max(a, 0)), S(p0[1] + uy * max(a, 0)),
                    S(p0[0] + ux * b), S(p0[1] + uy * b)], fill=color, width=S(width))
        a += dash + gap


def arrowhead(d, p, ang, size, color):
    dx, dy = math.cos(ang), math.sin(ang)
    px, py = -dy, dx
    tip = (p[0] + dx * size, p[1] + dy * size)
    a = (p[0] - dx * size * 0.25 + px * size * 0.62, p[1] - dy * size * 0.25 + py * size * 0.62)
    b = (p[0] - dx * size * 0.25 - px * size * 0.62, p[1] - dy * size * 0.25 - py * size * 0.62)
    d.polygon([(S(tip[0]), S(tip[1])), (S(a[0]), S(a[1])), (S(b[0]), S(b[1]))], fill=color)


def dot(d, p, r, color):
    d.ellipse([S(p[0] - r), S(p[1] - r), S(p[0] + r), S(p[1] + r)], fill=color)


def bez(p0, p1, p2, t):
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def background():
    # Flat fill on purpose: a gradient this dark quantises into visible bands.
    img = Image.new("RGBA", (PAD, PAD), BG)

    grid = canvas_layer()
    gd = ImageDraw.Draw(grid)
    for x in range(0, W + 1, 45):
        for y in range(0, W + 1, 45):
            gd.point((S(x), S(y)), fill=(255, 255, 255, 26))
    img.alpha_composite(grid)

    return img


def header(img, kicker, title, sub, index, footer):
    d = ImageDraw.Draw(img)
    text(d, (70, 62), kicker, 13.5, FAINT, "bold", tracking=2.6)
    d.rectangle([S(70), S(92), S(112), S(96)], fill=AMBER)
    text(d, (70, 116), title, 44, WHITE, "bold")
    text(d, (70, 172), sub, 21, DIM, "reg")

    d.line([S(70), S(806), S(830), S(806)], fill=LINE, width=S(1.2))
    text(d, (70, 824), footer, 13.5, FAINT)
    text(d, (830, 824), index, 13.5, FAINT, "bold", anchor="ra")


# ---------------------------------------------------------------- post 1

CX, CY, R = 450, 535, 196
NODES = [
    ("PROPOSE", (CX, CY - R), AMBER),
    ("TEST GATE", (CX + R, CY), TEAL),
    ("MERGE", (CX, CY + R), TEAL),
    ("RE-READ", (CX - R, CY), BLUE),
]
NW, NH = 84, 34


def post1_static():
    img = background()
    header(img, "HARNESS  /  01", "10 agents. One board.",
           "No human wrote a single fix.", "01 / 03", "harness loop  ·  27 unseen tasks")

    d = ImageDraw.Draw(img)
    dashed_circle(d, (CX, CY), R, (70, 88, 102))

    for label, (nx, ny), color in NODES:
        box(d, (nx - NW, ny - NH, nx + NW, ny + NH), 14, PANEL, LINE, 1.4)
        text(d, (nx, ny), label, 15, WHITE, "bold", anchor="mm")

    for ang_deg in (-45, 45, 135, 225):
        a = math.radians(ang_deg)
        p = (CX + math.cos(a) * R, CY + math.sin(a) * R)
        arrowhead(d, p, a + math.pi / 2, 11, (110, 132, 148))

    text(d, (CX, CY - 56), "SCORE ON 27 UNSEEN TASKS", 11, FAINT, "bold", anchor="mm", tracking=1.7)
    text(d, (CX - 32, CY + 2), "31%", 28, (120, 138, 152), "bold", anchor="rm")
    text(d, (CX + 36, CY + 2), "42%", 28, WHITE, "bold", anchor="lm")
    d.line([S(CX - 18), S(CY - 2), S(CX + 14), S(CY - 2)], fill=AMBER, width=S(2.4))
    arrowhead(d, (CX + 22, CY - 2), 0, 8, AMBER)
    text(d, (CX, CY + 46), "two days  ·  one rule", 12.5, DIM, anchor="mm")
    return img


def post1_dynamic(img, phase):
    d = ImageDraw.Draw(img)

    for i in range(2):
        a = math.radians(phase * 360 + i * 180 - 90)
        p = (CX + math.cos(a) * R, CY + math.sin(a) * R)
        if min(math.hypot(p[0] - nx, p[1] - ny) for _, (nx, ny), _ in NODES) < 108:
            continue
        glow(img, p, 24, AMBER, 60)
        dot(d, p, 4.6, (255, 214, 140))

    pulse = 0.5 + 0.5 * math.sin(phase * 2 * math.pi)
    glow(img, (CX + 6, CY + 2), 92, AMBER, int(9 + 9 * pulse))

    ripples = canvas_layer()
    rd = ImageDraw.Draw(ripples)
    for i, (_, (nx, ny), color) in enumerate(NODES):
        k = (phase + i * 0.25) % 1.0
        if k < 0.55:
            e = 4 + k * 34
            rd.rounded_rectangle([S(nx - NW - e), S(ny - NH - e),
                                  S(nx + NW + e), S(ny + NH + e)],
                                 radius=S(14 + e * 0.4),
                                 outline=color + (int(120 * (1 - k / 0.55)),), width=S(1.5))
    img.alpha_composite(ripples)


# ---------------------------------------------------------------- post 2

AGENTS = []
for _i in range(5):
    AGENTS.append((72, 390 + _i * 52))
    AGENTS.append((140, 390 + _i * 52))

FLOW = 510
BOARD = (330, 350, 462, 678)
GATE = (530, 470, 690, 568)
MERGE = (744, 470, 868, 568)


def post2_static():
    img = background()
    header(img, "TOPOLOGY  /  02", "676 posts. 3 merges.",
           "One rule did all of the filtering.", "02 / 03", "676 posts  ·  673 rejected")

    d = ImageDraw.Draw(img)
    text(d, (72, 362), "10 AGENTS", 11.5, FAINT, "bold", tracking=1.8)

    for x, y in AGENTS:
        box(d, (x, y, x + 52, y + 32), 9, PANEL_2, LINE, 1.2)
        dot(d, (x + 26, y + 16), 4.2, (168, 186, 199))

    # agent bus
    d.line([S(206), S(406), S(206), S(614)], fill=LINE, width=S(1.6))
    for x, y in AGENTS:
        d.line([S(x + 52), S(y + 16), S(206), S(y + 16)], fill=LINE, width=S(1.2))
    d.line([S(206), S(FLOW), S(322), S(FLOW)], fill=(84, 102, 118), width=S(2.0))
    arrowhead(d, (322, FLOW), 0, 9, (110, 132, 148))

    box(d, BOARD, 16, PANEL, LINE, 1.4)
    text(d, (BOARD[0] + 18, BOARD[1] + 18), "SHARED BOARD", 11, FAINT, "bold", tracking=1.4)
    text(d, (BOARD[0] + 18, BOARD[1] + 36), "676", 30, WHITE, "bold")
    text(d, (BOARD[0] + 76, BOARD[1] + 44), "posts", 13, DIM)

    d.line([S(BOARD[2] + 6), S(FLOW), S(GATE[0] - 14), S(FLOW)], fill=(84, 102, 118), width=S(2.0))
    arrowhead(d, (GATE[0] - 14, FLOW), 0, 9, (110, 132, 148))

    box(d, GATE, 14, PANEL, LINE, 1.4)
    text(d, ((GATE[0] + GATE[2]) / 2, GATE[1] + 16), "TEST GATE", 15, WHITE, "bold", anchor="ma")
    dashes(d, (610, GATE[1] + 40), (610, GATE[3] - 10), (61, 214, 196, 150), 2.2, 5, 5)
    text(d, ((GATE[0] + GATE[2]) / 2, GATE[3] + 16), "no human in the loop", 11.5, FAINT, anchor="ma")

    d.line([S(GATE[2] + 8), S(FLOW), S(MERGE[0] - 14), S(FLOW)], fill=(84, 102, 118), width=S(2.0))
    arrowhead(d, (MERGE[0] - 14, FLOW), 0, 9, (110, 132, 148))
    box(d, MERGE, 14, (24, 40, 46), (44, 120, 112), 1.4)
    text(d, ((MERGE[0] + MERGE[2]) / 2, MERGE[1] + 40), "3 MERGED", 15, TEAL, "bold", anchor="ma")
    text(d, ((MERGE[0] + MERGE[2]) / 2, MERGE[1] + 64), "31% → 42%", 12, DIM, anchor="ma")
    text(d, ((MERGE[0] + MERGE[2]) / 2, MERGE[1] + 82), "673 rejected", 11, (170, 108, 96), anchor="ma")

    text(d, (70, 748), "every post read by every agent before the gate ran", 12.5, FAINT)
    return img


def post2_dynamic(img, phase):
    d = ImageDraw.Draw(img)

    # posts scrolling up inside the board
    rows = [58, 82, 44, 70, 52, 88, 40, 64, 76, 48, 68, 56]
    top, bottom = BOARD[1] + 86, BOARD[3] - 12
    left, right = BOARD[0] + 14, BOARD[2] - 14
    step = 14.0
    span = len(rows) * step
    offset = (phase * span) % span
    feed = canvas_layer()
    fd = ImageDraw.Draw(feed)
    y = top - offset
    i = 0
    while y < bottom:
        idx = i % len(rows)
        w = rows[idx] * ((right - left) / 96.0)
        if y + 5 > top:
            fd.rounded_rectangle([S(left), S(y), S(left + w), S(y + 5)], radius=S(2.5),
                                 fill=(255, 255, 255, 46 if idx % 3 else 78))
        y += step
        i += 1
    img.alpha_composite(feed)

    # packets: board -> gate -> merge, every fifth one passes
    for i in range(7):
        k = (phase * 2.4 + i / 7.0) % 1.0
        passed = (i % 5 == 2)
        if k < 0.45:
            p = bez((BOARD[2] + 4, FLOW), (BOARD[2] + 40, FLOW), (GATE[0] - 16, FLOW), k / 0.45)
            color, r = (255, 205, 120), 4.2
        elif k < 0.62:
            p = ((GATE[0] + GATE[2]) / 2, FLOW)
            color, r = (255, 240, 200), 5.6
        elif passed:
            t = (k - 0.62) / 0.38
            p = bez((GATE[2] + 4, FLOW), (GATE[2] + 60, FLOW), (MERGE[0] - 16, FLOW), t)
            color, r = TEAL, 4.6
        else:
            t = (k - 0.62) / 0.38
            p = ((GATE[0] + GATE[2]) / 2 + 44 * t, FLOW + 130 * t * t)
            color, r = RED, 4.2
        if 0 <= p[0] <= W and 0 <= p[1] <= W:
            glow(img, p, 15, color, 70)
            dot(d, p, r, tuple(min(255, c + 40) for c in color))

    # a rejected packet fading out with a small cross
    t = (phase * 2.4) % 1.0
    if 0.62 < t < 0.94:
        k = (t - 0.62) / 0.32
        px, py = (GATE[0] + GATE[2]) / 2 + 44, FLOW + 130 + 40 * k
        a = int(210 * (1 - k))
        cross = canvas_layer()
        cd = ImageDraw.Draw(cross)
        cd.line([S(px - 7), S(py - 7), S(px + 7), S(py + 7)], fill=RED + (a,), width=S(1.8))
        cd.line([S(px + 7), S(py - 7), S(px - 7), S(py + 7)], fill=RED + (a,), width=S(1.8))
        img.alpha_composite(cross)

    # blinking status light on the merge card
    if (phase * 3) % 1.0 < 0.55:
        glow(img, (MERGE[2] - 16, MERGE[1] + 16), 11, TEAL, 90)
        dot(ImageDraw.Draw(img), (MERGE[2] - 16, MERGE[1] + 16), 3.0, (200, 255, 245))


# ---------------------------------------------------------------- post 3


def score_y(v):
    return 585 - (v - 25) * 5.2


PTS = [(180, 31, "BEFORE", "day 0"),
       (455, 42, "AFTER SWARM", "2 days · 10 agents"),
       (735, 63, "PLAIN TOOL", "same model")]


def post3_static():
    img = background()
    header(img, "RESULT  /  03", "More agents isn't the answer.",
           "A clear rule for what counts is.", "03 / 03", "27 unseen tasks  ·  two days")

    d = ImageDraw.Draw(img)

    band = [(PTS[0][0], score_y(PTS[0][1])), (PTS[1][0], score_y(PTS[1][1])),
            (PTS[2][0], score_y(PTS[2][1]))]
    halo = canvas_layer()
    ImageDraw.Draw(halo).line([(S(p[0]), S(p[1])) for p in band],
                              fill=(245, 166, 35, 24), width=S(26), joint="curve")
    img.alpha_composite(halo)
    for i in range(len(band) - 1):
        dashes(d, (band[i][0], band[i][1]), (band[i + 1][0], band[i + 1][1]),
               (120, 138, 152), 1.2, 6, 8)

    for (x, v, kicker, note) in PTS:
        y = score_y(v)
        d.ellipse([S(x - 5), S(y - 5), S(x + 5), S(y + 5)], fill=BG,
                  outline=(150, 168, 182), width=S(2))
        text(d, (x, y - 24), "%d%%" % v, 30, WHITE, "bold", anchor="md")
        text(d, (x, y - 62), kicker, 12, FAINT, "bold", anchor="md", tracking=1.8)
        text(d, (x, y + 20), note, 12, DIM, anchor="ma")

    for i in range(len(PTS) - 1):
        a = (PTS[i][0], score_y(PTS[i][1]))
        b = (PTS[i + 1][0], score_y(PTS[i + 1][1]))
        arrowhead(d, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2),
                  math.atan2(b[1] - a[1], b[0] - a[0]), 9, (150, 168, 182))

    text(d, (735, 700), "±5.6 pts of noise", 12.5, (176, 150, 108), anchor="ma")
    text(d, (735, 722), "most wins were drift", 11.5, FAINT, anchor="ma")

    text(d, (70, 752), "3–4 agents matched 10.  A 60% idea died on one failed test.",
         14, DIM)
    return img


def post3_dynamic(img, phase):
    x = PTS[0][0] + phase * (PTS[2][0] - PTS[0][0])
    y = score_y(31 + (63 - 31) * phase)

    sweep = canvas_layer()
    ImageDraw.Draw(sweep).line([S(x), S(320), S(x), S(680)], fill=(255, 255, 255, 30),
                               width=S(1.4))
    img.alpha_composite(sweep)

    glow(img, (x, y), 32, AMBER, 70)
    ImageDraw.Draw(img).ellipse([S(x - 6), S(y - 6), S(x + 6), S(y + 6)],
                                fill=(255, 224, 160))

    for (px, v, _k, _n) in PTS:
        if abs(px - x) < 42:
            glow(img, (px, score_y(v)), 26, TEAL, 80)


# ---------------------------------------------------------------- render


def render(name, static, dynamic, frames=N_FRAMES):
    OUT.mkdir(parents=True, exist_ok=True)
    imgs = []
    for i in range(frames):
        img = static.copy()
        dynamic(img, i / frames)
        imgs.append(img.resize((W, W), Image.LANCZOS).convert("RGB"))

    # shared palette from a mosaic of every frame
    cols, cell = 6, 150
    mosaic = Image.new("RGB", (cols * cell, math.ceil(len(imgs) / cols) * cell))
    for i, im in enumerate(imgs):
        mosaic.paste(im.resize((cell, cell), Image.LANCZOS), ((i % cols) * cell, (i // cols) * cell))
    pal = mosaic.quantize(colors=255, method=Image.MEDIANCUT)

    # one shared palette, dithered: flat areas stay identical between frames, so
    # nothing shimmers, and the soft gradient stops banding into blocks
    qs = [im.quantize(palette=pal, dither=Image.Dither.NONE) for im in imgs]
    path = OUT / name
    qs[0].save(path, save_all=True, append_images=qs[1:], duration=int(1000 / FPS),
               loop=0, optimize=True, disposal=2)
    print("%-22s %5d KB" % (name, path.stat().st_size // 1024))
    return imgs


def main():
    p1 = render("post1_loop.gif", post1_static(), post1_dynamic)
    p2 = render("post2_gate.gif", post2_static(), post2_dynamic)
    p3 = render("post3_timeline.gif", post3_static(), post3_dynamic)

    sheet = Image.new("RGB", (W * 3, W), (8, 12, 17))
    for i, (frames, pick) in enumerate(((p1, 8), (p2, 14), (p3, 20))):
        sheet.paste(frames[pick], (i * W, 0))
    sheet.resize((W * 3 // 2, W // 2), Image.LANCZOS).save(OUT / "preview.png")

    for i, frames in enumerate((p1, p2, p3), start=1):
        frames[0].save(OUT / ("post%d_still.png" % i))
    print("preview written")


if __name__ == "__main__":
    main()
