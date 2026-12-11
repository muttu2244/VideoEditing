"""Rebuild the video track from a generated deck that follows the narration.

The source export loops its visuals every 29.88s while the narration runs 262s,
so its pictures run out after the intro. This rebuild does two things:

  0.00 - 12.28  the presenter, live: his real intro footage, cropped out of the
                source's small inset, scaled up and framed as the opening card.
                The plain dark t-shirt rendered in out/wardrobe/presenter.mp4
                (scripts/wardrobe.py) is the only change to that footage --
                same takes, same timing, same framing, same audio.
                Everything after this is slides only -- he is not on screen
                again, because from "today, let's understand..." on he is
                explaining, not introducing himself.

  12.28 - 262   the deck from scripts/deck.py: 40 slides, each cut on a sentence
                boundary of out/transcript.md and written for the line being
                spoken over it.

Audio is the source's own, untouched except for the loudness pass, so the
existing captions in out/captions.ass still line up.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "out"
DECK = OUT / "deck"

TOTAL = 262.00
PRESENTER_END = 12.28
FPS = 25

# Presenter card geometry (matches out/deck/intro_bg.png). The 432x246 crop of
# the source inset that used to happen here now lives in scripts/wardrobe.py.
CARD_X, CARD_Y, CARD_W, CARD_H = 844, 282, 980, 558

# (start, end, slide number) -- boundaries follow out/transcript.md
TIMELINE = [
    (12.28, 18.08, 1),    # imagine asking an AI to continue a sentence
    (18.08, 25.14, 2),    # one token at a time
    (25.14, 30.00, 3),    # every token looks back
    (30.00, 36.00, 4),    # without a cache the past is redone
    (36.00, 43.34, 5),    # the longer the answer, the more repeated work
    (43.34, 47.86, 6),    # a quick look at attention
    (47.86, 55.82, 7),    # each token becomes query, key, value
    (55.82, 66.38, 8),    # ask, locate, carry
    (66.38, 71.64, 9),    # one token in, one new K and V
    (71.64, 78.70, 10),   # earlier tokens don't change
    (78.70, 83.10, 11),   # so keep them -- that is the cache
    (83.10, 93.96, 12),   # next token: compute one, reuse the rest
    (93.96, 99.30, 13),   # nothing is rebuilt
    (99.30, 103.22, 14),  # a long document and a notebook
    (103.22, 111.84, 15), # re-read everything, or keep notes
    (111.84, 116.10, 16), # the cache is those notes
    (116.10, 121.40, 17), # not a copy of the words
    (121.40, 127.44, 18), # 1 - process the prompt
    (127.44, 132.54, 19), # 2 - generate a token
    (132.54, 136.64, 20), # 3 - add it to the cache
    (136.64, 141.20, 21), # 4 - reuse cache + latest
    (141.20, 146.32, 22), # repeat until the answer is complete
    (146.32, 151.70, 23), # faster, token by token
    (151.70, 156.18, 24), # speed you can serve
    (156.18, 159.84, 25), # the cache uses memory
    (159.84, 163.78, 26), # longer conversation, bigger cache
    (163.78, 168.06, 27), # batches and bigger models
    (168.06, 173.98, 28), # less compute, more memory
    (173.98, 180.22, 29), # no single default
    (180.22, 187.88, 30), # dynamic vs static
    (187.88, 192.98, 31), # sliding window
    (192.98, 199.84, 32), # compress or offload
    (199.84, 205.98, 33), # no single best setting
    (205.98, 213.68, 34), # heads share keys and values
    (213.68, 220.24, 35), # grouped query attention
    (220.24, 225.46, 36), # lower memory, quality depends on training
    (225.46, 232.58, 37), # recap: the main idea
    (232.58, 243.32, 38), # cheap to compute, costly to hold
    (243.32, 253.10, 39), # behind every new token
    (253.10, 262.00, 40), # closing: I'm Shivayogi
]


def main():
    # 0 presenter (plain t-shirt), 1 card mask, 2 card bg, 3 source audio
    inputs = ["-i", str(OUT / "wardrobe" / "presenter.mp4")]
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % PRESENTER_END,
               "-i", str(DECK / "mask.png")]
    inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % PRESENTER_END,
               "-i", str(DECK / "intro_bg.png")]
    inputs += ["-i", str(ROOT / "input" / "final.mp4")]

    first_slide_input = 4
    for start, end, idx in TIMELINE:
        inputs += ["-loop", "1", "-framerate", str(FPS), "-t", "%.2f" % (end - start),
                   "-i", str(DECK / ("%02d.png" % idx))]

    parts = []
    # Presenter: crop him out of the source inset, upscale, soften the upscale,
    # then punch the rounded corners with the mask before laying him on the card.
    parts.append(
        "[0:v]trim=start=0:end=%.2f,setpts=PTS-STARTPTS,"
        "scale=%d:%d:flags=lanczos,unsharp=5:5:0.7:5:5:0.0,format=rgba[pv]"
        % (PRESENTER_END, CARD_W, CARD_H))
    parts.append("[1:v]format=gray[mk]")
    parts.append("[pv][mk]alphamerge[pm]")
    parts.append("[2:v][pm]overlay=%d:%d,setsar=1,format=yuv420p[vintro]"
                 % (CARD_X, CARD_Y))

    for n, (start, end, idx) in enumerate(TIMELINE):
        parts.append("[%d:v]scale=1920:1080,setsar=1,format=yuv420p[v%d]"
                     % (first_slide_input + n, n + 1))

    chain = "[vintro]" + "".join("[v%d]" % i for i in range(1, len(TIMELINE) + 1))
    parts.append("%sconcat=n=%d:v=1:a=0[vcat]" % (chain, len(TIMELINE) + 1))
    # relative path: an absolute Windows path puts a ':' inside the filter
    # string, which ffmpeg reads as the start of the ass filter's options
    parts.append("[vcat]ass=out/captions.ass[vout]")
    parts.append(
        "[3:a]highpass=f=70,"
        "loudnorm=I=-14:TP=-1.0:LRA=11:measured_I=-21.92:measured_TP=-1.35:"
        "measured_LRA=4.40:measured_thresh=-32.46:offset=0.91:linear=false,"
        "aresample=48000[aout]")

    cmd = (["ffmpeg", "-hide_banner", "-loglevel", "error", "-y"] + inputs + [
        "-filter_complex", ";".join(parts),
        "-map", "[vout]", "-map", "[aout]",
        "-t", str(TOTAL),
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
        "-movflags", "+faststart", str(OUT / "_body.mp4"),
    ])
    print(" ".join(cmd)[:300] + " ...")
    subprocess.run(cmd, check=True, cwd=str(ROOT))
    print("body written:", OUT / "_body.mp4")

    # Join through MPEG-TS: concat-demuxing two MP4s with -c copy left the
    # end-card frames stacked on one timestamp. TS carries the parameter sets
    # and rewrites the timestamps, so the join lands cleanly.
    body_ts = OUT / "_body.ts"
    end_ts = OUT / "_endcard.ts"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(OUT / "_body.mp4"), "-c", "copy",
                    "-bsf:v", "h264_mp4toannexb", "-f", "mpegts", str(body_ts)],
                   check=True, cwd=str(ROOT))
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-i", str(OUT / "endcard.mp4"), "-r", str(FPS),
                    "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "fast",
                    "-crf", "18", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
                    "-f", "mpegts", str(end_ts)], check=True, cwd=str(ROOT))
    concat = OUT / "_concat.txt"
    concat.write_text("file '%s'\nfile '%s'\n" % (body_ts.name, end_ts.name), encoding="utf-8")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "concat", "-safe", "0", "-i", str(concat),
                    "-c", "copy", "-bsf:a", "aac_adtstoasc", "-movflags", "+faststart",
                    str(OUT / "final-master.mp4")], check=True, cwd=str(ROOT))
    print("master written:", OUT / "final-master.mp4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
