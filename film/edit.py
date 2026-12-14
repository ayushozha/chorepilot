"""Edit the original recordings and the procedural photography. Run from repo root."""
import bisect
import json
import math
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

cv.setNumThreads(4)
W,H,FPS = 1920,900,24
ROOT = Path(__file__).resolve().parent.parent
FILM = ROOT / 'film'
DIR = ROOT / 'private/cinema'
MEDIA = FILM / 'recordings'
WHITE = (248,247,242)
BLUE = (159,205,255)
GOLD = (255,197,115)
RUST = (255,107,76)
GRAY = (173,184,201)
DARK = (6,10,18)
data = json.loads((ROOT/'docs/data.json').read_text())
runs = {r['id']:r for r in data['runs']}
repair = data['repair']
base = runs[repair['baseline']]
pay = runs[repair['rerun']]
bench = [runs[i] for i in data['bench']['runs']]
before = [runs[i] for i in data['bench']['before']]
after = [r for r in bench if r['chore']=='pay_bill']
trials = [runs[i] for i in repair['trials']]
fast = runs[repair['winner']]
gym = next(r for r in bench if r['chore']=='cancel_gym')
card = next(r for r in bench if r['chore']=='dispute')
ref = next(e['reference'] for e in card['events'] if e['name']=='browser.evidence')
click = next(e for e in base['events'] if e['name']=='browser.click')
amount=f"${pay['amount']/100:.2f}"
def ease(z):
    a=min(1,max(0,z))
    return a*a*(3-2*a)
def ramp(a,b,t):
    return ease((t-a)/(b-a))
def envelope(t,start,end,attack=.35,decay=.28):
    return min(ramp(start,start+attack,t),ramp(end,end-decay,t))
def interp(t,x,y):
    return float(np.interp(t,x,y))
def px(v):
    return round(v)
def blend(a,b,x):
    return cv.addWeighted(a,1-x,b,x,0)
def rgb(hexcode):
    return tuple(bytes.fromhex(hexcode))
@lru_cache(maxsize=64)
def font(size,face):
    if face=='mono':
        return ImageFont.truetype('/System/Library/Fonts/Menlo.ttc',size)
    f=ImageFont.truetype('/System/Library/Fonts/SFNS.ttf',size)
    f.set_variation_by_name(face)
    return f

@lru_cache(maxsize=200)
def lettering(value,size,face,track):
    f=font(size,face)
    offsets=[f.getlength(c)+track for c in value]
    w=px(sum(offsets)-track)
    im=Image.new('L',(w+40,2*size+16))
    pen=ImageDraw.Draw(im)
    x=20
    for c,advance in zip(value,offsets):
        pen.text((x,size+4),c,255,font=f,anchor='ls')
        x+=advance
    return im.crop(im.getbbox())

def text(im,value,x,y,size,face='Regular',color=WHITE,alpha=1,track=None,anchor='l',blur=0):
    if alpha<=.002:return
    if track is None:track=-size*.035 if face!='mono' else 0
    mask=lettering(value,size,face,track)
    if anchor=='c':x-=mask.width/2
    if anchor=='r':x-=mask.width
    y-=mask.height/2
    if alpha<.997:mask=mask.point(lambda v:px(v*alpha))
    if blur>0.4:mask=mask.filter(ImageFilter.GaussianBlur(blur))
    im.paste(color,(px(x),px(y),px(x)+mask.width,px(y)+mask.height),mask)
def title(im,s,x,y,size,t,start,end,face='Medium',color=WHITE,anchor='l',track=None,attack=.5):
    a=envelope(t,start,end,attack)
    if a<=.002:return
    u=1-ramp(start,start+attack,t)
    text(im,s,x,y+u*22,size,face,color,a,track,anchor,u*6)
def tag(im,s,x,y,t,start,end,color=GOLD,anchor='l'):
    title(im,s,x,y,24,t,start,end,'mono',color,anchor,3.7,.28)

# Baked-in monochrome print stock on browser inserts. Preserve all UI states and masks.
def print_grade(a):
    l=cv.cvtColor(a,cv.COLOR_BGR2GRAY)
    knots=[0,32,75,136,191,222,246,255]
    curve=np.array([[10,15,25],[19,29,47],[54,72,98],[112,134,154],[165,179,194],
                    [192,205,219],[214,220,226],[243,240,232]])
    return cv.merge([cv.LUT(l,np.interp(np.arange(256),knots,k).astype('uint8')) for k in curve.T])

