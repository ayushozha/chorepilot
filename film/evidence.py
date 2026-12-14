"""The Relay, 59–62 s. Construct the letterpress plate and photograph a 3D desk in Metal.

Run with Python 3.12, Pillow, numpy, macOS Metal, swiftc, ffmpeg.
Optional frame numbers render individual review PNGs instead of the ProRes shot.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parents[1] / "private/cinema"
WIDTH, HEIGHT, FPS, LENGTH = 1920, 900, 24, 72
FONT = Path("/System/Library/Fonts")
RES = 20  # texels per millimetre
SHEET = 210, 180


def mm(value):
    return round(value * RES)


def face(name, size, index=0):
    path = FONT / (name + ".ttc")
    if not path.exists():
        path = FONT / "Supplemental" / (name + ".ttc")
    return ImageFont.truetype(path, mm(size), index=index)


def plate():
    size = tuple(map(mm, SHEET))
    black, red, gold = [Image.new("L", size) for _ in range(3)]
    ink, foil = ImageDraw.Draw(black), ImageDraw.Draw(gold)

    def line(x, y, text, font, tracking=0, draw=ink):
        for letter in text:
            draw.text((mm(x), mm(y)), letter, font=font, fill=255, anchor="ls")
            x += font.getlength(letter) / RES + tracking

    # The mark is cut as three rising facets on the foil plate.
    for i in range(3):
        x = 16 + i * 5.2
        y = 29 - i * 2.45
        foil.polygon([(mm(x + dx), mm(y + dy)) for dx, dy in
                      [(0, 1.8), (4.2, -.2), (4.2, -10.2), (0, -8.2)]], 255)
    line(34, 28.3, "Pixelforge", face("Baskerville", 15.5, 4), -.45)
    line(152, 26.2, "Nov 12, 2026", face("Baskerville", 7.3, 4), .12)
    foil.line((mm(16), mm(37), mm(194), mm(37)), fill=255, width=mm(.42))
    body = face("Baskerville", 6.84, 4)
    line(16, 52, "Hi Kai,", body)
    line(16, 65, "This confirms we cancelled Paperkite Labs’ Pixelforge", body)
    line(16, 74, "Studio subscription (5 seats) on November 12, 2026.", body)
    line(16, 83, "You will not be charged again.", face("Baskerville", 7.2, 5))
    line(16, 103, "CANCELLATION REFERENCE", face("HelveticaNeue", 3.9, 1), .72)
    line(15.2, 118, "PF-CXL-77120", face("Courier", 13.76, 1), -.27)
    line(16, 144, "Pixelforge Billing", face("Baskerville", 8, 2))

    # Letterpress stamp. Distress lives in object space so flecks stay anchored.
    stamp = Image.new("L", (mm(72), mm(21)))
    d = ImageDraw.Draw(stamp)
    for off, thick in [(.55, .95), (2.05, .25)]:
        d.rounded_rectangle((mm(off), mm(off), stamp.width-mm(off)-1, stamp.height-mm(off)-1),
                            radius=mm(1.3), outline=255, width=mm(thick))
    d.text((stamp.width//2, mm(10.65)), "CANCELLED", fill=255,
           font=face("HelveticaNeue", 12.6, 4), anchor="mm")
    rng = np.random.default_rng(77120)
    dots = rng.normal(.98, .24, (stamp.height, stamp.width))
    for scale, strength in ((4, .22), (12, .13), (70, .12)):
        field = rng.normal(0, strength, (stamp.height // scale, stamp.width // scale))
        dots += np.array(Image.fromarray(field.astype("f")).resize(stamp.size, Image.Resampling.BICUBIC))
    stamp = Image.fromarray((np.asarray(stamp) * np.clip(dots, 0, 1)).astype("uint8"))
    stamp = stamp.rotate(10.5, resample=Image.Resampling.BICUBIC, expand=True)
    red.paste(stamp, (mm(158)-stamp.width//2, mm(108)-stamp.height//2))
    return Image.merge("RGBA", (black, red, gold, Image.new("L", size, 255)))


SHADER = r"""
#include <metal_stdlib>
using namespace metal;
typedef float3 V;
typedef float2 P;
constant float TAU=6.2831853;
constant V amber=V(1,.50,.205);
constant V moon=V(.28,.56,1.);
constexpr sampler samplePlate(coord::normalized, address::clamp_to_zero, filter::linear);

