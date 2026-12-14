# The Relay

An 84-second short built from the [direction](PROMPT.md), seven actual Notte recordings and the dashboard capture. The electric signal is a metaphor. The test card and letter are illustrations of the sandbox fixtures. The trial times, IDs, decisions and benchmark are read from [the run ledger](../docs/data.json). Use this directory and the ledger from the same commit to reproduce the film.

## Rebuild

Tested on an M3 Max with Xcode Command Line Tools, Metal, macOS system fonts, FFmpeg, uv and Python 3.12. The build uses the recorded narration, so it needs no provider keys.

```sh
# From the repository root
uv venv --python 3.12 private/cinema/env
source private/cinema/env/bin/activate
uv pip install numpy scipy pillow opencv-python-headless
bash film/render.sh
```

The result is `ChorePilot.mp4` with [English captions](ChorePilot.en.srt) available separately. The render writes intermediate footage and audio to `private/cinema`. The script overwrites earlier local renders.

## How the shots work

- [Metal.swift](Metal.swift) runs four compute shaders offscreen. [City](city.metal) sets the story in a lit apartment. [Relay](relay.metal) uses signed distance fields to model the rails, forked signals, lock, outcome lights and logo. [Gym](gym.metal) creates the weight rack. [Card](card.metal) photographs a test card with a [procedural foil pattern](foil.py).
- [Evidence](evidence.py) typesets the cancellation email from the [Pixelforge scenario](https://github.com/traceroot-ai/personal-agent-bench/blob/9a4d60c39bae234280f40799a449451e3b5406f9/scenarios/dispute-charge-after-cancellation.yaml) and renders it as a letter under slatted light.
- [Edit](edit.py) projects the session recordings onto moving planes. The edit crops, retimes and color grades the footage. Trial durations shown are recorded wall times. The TraceRoot insert is typeset from the verified failed click. The browser recordings use their original presentation timestamps, including holds.
- [Score](score.py) synthesizes the instruments, mechanical cues and reverberation. [Room tone](roomtone.py) adds rain, electrical hum, paper and metal. [Mix](mix.sh) reduces the music under speech.
- [Narration](narration.py) generated the voice with ElevenLabs. [Phrase timings](voice.json) and the original lossless voice take are included. Optionally rerun the narration script with requests installed and ELEVENLABS_API_KEY in the environment. This uses credits and produces a new performance.
- [Verify](verify.py) decodes the full export and checks the numbers and evidence against the sandbox run ledger.
