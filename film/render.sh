#!/bin/bash
# One-command offline film build on Apple silicon after installing Python dependencies.
set -euo pipefail
cd "$(dirname "$0")/.."
D=private/cinema
mkdir -p "$D"
swiftc -O film/Metal.swift -o "$D/renderer"
plate() {
    local scene=$1 frames=$2 rays=$3 name=$4 profile=$5
    "$D/renderer" 1920 900 0 "$frames" "$rays" "$scene" |
        ffmpeg -nostdin -loglevel error -y -f rawvideo -pixel_format rgba -s 1920x900 -framerate 24 -i - \
        -c:v prores_ks -profile:v "$profile" -threads 8 -pix_fmt yuv422p10le "$D/$name.mov"
}
plate relay 2016 24 machine 3
plate city 144 8 city 2
plate gym 60 128 gym 3
python film/foil.py
plate card 60 24 card 3
python film/evidence.py
ffmpeg -nostdin -loglevel error -y -i film/narration.flac -ac 2 -ar 48000 "$D/voice.wav"
python film/score.py
python film/roomtone.py
bash film/mix.sh
python film/poster.py
python film/captions.py
python film/edit.py
python film/verify.py