float hash(P p) {
  uint2 q=as_type<uint2>(int2(floor(p)));
  uint m=(q.x*0x9e3779b1u)^(q.y*0x85ebca77u);
  m^=m>>16; m*=0x7feb352du; m^=m>>15; m*=0x846ca68bu; m^=m>>16;
  return float(m)*2.32830643654e-10;
}
float noise(P p) {
  P i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
  return mix(mix(hash(i),hash(i+P(1,0)),f.x),
             mix(hash(i+P(0,1)),hash(i+1.),f.x),f.y);
}
P rot(P p,float r) {return P(p.x*cos(r)-p.y*sin(r),p.y*cos(r)+p.x*sin(r));}
float sq(float x){return x*x;}
float g(float x){return exp(-x*x);}
float crease(P p) {
  float u=p.x+1.*sin(p.y*.079);
  return 2.2+.66*sin(.059*u+.018*p.y)+.39*sin(p.y*.088-u*.016)
    +4.8*exp(-.085*max(u,0.))*g((p.y-53.)/48.)
    +6.5*exp(-.069*max(210.-p.x,0.))*g((p.y-82.)/57.)
    +5.6*exp(-.096*max(p.y,0.))*g((p.x-157.)/62.)
    +.22*g((p.y+u*.004-92.)/.64)+.35*g((p.y+u*.004-92.)/6.);
}
float edge(P p) {return min(min(p.x,210.-p.x),min(p.y,286.-p.y));}
float light(V p, float t) {
  float beam=p.y+(.32-.055*t)*(p.x-90.)-.8*p.z - mix(69.,109.,1.-pow(1.-t,1.55));
  float gap=abs(fract(beam/85.+.5)-.5)*85.;
  float stripe=1.-smoothstep(13.,26.,gap);
  float pool=g((p.x-105.)/122.)*g((p.y-86.)/117.);
  return (.034+stripe*1.02)*pool;
}
V sheet(V p, float t, texture2d<float> plate) {
  P u=p.xy;
  float X=crease(u+P(.25,0))-crease(u-P(.25,0));
  float Y=crease(u+P(0,.25))-crease(u-P(0,.25));
  V n=normalize(V(-X,-Y,.5));
  float grain=noise(u*8.)-.5;
  float dust=hash(u*18.)-.5;
  float fibres=noise(rot(u,.3)*P(1.2,18.))-.5;
  float nap=1.+grain*.36+dust*.245+fibres*.21+(noise(u*.53)-.5)*.065;
  P uv=(u+P(grain,dust)*.037)/P(210.,180.);
  V ink=plate.sample(samplePlate,uv).rgb;
  float key=light(p,t);
  V sun=amber*(1.44*key*max(.04,dot(normalize(V(-.62,-.55,.61)),n)));
  V fill=moon*(.079+.079*g((p.x-58.)/95.))*(1.+n.x*.74);
  V paper=V(1.,.966,.86)*nap;
  V pigment=mix(paper,V(.018,.019,.025)*(1.+.17*grain),ink.r);
  pigment=mix(pigment,V(.53,.010,.018)*(1.+.4*grain),ink.g);
  V c=pigment*(sun+fill);
  float glint=.8*g((u.x-220.*t+60.)/17.)+.55*g((u.x-20.)/44.);
  V foil=V(1.,.5,.17)*(.11+sun*.7+glint*(.85+grain));
  c=mix(c,foil,ink.b);
  float rim=1.-smoothstep(.0,.24,edge(u));
  c+=rim*(amber*.48*key+moon*.3);
  return c;
}

V specular(V r) {
  float strip=.08+.16*sin(r.y*6.);
  return moon*(2.4*g((r.x+.63)/.072)+.5*g((r.x+.83)/.014)+.17*g((r.x+.76)/.34))
       + amber*(3.8*g((r.x-strip)/.027)+1.35*g((r.x-.27)/.14)+.62*g((r.x-.5)/.03));
}

// Ray/cylinder intersection in the fountain pen's local frame. Four brass
// rings sit along an ebony barrel. The first four millimetres form its cap.
V pen(V ro,V rd,float t,V underneath) {
  P pos=rot(ro.xy-P(-20.5,64.),-.15);
  P dir=rot(rd.xy,-.15);
  float R=6.8;
  P o=P(pos.x,ro.z-R), d=P(dir.x,rd.z);
  float a=dot(d,d), b=dot(o,d), h=b*b-a*(dot(o,o)-R*R);
  if(h<0.)return underneath;
  float travel=(-b-sqrt(h))/a;
  float s=pos.y+travel*dir.y;
  if (s>92.) return underneath;
  P m=(o+travel*d)/R;
  float capY=0.;
  if(s< -67.) {
    V center=V(o.x,pos.y+67.,o.y);
    V ray=V(dir,rd.z);
    float cosA=dot(center,ray);
    float disc=cosA*cosA-dot(center,center)+R*R;
    if(disc<=0.)return underneath;
    travel=-cosA-sqrt(disc);
    s=pos.y+travel*dir.y;
    capY=(s+67.)/R;
    m=(o+travel*d)/R;
  }
  float band=min(min(abs(s-17.)-1.35,abs(s-13.)-.35),min(abs(s-21.)-.28,abs(s+46.)-1.5));
  float clipX=abs(m.x+.27);
  float clip=max((clipX-.12)*R,max(-46.-s,s-4.));
  band=min(band,min(clip,abs(s+65.)-.47));
  float bevel=sign(s-17.)*g(band/.16)*.66+capY;
  if(clip<0.)m.x+=.35*(m.x+.27)*R;
  V normal=normalize(V(rot(P(m.x,bevel),.15),m.y));
  V reflected=reflect(rd,normal);
  float lathe=hash(P(s*70.,1.))-.5;
  V shine=specular(reflected)*(.86+.18*lathe);
  float l=light(ro+rd*travel,t);
  V brass=V(1.,.58,.2)*(shine+(.04+l)*(.65+lathe*.42));
  V ebony=V(.004,.006,.009)+shine*.28;
  return mix(ebony,brass,1.-smoothstep(-.05,.025,band));
}

