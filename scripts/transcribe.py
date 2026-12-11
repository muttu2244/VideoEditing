#!/usr/bin/env python3
"""Phase 0 -- Transcribe the voiceover locally, word by word.

Writes transcript.json (segments + word timestamps, the spine of every
later cut and text reveal) and transcript.md (readable, for your check),
plus a plain word/duration summary so a missing word is obvious.

Usage:
    .venv/Scripts/python.exe scripts/transcribe.py
    .venv/Scripts/python.exe scripts/transcribe.py input/voiceover.mp3 --model small
    .venv/Scripts/python.exe scripts/transcribe.py --model medium --language en
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".mp4", ".mov", ".mkv", ".webm"}


def find_input(explicit):
    if explicit:
        p = Path(explicit)
        if not p.is_absolute():
            p = ROOT / p
        if not p.exists():
            sys.exit(f"Not found: {p}")
        return p
    cands = sorted(p for p in (ROOT / "input").glob("*") if p.suffix.lower() in MEDIA_EXT)
    if not cands:
        sys.exit(f"No voiceover found in {(ROOT / 'input')}. Drop voiceover.mp3 in there.")
    if len(cands) > 1:
        audio = [c for c in cands if c.suffix.lower() not in {".mp4", ".mov", ".mkv", ".webm"}]
        if audio:
            cands = audio
    return cands[0]


def decode_16k_mono(path):
    """Decode any media file to 16 kHz mono float32 via the ffmpeg binary.

    Doing this ourselves keeps transcription independent of PyAV's version
    (faster-whisper's own decoder breaks on av>=15) and lets us read mp4/mov.
    """
    import numpy as np

    p = subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-i", str(path),
         "-vn", "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
        capture_output=True,
    )
    if p.returncode != 0 or not p.stdout:
        raise RuntimeError(f"ffmpeg could not decode {path.name}: "
                           f"{(p.stderr or b'').decode(errors='replace').strip()[:300]}")
    return np.frombuffer(p.stdout, dtype="float32").copy()


def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?", help="voiceover or raw clip (defaults to input/)")
    ap.add_argument("--model", default="small",
                    help="tiny | base | small | medium | large-v3 (default small)")
    ap.add_argument("--language", default=None, help="e.g. en -- omit to auto-detect")
    ap.add_argument("--out", default="out", help="output folder")
    args = ap.parse_args()

    src = find_input(args.file)
    out_dir = ROOT / args.out
    out_dir.mkdir(exist_ok=True)
    print(f"transcribing {src.name} with faster-whisper '{args.model}' (first run downloads the model) ...", flush=True)

    audio = decode_16k_mono(src)
    print(f"decoded {len(audio) / 16000:.1f}s of audio", flush=True)

    from faster_whisper import WhisperModel
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio,
        language=args.language,
        word_timestamps=True,
        vad_filter=True,
        beam_size=5,
    )

    seg_rows, md_lines = [], []
    words_all = []
    for seg in segments:
        words = [
            {"word": w.word, "start": round(w.start, 3), "end": round(w.end, 3)}
            for w in (seg.words or [])
        ]
        words_all.extend(words)
        seg_rows.append({
            "id": seg.id,
            "start": round(seg.start, 3),
            "end": round(seg.end, 3),
            "text": seg.text.strip(),
            "words": words,
        })
        md_lines.append(f"**[{fmt(seg.start)} - {fmt(seg.end)}]** {seg.text.strip()}")
        md_lines.append("")

    duration = round(info.duration, 2)
    payload = {
        "source": src.name,
        "language": info.language,
        "language_probability": round(info.language_probability, 3),
        "duration": duration,
        "model": args.model,
        "segments": seg_rows,
        "words": words_all,
    }
    js = out_dir / "transcript.json"
    js.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    spoken = round(words_all[-1]["end"], 2) if words_all else 0.0
    wpm = round(len(words_all) / (spoken / 60), 1) if spoken else 0
    head = [
        "# Transcript",
        "",
        f"Source: `{src.name}`  ",
        f"Language: {info.language} ({info.language_probability:.0%}) | File length: {duration}s | "
        f"Speech ends at {spoken}s",
        f"Words: {len(words_all)} | Segments: {len(seg_rows)} | Pace: {wpm} words/min",
        "",
        "> Read this against your script. Every missing word shows up here before your viewers see it.",
        "",
    ]
    md = out_dir / "transcript.md"
    md.write_text("\n".join(head + md_lines), encoding="utf-8")

    print(f"\n{len(words_all)} words, {len(seg_rows)} segments, speech ends at {spoken}s of {duration}s")
    print(f"wrote {js} and {md}")
    if words_all and duration - spoken > 2.0:
        print(f"NOTE: {(duration - spoken):.1f}s of audio after the last word -- silence, or a missed tail.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
