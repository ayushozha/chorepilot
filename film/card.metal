#include <metal_stdlib>
using namespace metal;
#define V float3
#define P float2
#define S smoothstep
constant V amber=V(1,.486,.163);
float hash(P p){
  V f=fract(p.xyx*V(.117,.101,.109));
  f+=dot(f,f.zxy+48.37);return fract((f.x+f.z)*f.y);
}
float rect(P p,P b,float radius){
 P q=abs(p)-b+radius;
 return length(max(q,0.))+min(max(q.x,q.y),0.)-radius;
}
float ink(P p,device const uchar* foil){
 int2 xy=int2(clamp(p*P(1600,1603)+P(1600,1010),P(0),P(3199,2019)));
 return float(foil[xy.y*3200+xy.x])/255.;
}
V studio(V d,float t,float x){
 float h=d.x*.55+d.z*.21-.21*x+.48-t*.84;
 V tail=V(.09,.16,.34)*(.65+.32*d.x);
 V sky=tail + V(.55,.64,.80)*exp(-15.*h*h);
 sky+=V(.75,.88,1.)*.8*exp(-300.*h*h);
 sky+=amber*3.8*exp(-240.*(h+.36)*(h+.36));
 sky+=V(1,.98,.83)*pow(saturate(dot(d,normalize(V(.5,.76,-.26)))),50.)*1.8;
 return sky;
}
V card(V ro,V rd,float t,device const uchar* foil){
 float d=-ro.y/rd.y;
 V p=ro+d*rd;
 float edge=rect(p.xz,P(1,.63),.071);
 if(edge>0){
  float dd=-(ro.y+.017)/rd.y;
  V e=ro+rd*dd;
  float end=rect(e.xz,P(1,.63),.071);
  if(end<=.0)return amber*(.18+.8*S(.002,.005,edge)+1.4*exp(-abs(p.x+.4-t)*18.));
  V back=V(.008,.015,.029);
  float k=rd.z+.15*rd.x;
  return back+V(.16,.26,.54)*exp(-abs(k+.294)*13.)*.57+amber*.12*exp(-abs(k+.4)*24.);
 }
 P uv=p.xz;
 float f=ink(uv,foil),x=ink(uv+P(.00072,0),foil),z=ink(uv+P(0,.00072),foil);
 float chip=rect(uv-P(-.615,-.012),P(.169,.135),.029);
 P wire=abs(uv-P(-.615,-.012));
 float circuit=min(abs(wire.y-.048),abs(wire.x-.066));
 float grain=hash(floor(uv*P(38,2500)))-.5;
 V n=normalize(V(.26*(x-f),1.,.31*(z-f)+grain*.027));
 V r=reflect(rd,n);
 V reflection=studio(r,t,p.x);
 V alloy=V(.032,.053,.092);
 V color=alloy*(reflection*.92+.25);
 float sparkle=hash(floor(uv*1350.));
 color*=1.+grain*.28+.135*sparkle;
 if(f>.07){
   V tint=f>.55?V(.99,.72,.35):V(.119,.176,.243);
   color=tint*(reflection*1.1+.45);
   if(f>.65)color+=V(.49,.39,.27)*smoothstep(.14,.29,abs(z-f)+abs(x-f));
 }
 if(chip<.008){
  color=V(.004,.008,.012);
  if(chip<0.&&circuit>.0037){
    float idx=round(wire.x/.14)+round(wire.y/.1);
    color=V(.97,.577,.24)*(.41+studio(r,t,p.x+idx*.21)*1.5)*(1.+grain*.18);
    if(chip>-.004||circuit<.0053)color*=1.81;
  }
 }
 if(edge>-.006)color=V(.75,.548,.31)*reflection*2.4;
 return color;
}
kernel void photograph(texture2d<half,access::write> dest[[texture(0)]], constant float4& q[[buffer(0)]],device const uchar* foil[[buffer(2)]],uint2 id[[thread_position_in_grid]]){
 P xy=P(id);if(any(xy>=q.xy))return;
 float t=S(0.,2.45,q.z);
 V target=V(-.47+.51*t,0.,-.04+.035*t);
 V ro=target+V(-.36+.79*t,.8+1.34*t,.81-.05*t);
 V fw=normalize(target-ro),rt=normalize(cross(fw,V(0,1,0))),up=cross(rt,fw);
 V result=V(0.);
 for(int i=0;i<int(q.w);i++){
  float phi=hash(xy)*6.283+float(i)*2.4;
  V lens=.015*sqrt(float(i)/q.w)*(rt*cos(phi)+up*sin(phi));
  P seed=xy+float(i)*7.74;
  P uv=(xy+P(hash(seed),hash(seed+1.))-q.xy*.5)/q.y;
  float a=-.18+.236*t;
  uv=P(cos(a)*uv.x-sin(a)*uv.y,cos(a)*uv.y+sin(a)*uv.x);
  V point=target+(uv.x*rt-uv.y*up)*length(ro-target)/1.55;
  result+=card(ro+lens,normalize(point-ro-lens),t,foil);
 }
 dest.write(half4(half3(result/q.w),1),id);
}
kernel void develop(texture2d<half,access::read> src[[texture(0)]], constant float4& q[[buffer(0)]],device uchar4* output[[buffer(1)]],uint2 id[[thread_position_in_grid]]){
 P xy=P(id);if(any(xy>=q.xy))return;
 V c=V(src.read(id).rgb);
 P v=xy/q.xy-.5;
 c*=1.-1.25*dot(v,v);
 c=saturate(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14));
 c=pow(c,V(.467))+.014*(hash(xy+q.z)-.5);
 output[id.y*uint(q.x)+id.x]=uchar4(uchar3(saturate(c)*255.),255);
}