V scene(V ro,V rd,float t,texture2d<float> plate) {
  V desk=ro-rd*(ro.z/rd.z);
  V dp=rd/rd.z;
  V p=desk+dp*2.;
  for(int i=0;i<3;i++)p=desk+dp*crease(p.xy);
  float margin=edge(p.xy);
  if(margin>0.)return sheet(p,t,plate);
  // The previous sheets have slightly different rotations and heights.
  P folder=rot(desk.xy-P(105,80),.062)+P(108,84);
  float edge1=edge(folder);
  P carbon=rot(desk.xy-P(105,80),-.044)+P(111,85);
  float edge2=edge(carbon);
  float k=light(desk,t);
  P u=desk.xy;
  float wood=noise(rot(u,.13)*P(3.7,.052));
  V c=V(.016,.012,.011)*(moon*1.35+amber*3.5*k)*(.44+.76*wood);
  c+=moon*.037*g((u.x+55.)/65.)*(.4+.65*noise(u*8.));
  if(edge2>0.) c=V(.056,.068,.099)*(moon*.64+amber*k*2.2)*(1.+(noise(u*13.)-.5)*.38);
  if(edge1>0.) c=V(.32,.31,.28)*(moon*.23+amber*k*.66);
  float h=crease(u);
  float shadow=edge(u-P(.91,.82)*h);
  float contact=1.-.71*exp(-max(0.,-margin)*.34);
  c*=contact*(1.-.75*smoothstep(-h*.68,h*.7,shadow));
  float x=rot(u-P(-20.5,64.),-.15).x;
  c*=1.-.9*g((x-3.7)/9.);
  if(u.x<18.) c=pen(ro,rd,t,c);
  return c;
}

kernel void render(texture2d<float> plate [[texture(0)]],
                   texture2d<half,access::write> hdr [[texture(1)]],
                   constant float4& q [[buffer(0)]], uint2 id [[thread_position_in_grid]]) {
  P pix=P(id);
  if(any(pix>=q.xy))return;
  V c=0.;
  float phi=hash(pix)*TAU;
  for(int j=0;j<int(q.w);j++) {
    P seed=pix+P(j*21,j*507);
    // A 144 degree shutter keeps individual glyphs readable during the push.
    float t=saturate(q.z+(hash(seed+12.)-.5)*.4/71.);
    float travel=1.-pow(1.-t,1.43);
    float theta=mix(.20,.076,travel), tilt=mix(.802,.633,travel);
    V side=V(cos(theta),sin(theta),0);
    V forward=V(sin(theta)*sin(tilt),-cos(theta)*sin(tilt),-cos(tilt));
    V down=cross(side,forward);
    float distance=mix(423.,304.,travel);
    V target=V(mix(99.,104.,travel),mix(67.,99.,travel),2.2);
    V camera=target-forward*distance;
    float focus=distance+mix(19.,-6.,smoothstep(.02,.66,t));
    float r=sqrt((float(j)+hash(seed))/q.w)*mix(3.5,7.8,smoothstep(.31,.8,t));
    phi+=2.399963;
    V aperture=(side*cos(phi)+down*sin(phi))*r;
    P xy=(pix+P(hash(seed+71.),hash(seed-9.))-q.xy*.5)/q.x;
    xy*=.71*(1.+.026*dot(xy,xy));
    V dir=normalize((forward+side*xy.x+down*xy.y)*focus-aperture);
    c+=scene(camera+aperture,dir,t,plate);
  }
  hdr.write(half4(half3(c/q.w),1.),id);
}

