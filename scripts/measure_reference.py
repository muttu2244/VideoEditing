#!/usr/bin/env python3
"""Phase 1 -- Measure reference videos instead of just watching them.

For every video in reference/ this writes real numbers to style-notes.md:
duration, resolution, fps, cut count, shot lengths, transition density,
audio loudness, dominant hex colours, plus 6-10 key frames per video
saved in style-frames/.

Usage:
    .venv/Scripts/python.exe scripts/measure_reference.py
    .venv/Scripts/python.exe scripts/measure_reference.py --threshold 0.35 --frames 10
"""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REF_DIR = ROOT / "reference"
OUT_FRAMES = ROOT / "style-frames"
NOTES = ROOT / "style-notes.md"
VIDEO_EXT = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpg", ".mpeg"}


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def probe(path):
    """Return (width, height, fps, duration, has_audio, codec)."""
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json",
         "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True,
    )
    if p.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {path.name}: {p.stderr.strip()[:300]}")
    data = json.loads(p.stdout or "{}")
    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        raise RuntimeError(f"{path.name}: no video stream")
    num, _, den = (v.get("avg_frame_rate") or "0/1").partition("/")
    try:
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    duration = None
    for src in (v.get("duration"), data.get("format", {}).get("duration")):
        try:
            duration = float(src)
            break
        except (TypeError, ValueError):
            continue
    return (int(v.get("width") or 0), int(v.get("height") or 0), round(fps, 3),
            duration, a is not None, v.get("codec_name") or "?")


def detect_cuts(path, threshold):
    """Scene-change timestamps via ffmpeg's scene score."""
    # -vf, not -filter_complex: an unlabelled complex graph renders nothing and
    # silently reports zero cuts. metadata=print to stdout carries pts_time.
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-vf", f"select='gt(scene,{threshold})',metadata=print:file=-",
         "-an", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace",
    )
    # ffmpeg prints "frame:0    pts:30720   pts_time:2" on one line, so the
    # timestamp has to be found inside the line, not at its start.
    cuts = [float(v) for v in re.findall(r"pts_time:([0-9.]+)", p.stdout or "")]
    return sorted(cuts)


def shot_stats(cuts, duration):
    """Shot lengths in seconds and frames."""
    marks = [0.0] + [c for c in cuts if c] + ([duration] if duration else [])
    lengths = [round(b - a, 3) for a, b in zip(marks, marks[1:]) if b - a > 0.001]
    if not lengths:
        return lengths, {}
    ordered = sorted(lengths)
    mid = len(ordered) // 2
    median = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    return lengths, {
        "count": len(lengths),
        "avg": round(sum(lengths) / len(lengths), 2),
        "median": round(median, 2),
        "min": round(min(lengths), 2),
        "max": round(max(lengths), 2),
    }


