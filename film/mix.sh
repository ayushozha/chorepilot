#!/bin/bash
set -eu
cd "$(dirname "$0")/../private/cinema"
ffmpeg -y -v error -i voice.wav -i score.wav -i fx.wav -i room.wav -filter_complex '
[0:a]highpass=f=65,asplit=2[vox][key];
[1:a]volume=0.67[m];
[m][key]sidechaincompress=threshold=.035:ratio=2.1:attack=35:release=360:makeup=1[duck];
[2:a]volume=0.92[fx];
[vox][duck][fx][3:a]amix=inputs=4:duration=first:normalize=0,volume=1.23,alimiter=limit=0.86:level=0:latency=1,apad,atrim=duration=84[out]' -map '[out]' -ar 48000 -c:a pcm_s24le master.wav
