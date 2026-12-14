# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "requests"]
# ///
"""Render the 84-second isolated narration and a timecoded transcript.

Requires requests, numpy and ffmpeg. ELEVENLABS_API_KEY is read from the
environment only. Run from the repository root to use the private audio cache.
"""
import base64
import hashlib
import json
import os
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import requests

FILM = Path(__file__).resolve().parent
OUT = FILM.parent / "private/cinema"
CACHE = OUT / "voice-takes"
RATE = 48_000
DURATION = 84
VOICE = "nPczCjzI2devNBz1zQrb"  # Brian
MODEL = "eleven_v4"

# Start, latest end, delivery, lines. The empty space belongs to the machine.
CUES = [
    (0.66, 5.86, "quietly", [
        "Sixty-four dollars and twenty-eight cents.",
        "That’s all I asked my agent to pay."]),
    (6.72, 9.35, "concerned", ["Then one button changed."]),
    (12.31, 19.78, "deliberately", [
        "TraceRoot shows us why.",
        "It looked for Continue.",
        "The page said Review.",
        "What can it change?"]),
    (20.13, 27.91, "thoughtfully", [
        "Codex proposes three fixes.",
        "Smol Machines forks the worker.",
        "Three Notte browsers run side by side."]),
    (28.43, 35.79, "intrigued", [
        "Waiting longer fails.",
        "Two get through.",
        "The quicker one wins by less than half a second."]),
    (36.28, 42.79, "calmly", [
        "It can change the way it finds a button.",
        "The vendor, the amount, the limits?",
        "Locked."]),
    (43.60, 50.82, "calmly", [
        "Notte fills the test card from its vault.",
        "The receipt arrives.",
        "Only then is the fix saved."]),
    (51.35, 53.29, "questioning", ["Freeze my membership?"]),
    (53.94, 55.55, "skeptical", ["Half price?"]),
    (56.13, 58.36, "dryly", ["I asked to cancel."]),
    (59.15, 65.85, "matter-of-fact", [
        "Charged after cancellation?",
        "It files the dispute with my original confirmation attached."]),
    (66.42, 70.55, "thoughtfully", ["Every click leaves a trail I can check."]),
    (71.08, 78.89, "confidently", [
        "Same bill.",
        "Five misses become five passes.",
        "Fifteen sandbox chores.",
        "Zero policy violations."]),
    (80.43, 82.55, "calmly", ["ChorePilot."]),
]


def pronunciation(phrase):
    return phrase.replace("TraceRoot", "Trace Root").replace("Notte", "Noh-teh").replace("ChorePilot", "Chore Pilot")


def synthesize(cue):
    start, end, style, lines = cue
    spoken = [pronunciation(line) for line in lines]
    text = f"[{style}] " + " ".join(spoken)
    request = dict(text=text, model_id=MODEL, seed=408,
                   voice_settings=dict(stability=.5, similarity_boost=.8, speed=.92, style=.24))
    key = hashlib.sha256(f"{VOICE}:{RATE}:{json.dumps(request)}".encode()).hexdigest()[:16]
    take = CACHE / f"{key}.json"
    if not take.exists():
        result = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{VOICE}/with-timestamps",
            params={"output_format": f"pcm_{RATE}"},
            headers={"xi-api-key": os.environ["ELEVENLABS_API_KEY"]},
            json=request, timeout=60)
        result.raise_for_status()
        take.write_bytes(result.content)
    data = json.loads(take.read_text())
    align = data["alignment"]
    source = "".join(align["characters"])
    audio = np.frombuffer(base64.b64decode(data["audio_base64"]), dtype="<i2")
    return audio, align, source, spoken


def process(samples, filters):
    raw = ["-ar", str(RATE), "-ac", "1", "-f", "s16le"]
    output = subprocess.run(["ffmpeg", "-loglevel", "error", *raw, "-i", "pipe:0",
                            "-af", filters, *raw, "pipe:1"],
                            input=samples.astype("<i2").tobytes(), capture_output=True, check=True)
    return np.frombuffer(output.stdout, dtype="<i2").astype(float)


def render():
    CACHE.mkdir(parents=True, exist_ok=True)
    track = np.zeros(RATE * DURATION)
    phrases = []
    with ThreadPoolExecutor(max_workers=3) as pool:
        for cue, take in zip(CUES, pool.map(synthesize, CUES)):
            start, end, _, lines = cue
            raw, align, source, spoken = take
            active = np.flatnonzero(np.abs(raw.astype(float)) > 75)
            left = max(0, active[0] - int(.065 * RATE))
            right = min(len(raw), active[-1] + int(.105 * RATE))
            tempo = max(1, (right - left) / ((end - start) * RATE))
            print(f"{start:5.2f}  {(right-left)/RATE:5.2f} s  ×{tempo:.3f}  {lines[0]}", flush=True)
            fx = "highpass=f=66" + (f",atempo={tempo:.6f}" if tempo > 1 else "")
            sound = process(raw[left:right], fx)
            length = len(sound)
            fade = np.linspace(0, 1, int(.014 * RATE))
            sound[:len(fade)] *= fade
            sound[-len(fade):] *= fade[::-1]
            rms = np.mean(sound**2)**.5
            sound *= min(2350/rms, 23000/np.max(np.abs(sound)))
            offset = round(start * RATE)
            track[offset:offset+length] = sound
            cursor = 0
            for original, said in zip(lines, spoken):
                pos = source.index(said, cursor)
                cursor = pos + len(said)
                onset = align["character_start_times_seconds"][pos]
                stop = align["character_end_times_seconds"][cursor-2]
                first = max(0, round((onset * RATE - left) / tempo))
                last = min(length, round((stop * RATE - left) / tempo))
                phrases.append(dict(start=round(start+first/RATE, 3),
                                    end=round(start+last/RATE, 3), text=original))
    track = process(track, "volume=2.3dB,alimiter=limit=.68:level=0:latency=1")
    assert len(track) == RATE * DURATION
    words = sum(len(p["text"].split()) for p in phrases)
    print(words, "words")
    assert 135 <= words <= 155
    with wave.open(str(OUT / "voice.wav"), "wb") as f:
        f.setparams((2, 2, RATE, 0, "NONE", "NONE"))
        f.writeframes(np.repeat(track.astype("<i2"), 2).tobytes())
    transcript = dict(duration=DURATION, words=words, phrases=phrases)
    (FILM / "voice.json").write_text(json.dumps(transcript, indent=2, ensure_ascii=False)+"\n")


if __name__ == "__main__":
    render()
