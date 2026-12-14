"""A one-channel foil embossing plate, built in vector type and geometry."""
from PIL import Image,ImageDraw,ImageFont
from pathlib import Path
import math
W,H=3200,2020
im=Image.new('L',(W,H))
d=ImageDraw.Draw(im)
def letters(txt,x,y,sz,track=1,mono=False):
    f=ImageFont.truetype('/System/Library/Fonts/Menlo.ttc' if mono else '/System/Library/Fonts/SFNS.ttf',sz)
    if not mono:f.set_variation_by_name('Semibold')
    for c in txt:
        d.text((x,y),c,font=f,anchor='ls',fill=241)
        x+=f.getlength(c)+track
letters('ChorePilot',215,401,211,-8)
letters('TEST CARD',225,1780,108,18,True)
# Guilloché curves pressed into the reverse side of the mark
for j in range(133):
    pts=[]
    for y in range(0,H+6,6):
        x=1350+j*18+math.cos(y*.0023+j*.023)*235+math.sin(y*.004+j*.037)*68
        pts.append((x,y))
    d.line(pts,fill=74,width=4)
for i in range(4):
    r=75+39*i
    d.arc((950-r,985-r,950+r,985+r),-40,40,fill=225,width=18)
for start,end in [((2150,1060),(2330,1240)),((2330,1240),(2680,830)),((2140,840),(2320,840))]:
    d.line([start,end],fill=252,width=86)
    for x,y in [start,end]:d.ellipse((x-43,y-43,x+43,y+43),fill=252)
Path('private/cinema/card.raw').write_bytes(im.tobytes())
