"""Verify timeline length, decode the export and cross-check the on-screen experiment."""
from pathlib import Path
import json
import subprocess

from edit import (ROOT, MEDIA, base, pay, before, after, trials, fast, bench,
                  card, gym, ref, click, W, H, FPS)

path=ROOT/'ChorePilot.mp4'
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
                                        '-show_format','-of','json',path]))
video=next(s for s in info['streams'] if s['codec_type']=='video')
audio=next(s for s in info['streams'] if s['codec_type']=='audio')
assert video['codec_name']=='h264' and (video['width'],video['height'])==(W,H)
assert video['r_frame_rate']==f'{FPS}/1' and int(video['nb_frames'])==84*FPS
assert audio['codec_name']=='aac' and audio['channels']==2 and audio['sample_rate']=='48000'
assert abs(float(audio['duration'])-84)<.05
subprocess.run(['ffmpeg','-nostdin','-xerror','-v','error','-i',path,'-f','null','-'],check=True)
print('Full decode OK, 2016 video frames, 84 seconds, stereo AAC')
assert click['selector']=='#continue' and click['buttons']==['#review']
assert not base['success'] and fast['skill']==pay['skill']
assert fast['id']==min((r for r in trials if r['success']),key=lambda r:r['seconds'])['id']
assert round(abs(trials[0]['seconds']-trials[1]['seconds']),2)==.38
assert [r['success'] for r in trials]==[True,True,False]
assert pay['amount']==6428 and pay['confirmation']=='P-7E19115D'
assert [e['allowed'] for e in gym['events'] if e['name']=='policy']==[False,False,True]
assert ref=='PF-CXL-77120' and card['amount']==120000
assert len(before)==len(after)==5 and not any(r['success'] for r in before)
assert len(bench)==15 and all(r['success'] and not r['violations'] for r in bench)
assert all((MEDIA/(r['id']+'.mp4')).is_file() for r in [base,*trials,pay,card,gym])
print('7 source recordings, 3 branches, 5 controls and all 15 results checked')
