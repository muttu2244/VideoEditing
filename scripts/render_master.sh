#!/usr/bin/env bash
# Build the publish master from input/final.mp4 + out/captions.ass + the end card.
#
# Audio: source measured -21.92 LUFS / -1.35 dBTP / LRA 4.40 (loudnorm pass 1).
# Those measured values are fed to pass 2 below so the master lands on -14 LUFS
# instead of loudnorm guessing on a second pass.
set -euo pipefail
cd /c/Projects/VideoEditing

CHROME="/c/Program Files/Google/Chrome/Application/chrome.exe"
TMPU="$(cygpath -m /tmp)/chrome-endcard2"

echo "[1/5] end card png"
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --force-device-scale-factor=1 \
  --window-size=1920,1080 --user-data-dir="$TMPU" \
  --screenshot="C:\\Projects\\VideoEditing\\out\\endcard.png" \
  "file:///C:/Projects/VideoEditing/scripts/endcard.html" 2>&1 \
  | grep -viE "extension|registry" || true
rm -rf "$TMPU"

echo "[2/5] end card clip (4s, silent, fade in)"
ffmpeg -hide_banner -loglevel error -y -loop 1 -framerate 25 -i out/endcard.png \
  -f lavfi -i anullsrc=r=48000:cl=stereo -t 4 \
  -vf "fade=t=in:st=0:d=0.45,format=yuv420p" \
  -c:v libx264 -preset medium -crf 18 -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -shortest out/endcard.mp4

echo "[3/5] main body: burn captions + master audio"
ffmpeg -hide_banner -loglevel error -y -i input/final.mp4 \
  -vf "ass=out/captions.ass" \
  -af "highpass=f=70,loudnorm=I=-14:TP=-1.0:LRA=11:measured_I=-21.92:measured_TP=-1.35:measured_LRA=4.40:measured_thresh=-32.46:offset=0.91:linear=false,aresample=48000" \
  -c:v libx264 -preset medium -crf 18 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 -ac 2 \
  -movflags +faststart out/_body.mp4

echo "[4/5] concat body + end card"
cat > out/_concat.txt <<EOF
file 'C:/Projects/VideoEditing/out/_body.mp4'
file 'C:/Projects/VideoEditing/out/endcard.mp4'
EOF
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i out/_concat.txt -c copy \
  -movflags +faststart out/final-master.mp4

echo "[5/5] verify"
ffprobe -v error -show_entries format=duration,size \
  -show_entries stream=codec_name,width,height,r_frame_rate,channels,sample_rate \
  -of default=noprint_wrappers=1 out/final-master.mp4
ffmpeg -hide_banner -nostats -i out/final-master.mp4 -map 0:a -af "ebur128=peak=true" -f null - 2>&1 | tail -12
echo "DONE"