kernel void develop(texture2d<half,access::read> hdr [[texture(1)]],
                    constant float4& q [[buffer(0)]], device uchar4* buf [[buffer(1)]],
                    uint2 id [[thread_position_in_grid]]) {
  if(any(P(id)>=q.xy))return;
  P xy=P(id)/q.xy-.5;
  V c=V(hdr.read(id).rgb);
  V bloom=0.;
  float phi=hash(P(id))*TAU;
  for(int i=0;i<28;i++) {
    float r=(i+.5)/28.;
    phi+=2.399963;
    P loc=P(id)+P(cos(phi),sin(phi))*(2.+r*r*56.);
    bloom+=max(V(hdr.read(uint2(clamp(loc,P(0.),q.xy-1.))).rgb)-.54,V(0.));
  }
  c+=.26*bloom/28.;
  c*=1.04-1.71*dot(xy,xy);
  c=max(c-.005,V(0.));
  c=saturate(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14));
  c=pow(c,V(.475));
  c+=.024*(hash(P(id)+P(floor(q.z*71.)*472.,8.))-.5);
  buf[id.y*uint(q.x)+id.x]=uchar4(uchar3(255.*saturate(c)),255);
}
"""

SWIFT = r"""
import Foundation
import Metal
let args=CommandLine.arguments
let device=MTLCreateSystemDefaultDevice()!
let queue=device.makeCommandQueue()!
let lib=try device.makeLibrary(source:String(contentsOfFile:args[1],encoding:.utf8),options:nil)
let pipes=try ["render","develop"].map { try device.makeComputePipelineState(function:lib.makeFunction(name:$0)!) }
let w=Int(args[3])!,h=Int(args[4])!,tw=Int(args[5])!,th=Int(args[6])!
let raw=try Data(contentsOf:URL(fileURLWithPath:args[2]))
let ink=device.makeTexture(descriptor:.texture2DDescriptor(pixelFormat:.rgba8Unorm,width:tw,height:th,mipmapped:false))!
raw.withUnsafeBytes { p in ink.replace(region:MTLRegionMake2D(0,0,tw,th),mipmapLevel:0,withBytes:p.baseAddress!,bytesPerRow:tw*4) }
let desc=MTLTextureDescriptor.texture2DDescriptor(pixelFormat:.rgba16Float,width:w,height:h,mipmapped:false)
desc.usage=[.shaderWrite,.shaderRead]
desc.storageMode = .private
let hdr=device.makeTexture(descriptor:desc)!
let buf=device.makeBuffer(length:w*h*4,options:.storageModeShared)!
for frame in args.dropFirst(8) {
  autoreleasepool {
    var q=SIMD4<Float>(Float(w),Float(h),Float(frame)!/71,Float(args[7])!)
    let cb=queue.makeCommandBuffer()!
    for pipe in pipes {
      let encoder=cb.makeComputeCommandEncoder()!
      encoder.setComputePipelineState(pipe)
      encoder.setBytes(&q,length:16,index:0)
      encoder.setBuffer(buf,offset:0,index:1)
      encoder.setTexture(ink,index:0)
      encoder.setTexture(hdr,index:1)
      encoder.dispatchThreads(MTLSize(width:w,height:h,depth:1),threadsPerThreadgroup:MTLSize(width:16,height:8,depth:1))
      encoder.endEncoding()
    }
    cb.commit()
    cb.waitUntilCompleted()
    if let err=cb.error { fputs("\(err)\n",stderr);exit(1) }
    fwrite(buf.contents(),1,w*h*4,stdout)
  }
}
"""


def render():
    OUT.mkdir(exist_ok=True, parents=True)
    samples = 56 if len(sys.argv) == 1 else 16
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        d = Path(tmp)
        ink = plate()
        (d/"plate.raw").write_bytes(ink.tobytes())
        (d/"evidence.metal").write_text(SHADER)
        (d/"main.swift").write_text(SWIFT)
        subprocess.run(["swiftc", d/"main.swift", "-o", d/"film"], check=True)
        cmd = [d/"film", d/"evidence.metal", d/"plate.raw", str(WIDTH), str(HEIGHT),
               str(ink.width), str(ink.height), str(samples)]
        if sys.argv[1:]:
            for frame in sys.argv[1:]:
                data = subprocess.check_output([*cmd, frame])
                image = Image.frombytes("RGBA", (WIDTH, HEIGHT), data)
                image.convert("RGB").save(OUT/f"evidence-{frame}.png")
            return
        with subprocess.Popen([*cmd, *map(str, range(LENGTH))], stdout=subprocess.PIPE) as frames:
            subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-f", "rawvideo",
                            "-pixel_format", "rgba", "-s", f"{WIDTH}x{HEIGHT}", "-framerate", str(FPS),
                            "-i", "-", "-c:v", "prores_ks", "-profile:v", "3", "-threads", "6",
                            "-pix_fmt", "yuv422p10le", OUT/"evidence.mov"], stdin=frames.stdout, check=True)
            if frames.wait():
                raise RuntimeError("Evidence render failed")


if __name__ == "__main__":
    render()
