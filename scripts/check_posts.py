"""Read back the three GIFs: frame count, timing, and a mid-loop still each."""

from PIL import Image

OUT = "out/posts/"

for name, pick, still in (("post1_loop.gif", 7, "_f1.png"),
                          ("post2_gate.gif", 13, "_f2.png"),
                          ("post3_timeline.gif", 21, "_f3.png")):
    im = Image.open(OUT + name)
    print("%-18s %s frames=%d duration=%s loop=%s" %
          (name, im.size, im.n_frames, im.info.get("duration"), im.info.get("loop")))
    im.seek(pick)
    im.convert("RGB").save(OUT + still)
