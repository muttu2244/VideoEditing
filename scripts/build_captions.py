"""Build broadcast-ready captions from the word-level transcript.

Fixes the ASR mishearings that matter, then rebuilds cues from the real word
timings (not from Whisper's sentence guesses) so the text lands on the audio.

Whisper's words arrive with a leading space (e.g. " most"), so every word is
stripped first -- otherwise the fixes miss and the text gets double spaces.

Cues follow sentences, fall back to commas, then to a plain char budget, so a
line never starts with an orphan word. Long lines are balanced rather than
filled greedily.

Writes: out/captions.srt, out/captions.vtt, out/captions.ass
"""

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Whisper heard these wrong. One-to-one, so timings stay valid.
WORD_FIXES = {
    "KiVee": "KV",
    "Kivee": "KV",
    "kiVee": "KV",
    "eye": "AI",       # "an eye assistant" -> "an AI assistant"
    "buy": "by",       # "faster token, buy token" -> "faster token, by token"
}

# Applied to finished cue text, where a single word is not the right unit.
PHRASE_FIXES = [
    ("fast-large language model", "fast large language model"),
    ("token, by token generation", "token-by-token generation"),
]

MAX_CHARS = 36          # per line
MAX_LINES = 2           # so 72 chars per cue
BUDGET = MAX_CHARS * MAX_LINES
MAX_CUE_DUR = 6.0
SENTENCE_END = ".?!"
NO_SPACE_BEFORE = ",.!?:;)]}%'-"


def clean_words(raw):
    return [{"word": WORD_FIXES.get(w["word"].strip(), w["word"].strip()),
             "start": w["start"], "end": w["end"]} for w in raw]


def join_words(words):
    text = ""
    for w in words:
        t = w["word"]
        if not text:
            text = t
        elif t[:1] in NO_SPACE_BEFORE or t.startswith("'"):
            text += t
        else:
            text += " " + t
    return text


def span(words):
    return words[-1]["end"] - words[0]["start"]


def build_cues(words):
    """Fill each cue as far as it fits, then pull back to a good break point.

    Fitting is checked against the real wrap() output, not a char count, so a
    cue can never come out three lines long. Among the words that fit, a break
    at punctuation is preferred -- that is what stops "Today," being stranded
    as its own cue.
    """
    groups, i, n = [], 0, len(words)
    while i < n:
        cur, j = [], i
        while j < n:
            trial = cur + [words[j]]
            if len(join_words(trial)) > BUDGET or span(trial) > MAX_CUE_DUR:
                break
            cur, j = trial, j + 1
        if not cur:
            cur, j = [words[i]], i + 1
        while len(cur) > 1 and len(wrap(join_words(cur))) > MAX_LINES:
            cur, j = cur[:-1], j - 1

        cut = len(cur)
        for k in range(len(cur) - 1, max(len(cur) // 2 - 1, 0), -1):
            if cur[k]["word"][-1:] in ".?!:;,":
                cut = k + 1
                break
        groups.append(cur[:cut])
        i += cut

    out = []
    for i, g in enumerate(groups):
        text = join_words(g)
        for a, b in PHRASE_FIXES:
            text = text.replace(a, b)
        start, end = g[0]["start"], g[-1]["end"] + 0.10
        if i + 1 < len(groups):
            end = min(end, groups[i + 1][0]["start"] - 0.04)
        out.append({"start": start, "end": max(end, start + 0.30), "text": text})
    return out


def wrap(text, limit=MAX_CHARS):
    """Balanced wrapping: avoid a one-word orphan on the second line."""
    if len(text) <= limit:
        return [text]
    words = text.split()
    best = None
    for i in range(1, len(words)):
        l1, l2 = " ".join(words[:i]), " ".join(words[i:])
        if len(l1) <= limit and len(l2) <= limit:
            # Break at punctuation first, then balance the two lines.
            clean_break = words[i - 1][-1:] in ".?!:;,"
            score = (0 if clean_break else 1, abs(len(l1) - len(l2)))
            if best is None or score < best[0]:
                best = (score, [l1, l2])
    if best:
        return best[1]
    lines, line = [], ""
    for w in words:
        cand = w if not line else line + " " + w
        if len(cand) <= limit:
            line = cand
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def ts_srt(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return "%02d:%02d:%02d,%03d" % (h, m, int(s), round((s - int(s)) * 1000))


def ts_ass(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return "%d:%02d:%05.2f" % (h, m, s)


ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Caption,Segoe UI,44,&H00FFFFFF,&H000000FF,&H00101010,&H80000000,-1,0,0,0,100,100,1,0,1,3,1,2,160,160,64,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default=str(ROOT / "out" / "transcript.json"))
    ap.add_argument("--out-dir", default=str(ROOT / "out"))
    args = ap.parse_args()

    data = json.loads(Path(args.json).read_text(encoding="utf-8"))
    cues = build_cues(clean_words(data["words"]))
    for c in cues:
        c["lines"] = wrap(c["text"])

    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    srt, ass, vtt = [], [ASS_HEADER], ["WEBVTT", ""]
    for i, c in enumerate(cues, 1):
        joined = "\n".join(c["lines"])
        srt.append("%d\n%s --> %s\n%s\n" % (i, ts_srt(c["start"]), ts_srt(c["end"]), joined))
        ass.append("Dialogue: 0,%s,%s,Caption,,0,0,0,,%s\n" % (
            ts_ass(c["start"]), ts_ass(c["end"]), "\\N".join(c["lines"])))
        vtt.append("%d\n%s --> %s\n%s\n" % (
            i, ts_srt(c["start"]).replace(",", "."), ts_srt(c["end"]).replace(",", "."), joined))

    (out / "captions.srt").write_text("".join(srt), encoding="utf-8")
    (out / "captions.vtt").write_text("\n".join(vtt), encoding="utf-8")
    (out / "captions.ass").write_text("".join(ass), encoding="utf-8")

    longest = max(cues, key=lambda c: c["end"] - c["start"])
    orphans = sum(1 for c in cues if len(c["lines"]) == 2 and len(c["lines"][1].split()) == 1)
    print("cues            : %d" % len(cues))
    print("longest cue     : %.2fs  (%s)" % (
        longest["end"] - longest["start"], longest["text"][:44]))
    print("longest line    : %d chars (budget %d)" % (
        max((len(l) for c in cues for l in c["lines"]), default=0), MAX_CHARS))
    print("cues over %d lines: %d" % (MAX_LINES, sum(1 for c in cues if len(c["lines"]) > MAX_LINES)))
    print("1-word 2nd lines: %d" % orphans)
    print("overlapping cues: %d" % sum(1 for a, b in zip(cues, cues[1:]) if a["end"] > b["start"]))
    print("gaps over 1.5s  : %d" % sum(1 for a, b in zip(cues, cues[1:]) if b["start"] - a["end"] > 1.5))
    print("double spaces   : %d" % sum(1 for c in cues if "  " in c["text"]))
    print("unfixed ASR     : %d" % sum(1 for c in cues if any(
        k in c["text"] for k in ("KiVee", "an eye", " buy ", "fast -large"))))
    print("wrote           :", out / "captions.srt", "+ .vtt + .ass")


if __name__ == "__main__":
    main()
