"""Turn the voice take timings into a subtitle track for the player."""
from datetime import timedelta
import json
from pathlib import Path
from textwrap import fill

folder = Path(__file__).parent
phrases = json.loads((folder / 'voice.json').read_text())['phrases']

def stamp(seconds):
    ms = round(seconds*1000)
    return f'{timedelta(seconds=ms//1000)!s},{ms%1000:03d}'.zfill(12)

with (folder / 'ChorePilot.en.srt').open('w') as out:
    for i, phrase in enumerate(phrases,1):
        start = phrase['start']
        stop = min(phrases[i]['start']-.05 if i<len(phrases) else 84, max(start+1,phrase['end']+.2))
        assert start < stop
        print(i,stamp(start)+' --> '+stamp(stop),fill(phrase['text'],42),end='\n\n' if i<len(phrases) else '\n',sep='\n', file=out)
