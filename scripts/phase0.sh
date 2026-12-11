#!/usr/bin/env bash
# Phase 0 + Phase 1 in one go.
#
#   1. transcribe everything in input/  -> out/transcript.json + transcript.md
#   2. measure everything in reference/ -> style-notes.md + style-frames/*.jpg
#
# Extra args are passed to the transcriber, e.g.
#   scripts/phase0.sh --model small --language en
set -euo pipefail
cd "$(dirname "$0")/.."

PY=".venv/Scripts/python.exe"
[ -x "$PY" ] || PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "Python env missing. Create it with:"
  echo "  python -m venv .venv && .venv/Scripts/python.exe -m pip install faster-whisper"
  exit 1
fi

echo "== Phase 0: transcribe voiceover =="
"$PY" scripts/transcribe.py "$@"

echo
echo "== Phase 1: measure reference =="
"$PY" scripts/measure_reference.py

echo
echo "Read out/transcript.md (check for missing words) and style-notes.md."
echo "Next: pick 3 style looks, then a storyboard. Nothing gets built before you approve it."