class Replay:
    def __init__(self,name):
        video=cv.VideoCapture(str(MEDIA/name))
        self.frames=[]
        self.times=[]
        while True:
            ok,bgr=video.read()
            if not ok:break
            self.times.append(video.get(cv.CAP_PROP_POS_MSEC)/1000)
            self.frames.append(print_grade(bgr))
        video.release()
        if not self.frames:raise ValueError(name)
    def frame(self,t):
        return self.frames[max(0,bisect.bisect_right(self.times,t)-1)]

@lru_cache(maxsize=8)
def replay(name):
    return Replay(name)
def grab(r,sec):
    return replay(r['id']+'.mp4').frame(sec)

def corners(cx,cy,w,h,yaw,pitch,roll):
    # Real perspective projection of a recording onto a rigid plane.
    p=np.array([[-w/2,-h/2,0],[w/2,-h/2,0],[w/2,h/2,0],[-w/2,h/2,0]],float)
    r=cv.Rodrigues(np.array([pitch,yaw,roll],float))[0]
    pts=p@r.T
    return (pts[:,:2]*2300/(2300+pts[:,2,None])+[cx,cy]).astype('float32')

@lru_cache(maxsize=16)
def pane_mask(w,h,r):
    mask=Image.new('L',(w,h))
    ImageDraw.Draw(mask).rounded_rectangle((1,1,w-2,h-2),r,fill=255)
    return np.array(mask)

