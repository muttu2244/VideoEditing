"""Cut the figures out of the LinkedIn post PDF as standalone slide images.

The PDF is three A4 pages of prose with four charts and one callout box inside
rounded cards. Each card's border was measured at 300 dpi, so the crops below
are the cards themselves -- no prose, no page margins, nothing to re-lay-out.

Writes out/new/post/slides/*.png and prints each crop's aspect ratio so
scripts/build_post_video.py can fit them without letterboxing surprises.
"""

import sys
from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
POST = ROOT / "out" / "new" / "post"
DPI = 300

# (name, page, x0, y0, x1, y1) in 300-dpi pixels
CARDS = [
    ("s1_score_bars", 0, 140, 838, 2410, 2130),     # score on 27 unseen tasks
    ("s2_score_grey", 1, 141, 140, 2408, 1085),     # same score, plain bars
    ("s3_proposed_merged", 1, 141, 1739, 2408, 2685),  # proposed vs merged
    ("s4_posts_grid", 2, 140, 159, 2410, 1450),     # 676 posts . 27 . 3
    ("s5_table", 2, 140, 1590, 2400, 2480),         # the measurements table
]

# the closing callout is 7:1 on the page and unreadable at panel size, so the
# same sentence is laid out again at slide size (see make_takeaway)
TAKEAWAY_LABEL = "Important"
TAKEAWAY = ('More agents is not the answer. A clear rule for what counts as "done" '
            'matters more than the number of workers.')


def make_takeaway(dst):
    from PIL import Image, ImageDraw, ImageFont

    W = 1400
    small = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 30)
    body = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 46)

    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    words, lines, line = TAKEAWAY.split(), [], ""
    for word in words:
        trial = (line + " " + word).strip()
        if probe.textlength(trial, font=body) > W - 190:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)

    H = 150 + 62 * len(lines) + 70
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([30, 30, W - 30, H - 30], radius=18,
                        fill=(239, 246, 236), outline=(201, 220, 192), width=3)
    d.text((72, 78), TAKEAWAY_LABEL, font=small, fill=(46, 125, 50))

    y = 152
    for text in lines:
        d.text((72, y), text, font=body, fill=(31, 41, 51))
        y += 62

    im.save(dst / "s6_takeaway.png")
    print("%-20s %4dx%-4d  aspect %.3f (drawn)" % ("s6_takeaway", W, H, W / H))


def main():
    import pymupdf

    doc = pymupdf.open(str(ROOT / "linkedinpost.pdf"))
    dst = POST / "slides"
    dst.mkdir(parents=True, exist_ok=True)

    pages = {}
    for i in range(len(doc)):
        pix = doc[i].get_pixmap(dpi=DPI)
        path = POST / ("page%02d.png" % i)
        pix.save(str(path))
        pages[i] = path

    make_takeaway(dst)

    for name, page, x0, y0, x1, y1 in CARDS:
        im = cv2.imread(str(pages[page]))
        if im is None:
            sys.exit("could not read %s" % pages[page])
        crop = im[y0:y1, x0:x1]
        out = dst / (name + ".png")
        cv2.imwrite(str(out), crop)
        h, w = crop.shape[:2]
        print("%-20s %4dx%-4d  aspect %.3f" % (name, w, h, w / h))
    print("wrote", dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