def dominant_colours(path, top=6):
    """Bucket a downscaled frame stream into hex colours (no PIL needed)."""
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
         "-vf", "fps=1,scale=48:48:flags=area,format=rgb24",
         "-f", "rawvideo", "-"],
        capture_output=True,
    )
    buf = p.stdout or b""
    counts = Counter()
    # round each channel to 16 levels so near-identical pixels collapse
    for i in range(0, len(buf) - 2, 3):
        counts[(buf[i] // 16, buf[i + 1] // 16, buf[i + 2] // 16)] += 1
    total = sum(counts.values()) or 1
    out = []
    for (r, g, b), n in counts.most_common(top):
        out.append({
            "hex": "#%02x%02x%02x" % (r * 16 + 8, g * 16 + 8, b * 16 + 8),
            "pct": round(100 * n / total, 1),
        })
    return out


def loudness(path):
    """Integrated LUFS via ffmpeg ebur128."""
    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
        capture_output=True, text=True, errors="replace",
    )
    text = (p.stderr or "")
    marker = text.rfind("Integrated loudness:")
    if marker == -1:
        return None
    tail = text[marker:marker + 300]
    for line in tail.splitlines():
        if "I:" in line and "LUFS" in line:
            return line.split("I:")[1].strip()
    return None


def extract_frames(path, times, stem, count):
    """Grab evenly spread (or cut-anchored) key frames into style-frames/."""
    made = []
    for idx, t in enumerate(times[:count], start=1):
        dest = OUT_FRAMES / f"{stem}_{idx:02d}.jpg"
        r = run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                 "-ss", f"{max(t, 0):.3f}", "-i", str(path),
                 "-frames:v", "1", "-q:v", "3", str(dest)])
        if r.returncode == 0 and dest.exists():
            made.append((dest.name, round(t, 2)))
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--threshold", type=float, default=0.3, help="scene-change sensitivity (0-1)")
    ap.add_argument("--frames", type=int, default=8, help="key frames per video (6-10 ideal)")
    ap.add_argument("--dir", default=None, help="folder to measure (default: reference/)")
    ap.add_argument("--notes", default=None, help="output markdown path (default: style-notes.md)")
    args = ap.parse_args()

    ref_dir = Path(args.dir) if args.dir else REF_DIR
    if not ref_dir.is_absolute():
        ref_dir = ROOT / ref_dir
    notes_path = Path(args.notes) if args.notes else NOTES
    if not notes_path.is_absolute():
        notes_path = ROOT / notes_path

    videos = sorted(p for p in ref_dir.glob("*") if p.suffix.lower() in VIDEO_EXT)
    if not videos:
        print(f"No reference videos found. Drop 1-3 videos into: {ref_dir}")
        return 1

    OUT_FRAMES.mkdir(exist_ok=True)
    lines = ["# Style notes -- measured, not eyeballed", ""]
    lines.append(f"Reference files: {len(videos)} | scene threshold: {args.threshold}")
    lines.append("")

    for path in videos:
        print(f"measuring {path.name} ...", flush=True)
        w, h, fps, duration, has_audio, codec = probe(path)
        cuts = detect_cuts(path, args.threshold)
        lengths, stats = shot_stats(cuts, duration)
        colours = dominant_colours(path)
        lufs = loudness(path)
        stem = path.stem.replace(" ", "-")[:40]

        if cuts:
            anchors = [c + 0.15 for c in cuts]
        else:
            anchors = [duration * i / (args.frames + 1) for i in range(1, args.frames + 1)]
        frames = extract_frames(path, anchors, stem, args.frames)

        aspect = "?"
        if w and h:
            ratio = w / h
            aspect = min([(abs(ratio - v), k) for v, k in
                          [(16 / 9, "16:9"), (9 / 16, "9:16"), (1.0, "1:1"), (4 / 5, "4:5"), (4 / 3, "4:3")]])[1]

        lines.append(f"## {path.name}")
        lines.append("")
        lines.append("| property | value |")
        lines.append("| --- | --- |")
        lines.append(f"| file | `{ref_dir.name}/{path.name}` |")
        lines.append(f"| resolution | {w}x{h} ({aspect}) {codec} |")
        lines.append(f"| fps | {fps} |")
        lines.append(f"| duration | {duration:.2f}s |" if duration else "| duration | ? |")
        lines.append(f"| audio | {'yes' if has_audio else 'none'} |")
        if lufs:
            lines.append(f"| integrated loudness | {lufs} |")
        lines.append(f"| cuts detected | {len(cuts)} |")
        if stats:
            lines.append(f"| shot length avg / median | {stats['avg']}s / {stats['median']}s |")
            lines.append(f"| shot length min / max | {stats['min']}s / {stats['max']}s |")
            if fps:
                lines.append(f"| shortest shot | {round(stats['min'] * fps)} frames @ {fps}fps |")
            if duration:
                cps = len(cuts) / duration
                pace = "very fast" if cps > 0.8 else "fast" if cps > 0.45 else "moderate" if cps > 0.2 else "slow"
                lines.append(f"| cut rate | {cps:.2f} cuts/sec ({pace}) |")
        if fps and lengths:
            frames_per_shot = [round(length * fps) for length in lengths]
            lines.append(f"| shots in frames | {', '.join(str(f) for f in frames_per_shot[:24])}"
                         f"{' ...' if len(frames_per_shot) > 24 else ''} |")
        if colours:
            palette = " ".join(f"`{c['hex']}` {c['pct']}%" for c in colours)
            lines.append(f"| dominant colours | {palette} |")
        if cuts:
            shown = ", ".join(f"{c:.2f}" for c in cuts[:30])
            lines.append(f"| cut times | {shown}{' ...' if len(cuts) > 30 else ''} |")
        lines.append("")
        if frames:
            lines.append("Key frames (in `style-frames/`):")
            for name, t in frames:
                lines.append(f"- `{name}` -- at {t}s")
            lines.append("")

    lines.append("## Still to judge by eye")
    lines.append("")
    lines.append("Colours and cuts above are measured. These still need a human look at the frames:")
    lines.append("- font family and weight (zoom into frames)")
    lines.append("- how words appear (word by word / line by line) and letter spacing")
    lines.append("- transition types and how many frames each lasts")
    lines.append("- where the host sits, safe margins, how much frame is empty")
    lines.append("- whooshes and hits on cuts")
    lines.append("")

    notes_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"\nwrote {notes_path}")
    print(f"wrote {len(list(OUT_FRAMES.glob('*.jpg')))} key frames to style-frames/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