def window(bg,src,cx,cy,width,yaw=.0,pitch=.0,roll=.0,rounding=14,fade=1.0):
    sh,sw=src.shape[:2]
    pts=corners(cx,cy,width,width*sh/sw,yaw,pitch,roll)
    x,y,w,h=cv.boundingRect(pts)
    x0=max(0,x-4);y0=max(0,y-4)
    x1=min(W,x+w+4);y1=min(H,y+h+4)
    if x1<=x0 or y1<=y0:return
    m=cv.getPerspectiveTransform(np.float32([[0,0],[sw,0],[sw,sh],[0,sh]]),pts-[np.float32(x0),np.float32(y0)])
    size=(x1-x0,y1-y0)
    pane=cv.warpPerspective(src,m,size,flags=cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    mask=cv.warpPerspective(pane_mask(sw,sh,rounding),m,size,flags=cv.INTER_LINEAR)
    if fade<1:mask=cv.convertScaleAbs(mask,alpha=fade)
    old=bg[y0:y1,x0:x1]
    mask=cv.merge([mask]*3)
    old[:]=cv.add(cv.multiply(pane,mask,scale=1/255),cv.multiply(old,255-mask,scale=1/255))

def soft(a,amount=14):
    size=(max(20,int(W/amount)),max(10,int(H/amount)))
    return cv.resize(cv.GaussianBlur(cv.resize(a,size,interpolation=cv.INTER_AREA),(7,7),1.5),(W,H),interpolation=cv.INTER_CUBIC)

@lru_cache(maxsize=12)
def shade_map(pos,end,strength):
    x=np.clip((np.arange(W)-pos)/(end-pos),0,1)
    z=1-strength*(1-x*x*(3-2*x))
    return np.broadcast_to((z*255).astype(np.uint8)[None,:,None],(H,W,3)).copy()
def shade(img,pos=400,end=1230,strength=.88):
    return cv.multiply(img,shade_map(pos,end,strength),scale=1/255)
def backdrop(a):
    return cv.addWeighted(soft(a,24),.33,BLACK,.67,1)
BLACK=np.full((H,W,3),DARK,dtype=np.uint8)
def crystal(bg):
    # Keep the illuminated whites of the inserts in gamut.
    glow=soft(cv.subtract(bg,(161,161,161,0)),28)
    return cv.addWeighted(bg,.94,glow,.13,0)
def draw_beam(im,x,y,length,t0,t,color=GOLD):
    a=ramp(t0,t0+.22,t)
    if a:
        pen=ImageDraw.Draw(im)
        pen.line((x,y,x+px(length*a),y),color,width=4)
        pen.ellipse((x+px(length*a)-4,y-4,x+px(length*a)+4,y+4),fill=WHITE)

def frames(t,plate,cutaway=None):
    bg=plate
    if t<3.25:
        bg=cutaway
        im=Image.fromarray(shade(bg,50,940,.44))
        tag(im,'CHOREPILOT',115,648,t,.18,3.2,WHITE)
        title(im,amount,108,755,144,t,.59,3.24,'Light',GOLD,track=-5)
    elif t<6:
        im=Image.fromarray(cutaway)
    elif t<10:
        # Match-cut from the relay to a real close-up of the failed run.
        u=ramp(6,9.95,t)
        bg=backdrop(bg)
        page=grab(base,.52+(t-6)*.7)
        window(bg,page[25:440,316:836],1175+195*u,455-250*u,1000+860*u,-.25+.30*u,.12-.13*u,-.049+.034*u)
        bg=shade(crystal(bg),350,930,.99)
        im=Image.fromarray(bg)
        tag(im,'NOTTE   /   SANDBOX',106,332,t,6.02,9.97)
        title(im,'Pay my bill.',104,447,92,t,6.06,9.97)
        title(im,'Bay Light  ·  '+amount,108,550,37,t,6.38,9.86,'Regular',BLUE)
    elif t<12:
        im=Image.fromarray(bg)
        tag(im,'STOPPED BEFORE PAYMENT',960,794,t,10.07,11.98,WHITE,'c')
    elif t<18.25:
        bg=shade(bg,560,1730,.96)
        im=Image.fromarray(bg)
        tag(im,'TRACEROOT    /    '+base['trace_id'][:10],121,170,t,12.01,18.24)
        title(im,'browser.click',118,293,81,t,12.26,18.22,'mono',WHITE)
        title(im,'ERROR',845,291,34,t,12.54,18.23,'mono',RUST,track=3)
        for i,(key,val) in enumerate((('Requested',click['selector']),('Visible',click['buttons'][0]))):
            when=13.56+i*2.26
            title(im,key,124,484+i*117,41,t,when,18.24,'Regular',GRAY)
            title(im,val,455,485+i*117,61,t,when+.16,18.24,'mono',BLUE if i else RUST)
        if 15.28<t<18.02:draw_beam(im,453,485,342,15.28,t,RUST)
    elif t<20:
        bg=blend(soft(bg,15),BLACK,.66)
        im=Image.fromarray(bg)
        title(im,'What can it change?',960,446,113,t,18.21,20.06,'Medium',WHITE,'c')
    elif t<24:
        im=Image.fromarray(shade(bg,0,780,.61))
        tag(im,'CODEX   /   03 PROPOSALS',110,106,t,20.16,22.54)
        tag(im,'SMOL MACHINES   /   FORK',110,106,t,22.55,24.13,BLUE)
    elif t<28:
        bg=backdrop(bg)
        for i,r in enumerate(trials):
            u=(t-24)/4
            raw=grab(r,.61+u*5.38)
            window(bg,raw[25:510,316:836],960+(i-1)*(588+20*u),450,554+25*u,
                   (1-i)*.12,.048*(1-u),0.,14,ramp(23.95+i*.07,24.23+i*.07,t))
        im=Image.fromarray(crystal(bg))
        tag(im,'THREE NOTTE SESSIONS   /   PARALLEL',960,91,t,24.02,28.04,WHITE,'c')
        for i,r in enumerate(trials):
            title(im,r['skill']['selector'],960+(i-1)*603,796,37,t,24.15+.11*i,28.08,'mono',WHITE,'c')
    elif t<36:
        bg=shade(bg,390,1250,.994)
        im=Image.fromarray(bg)
        if t<32.25:
            for i,r in enumerate(trials):
                onset=[29.,30.,28.][i]
                a=onset+.06
                title(im,r['skill']['selector'],107,236+i*208,51,t,a,32.24,'mono')
                st=('%.2f s'%r['seconds'])+'   /   '+('PASS' if r['success'] else 'FAIL')
                title(im,st,111,308+i*208,27,t,a+.07,32.24,'mono',BLUE if r['success'] else RUST,track=2)
        else:
            gap=abs(trials[0]['seconds']-trials[1]['seconds'])
            tag(im,'WINNING MARGIN',111,247,t,32.25,35.99)
            title(im,'%.2f s'%gap,106,413,156,t,32.27,36.01,'Light')
            title(im,fast['skill']['selector'],114,573,53,t,32.66,36.01,'mono',BLUE)
            title(im,f"{fast['seconds']:.2f} s    /    {fast['steps']} steps",116,653,32,t,32.89,36.01,'mono',WHITE)
    elif t<43:
        im=Image.fromarray(shade(bg,80,965,.88))
        if t<38.74:
            tag(im,'PLAYBOOK',115,319,t,36,38.72,BLUE)
            title(im,'New selector.',110,460,95,t,36.07,38.75)
        else:
            tag(im,'POLICY   /   LOCKED',115,228,t,38.74,43,GOLD)
            title(im,pay['vendor'],110,358,92,t,38.77,43.05)
            title(im,amount,110,491,109,t,39.37,43.05,'Light',BLUE)
            title(im,'$100 per run   /   $200 per day',114,626,37,t,40.06,43.05)
    elif t<45.04:
        im=Image.fromarray(cutaway)
    elif t<48.5:
        sec=interp(t,[45.04,45.38,45.86,46.66,48.5],[2.18,3.62,4.57,5.82,6.11])
        u=ramp(43,48.5,t)
        bg=backdrop(bg)
        page=grab(pay,sec)
        window(bg,page[25:506,316:836],630+u*14,456+u*18,819+u*72,.16-.23*u,.07,-.025+.025*u)
        im=Image.fromarray(crystal(bg))
        tag(im,'NOTTE   /   VERIFIED RERUN',1132,289,t,43.12,48.53,BLUE)
        if t<46.63:
            title(im,'Test card',1130,436,99,t,44.89,46.69)
            title(im,'from the vault.',1130,546,87,t,45.03,46.69,'Light')
        else:
            title(im,pay['confirmation'],1131,440,84,t,46.6,48.53,'mono',GOLD)
            title(im,'Payment confirmed',1133,557,52,t,46.77,48.55)
    elif t<51:
        im=Image.fromarray(shade(cutaway,0,1020,.65))
        tag(im,'PLAYBOOK SAVED',110,564,t,48.46,51)
        title(im,'pay_bill.json',104,685,85,t,48.52,51.04,'mono')
    elif t<53.08:
        im=Image.fromarray(cutaway)
        tag(im,'MISSION GYM',108,785,t,51,53.14,WHITE)
    elif t<59:
        sec=interp(t,[53.08,53.25,55.84,56.3,59],[.6,1.35,1.98,2.18,2.84])
        u=ramp(53,59,t)
        bg=backdrop(bg)
        raw=grab(gym,sec)
        window(bg,raw[25:575,316:836],1346+u*18,440+u*20,751+35*u,-.16+.22*u,.04,.017)
        im=Image.fromarray(crystal(bg))
        tag(im,'CANCELLATION POLICY',112,194,t,53,59,GOLD)
        offers=[e for e in gym['events'] if e['name']=='policy']
        for i,(e,word,on) in enumerate(zip(offers,['Freeze','50% off','Cancel'],[53.05,54.16,56.01])):
            y=326+135*i
            title(im,word,108,y,100,t,on,59.04,'Medium',BLUE if e['allowed'] else WHITE,attack=.24)
            if not e['allowed'] and t>on+.2:
                draw_beam(im,100,y,302 if i==0 else 346,on+.2,t,RUST)
                title(im,'BLOCKED',560,y,26,t,on+.22,59.04,'mono',RUST,track=3)
        title(im,gym['confirmation'],113,730,37,t,56.49,59.04,'mono',BLUE)
    elif t<61.92:
        im=Image.fromarray(cutaway)
    elif t<66:
        bg=backdrop(bg)
        u=ramp(61.92,66,t)
        sec=interp(t,[61.92,62.53,63.19,64.2,66],[.35,1.37,1.52,2.54,3.6])
        window(bg,grab(card,sec)[25:515,316:836],552,449,795+u*90,.18-u*.2,.04,-.03+.035*u)
        im=Image.fromarray(crystal(bg))
        tag(im,'PIERCARD   /   DISPUTE',1076,240,t,61.92,66)
        title(im,f"${card['amount']/100:,.2f}",1071,386,112,t,62,66.03,'Light')
        title(im,ref,1076,530,55,t,62.47,66.03,'mono',BLUE)
        title(im,'Filed   /   '+card['confirmation'],1077,656,36,t,64.19,66.05,'mono',WHITE)
    elif t<71:
        sec=interp(t,[66,67.15,68.02,70.05,70.73,71],[2.35,3.82,4.36,5.92,8.08,8.5])
        screen=replay('dashboard.webm').frame(sec)
        u=ramp(67.23,68.66,t)*(1-ramp(70.04,70.89,t))
        pull=ramp(70.12,70.87,t)
        bg=backdrop(bg)
        window(bg,screen,960,565-460*u-110*pull,2050+1550*u-410*pull,-.055+.084*u,.012,.017-.033*u)
        im=Image.fromarray(crystal(bg))
    elif t<79:
        im=Image.fromarray(shade(bg,0,995,.87))
        if t<75:
            tag(im,'BILL PAYMENT   /   SAME TEST',110,260,t,71.06,75)
            title(im,f"{sum(r['success'] for r in before)}/5",104,449,180,t,71.21,75,'Light',RUST)
            title(im,'→',396,450,107,t,72.42,75,'Light',WHITE)
            title(im,f"{sum(r['success'] for r in after)}/5",550,449,180,t,72.64,75,'Medium',BLUE)
            title(im,'Before',112,615,37,t,71.37,75)
            title(im,'After',560,615,37,t,72.93,75)
        else:
            tag(im,'SANDBOX BENCHMARK',110,239,t,75,79.04)
            title(im,f"{sum(r['success'] for r in bench)}/{len(bench)}",104,445,195,t,75,79.04,'Medium')
            title(im,f"{sum(r['violations'] for r in bench)} policy violations",113,646,55,t,76.59,79.04,'Regular',BLUE)
    else:
        im=Image.fromarray(bg)
        title(im,'ChorePilot',960,617,131,t,80.41,83.94,'Semibold',WHITE,'c',-6,.62)
        tag(im,'A PERSONAL AGENT THAT LEARNS',960,746,t,81.36,83.91,BLUE,'c')
    out=np.asarray(im)
    f=min(ramp(0,.62,t),ramp(84,83.32,t))
    if f<1:out=cv.convertScaleAbs(out,alpha=f)
    return out

def extra(t):
    if t<3.25:return 'city',t
    if 3.25<=t<6:return 'machine',.17+t-3.25
    if 43<=t<45.04:return 'card',.2+1.08*(t-43)
    if 48.5<=t<51:return "city",3.5+t-48.5
    if 51<=t<53.08:return 'gym',t-51
    if 59<=t<61.92:return 'evidence',t-59

@lru_cache(maxsize=4)
def movie(name):
    cap=cv.VideoCapture(str(DIR/(name+'.mov')))
    assert cap.isOpened(),name
    return cap
def shot(name,sec):
    cap=movie(name)
    n=px(sec*cap.get(cv.CAP_PROP_FPS))
    if abs(cap.get(cv.CAP_PROP_POS_FRAMES)-n)>.1:cap.set(cv.CAP_PROP_POS_FRAMES,n)
    ok,bgr=cap.read()
    if not ok:raise ValueError(f'Missing frame {name} {sec}')
    return cv.cvtColor(cv.resize(bgr,(W,H)),cv.COLOR_BGR2RGB)
def preview(times,name):
    sheet=Image.new('RGB',(3*560,((len(times)+2)//3)*292))
    for j,t in enumerate(times):
        if (DIR/'ready').exists():
            pic=shot('machine',t)
        else:
            idx=px(t*24)
            src=subprocess.check_output([DIR/'metal','960','450',str(idx),str(idx+1),'5'],stderr=subprocess.DEVNULL)
            pic=cv.resize(np.frombuffer(src,np.uint8).reshape(450,960,4)[:,:,:3],(W,H))
        ext=extra(t)
        cut=shot(*ext) if ext and (DIR/(ext[0]+'.mov')).exists() and (ext[0]!="machine" or (DIR/"ready").exists()) else pic
        frame=Image.fromarray(frames(t,pic,cut))
        frame.save(DIR/f'still-{t}.jpg',quality=94)
        sheet.paste(frame.resize((560,263),Image.Resampling.LANCZOS),(j%3*560,j//3*292))
        ImageDraw.Draw(sheet).text((j%3*560+5,j//3*292+264),str(t),fill='white',font=font(18,'mono'))
    sheet.save(DIR/(name+'.jpg'),quality=93)

def export():
    cmd=['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pixel_format','rgb24','-video_size','1920x900',
         '-framerate','24','-i','-','-i',str(DIR/'master.wav'),'-c:v','libx264','-preset','fast','-crf','15',
         '-threads','10','-pix_fmt','yuv420p','-vf','scale=out_color_matrix=bt709','-colorspace','bt709',
         '-color_primaries','bt709','-color_trc','bt709','-c:a','aac','-b:a','256k','-movflags','+faststart',
         '-metadata','title=ChorePilot — The Relay',str(ROOT/'ChorePilot.mp4')]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(84*FPS):
            t=i/FPS
            cutaway=extra(t)
            bg=BLACK if cutaway else shot("machine",t)
            pic=frames(t,bg,shot(*cutaway) if cutaway else None)
            proc.stdin.write(pic.tobytes())
            if i%48==0:print('Rendered',t,flush=True)
        proc.stdin.close()
        if proc.wait()!=0:raise SystemExit('Encoding failed')

if __name__=='__main__':
    if len(sys.argv)>1:preview([float(s) for s in sys.argv[2:]],sys.argv[1])
    else:export()
