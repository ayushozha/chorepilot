#include <metal_stdlib>
using namespace metal;
#define PI 3.14159265f
#define TAU 6.28318531f
#define V float3
#define F float2
#define S smoothstep
constant V amber=V(1,.245,.036), ice=V(.16,.45,1), red=V(1,.035,.01);
float ease(float a){a=saturate(a);return a*a*(3-2*a);}
float hash(F p){float3 q=fract(p.xyx*V(.1031,.103,.0973));q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float noise(F p){F i=floor(p),a=fract(p);a=a*a*(3.-2.*a);
 return mix(mix(hash(i),hash(i+F(1,0)),a.x),mix(hash(i+F(0,1)),hash(i+1),a.x),a.y);}
F rot(F p,float a){float c=cos(a),s=sin(a);return F(c*p.x-s*p.y,p.x*s+p.y);}
float rep(float a,float w){return (fract(a/w+.5)-.5)*w;}
float box(V p,V b,float r){V q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;}
float rect(F p,F b,float r){F q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;}
float cyl(V p,float r,float h,float bevel){return rect(F(length(p.xz),p.y),F(r,h),bevel);}
float seg(F p,F a,F b){F ba=b-a;return length(p-a-ba*clamp(dot(p-a,ba)/dot(ba,ba),0.,1.));}
float mark(F p){
 p.y=-p.y;
 return min(min(seg(p,F(-.54,.02),F(-.15,-.4)),seg(p,F(-.15,-.4),F(.58,.45))),seg(p,F(-.5,.43),F(-.13,.43)))-.092;
}
struct Shot{
 int mode;
 float t,u,eye,lens,focus,spread,pulse,unlock,roll;
 V cam,aim;
};
Shot compose(float t) {
 Shot a={0,t,0,0.036,1.48,0.,1.58,-1.,0.,0.,V(0),V(0)};
 if(t<3.25){
  float u=t/3.25;a.u=u;a.pulse=-4.+4.*u;
  a.aim=V(a.pulse+.22,.17,0);a.cam=a.aim+V(.85-.58*u,.68+.24*u,1.45+.5*u);a.roll=.16-u*.13;a.eye=.04;a.lens=1.63;
 }else if(t<6){
  float u=(t-3.25)/2.75;a.pulse=-1.9+1.86*u;
  a.aim=V(a.pulse-1.4,.18,0);a.cam=a.aim+V(-2.4-u,2.9-u*.65,5.7);a.roll=-.11;
 }else if(t<10){
  a.pulse=-6.+t*.44;a.aim=V(-2,0,0);a.cam=V(-6+t*.16,3,4);a.eye=.12;
 }else if(t<12.1){
  float u=t-10;a.pulse=.12+.17*exp(-6.*u)*sin(23.*u);a.aim=V(.3,.4,0);
  a.cam=a.aim+V(-1.45-.45*u,1.14+.1*u,2.1+u*.44);a.roll=.095*exp(-5.*u)*sin(24.*u);
 }else if(t<16){
  float u=(t-12)/4;a.pulse=.12-4*u;a.aim=V(a.pulse-.95,.2,0);a.cam=a.aim+V(2,1.5,2+.9*u);a.roll=.38;a.eye=.1;
 }else if(t<20){
  float u=(t-16)/4;a.pulse=-1.-5.*u;a.aim=V(a.pulse-1.5,0,0);a.cam=a.aim+V(-1.2+u*2.,4,1.4);a.roll=-.2+.16*u;
 }else if(t<24){
  a.mode=1;float u=(t-20)*.25;a.u=u;a.spread=.14+1.32*ease(u*1.4);
  a.pulse=-4.5+4.5*u;a.aim=V(a.pulse+.18,.14,0);a.cam=a.aim+V(-4.+1.8*u,1.6+4.*u,1.2+3.*u);
  a.roll=.18-.24*u;a.lens=1.15;
 }else if(t<36){
  a.mode=1;a.pulse=-.55+.64*ease((t-27.)/2.);
  float u=saturate((t-28)/8);a.aim=V(-1.55+u*.35,.1,0);a.cam=a.aim+V(-.7+.5*u,8.7-1.2*u,1.35);
  a.lens=1.12;a.eye=.012;
  if(t>32.5){float f=ease((t-32.5)/3.5);a.cam=mix(a.cam,V(-.16,1.35,2.7),f);a.aim=mix(a.aim,V(.1,.33,0),f);}
 }else if(t<43){
  a.mode=2;float u=(t-36)/7.;a.u=u;a.unlock=ease((t-39)/4.);
  a.aim=V(-1.05-.4*u,.15,0);a.cam=a.aim+V(1.25-1.6*u,3.9+2.85*u,3.7-2.9*u);
  a.roll=.12*(1.-u);a.lens=1.24;a.eye=.045;
 }else if(t<51){
  a.mode=2;a.unlock=ease((t-46)/1.5);a.u=(t-43)/8.;
  a.aim=V(-.8,.28,0);a.cam=a.aim+V(-2.5+1.7*a.u,3.3,2.3);a.roll=.24;
 }else if(t<59){
  a.mode=0;a.pulse=-2.+2.12*ease((t-51)/2.);
  a.unlock=ease((t-55.1)/1.45);a.pulse+=a.unlock*2.;
  a.aim=V(1.,.16,0);a.cam=a.aim+V(-2.3,2.6+(t-51)*.16,3);a.roll=-.12;
 }else if(t<71){
  a.mode=1;a.pulse=1.-(t-59)*.34;
  a.aim=V(.42,.2,0);a.cam=a.aim+V(-3.,4.,3.);a.roll=.35;
 }else if(t<79){
  a.mode=3;float u=(t-71)/8;a.u=u;
  a.aim=V(-1.28,.06,0);a.cam=a.aim+V(-1.4+u*1.7,4.45+1.9*u,3.15-1.2*u);a.lens=1.25;a.eye=.022;
 }else{
  a.mode=4;float u=ease((t-79)/4);a.u=u;
  a.aim=V(0,.23,u*.9);a.cam=V(.001,3.2+u*7.8,.9+.1*u);a.roll=.1*(1.-u);a.eye=.016;
 }
 a.focus=length(a.cam-a.aim);return a;
}
void take(thread F& hit,float dist,float mat){if(dist<hit.x)hit=F(dist,mat);}
float laneZ(V p,Shot s){return s.mode==1?s.spread:1.58;}
float signalX(Shot s,float lane){
 if(s.mode!=1)return s.pulse;
 if(s.t<28)return s.pulse-.22*abs(lane);
 if(lane>0.5)return min(.11,s.pulse);
 return s.pulse+1.53*ease((s.t-29.5+lane*.25)/1.42);
}
F pathField(V w,Shot s){
 float spacing=laneZ(w,s),lane=clamp(round(w.z/spacing),-1.,1.);
 V p=w;p.z-=lane*spacing;
 bool active=s.mode==1||abs(lane)<.5;
 float pulse=signalX(s,lane);
 float good=(s.t>29.&&s.t<36.&&lane<.5)||s.unlock>.5?1.:0.;
 float lamp=good>0.?6.:(s.t>=10.&&s.t<12.1)||(s.t>28.&&s.t<36.)||(s.t>52.&&s.t<56.)?7.:5.;
 F h=F(w.y+.23,1.);
 float outside=abs(w.z)-1.5*spacing;
 if(outside>0.){
  V l=V(rep(w.x,.85),w.y+.064,rep(outside-.45,.9));
  take(h,box(l,V(.41,.17,.418),.034),2.);
  take(h,box(l-V(0,.18,0),V(.316,.04,.32),.021),1.);
  take(h,cyl(l-V(.245,.22,.245),.043,.016,.005),3.);
  V vent=V(l.x+.07,l.y-.216,l.z);
  take(h,box(vent,V(.164,.014,.236),.012),1.);
  take(h,box(V(vent.x,vent.y-.015,rep(vent.z,.058)),V(.112,.008,.009),.005),2.);
 }
 take(h,box(V(rep(p.x,3.1),p.y+.125,p.z),V(1.538,.115,spacing*.49),.026),2.);
 float flank=abs(p.z);
 take(h,box(V(p.x,p.y-.018,flank-.248),V(22,.048,.032),.014),4.);
 take(h,box(V(p.x,p.y-.042,flank-.322),V(22,.075,.032),.014),3.);
 take(h,box(V(p.x,p.y-.02,p.z),V(22,.026,.117),.012),3.);
 V base=V(rep(p.x,.32),p.y-.036,flank-.532);
 take(h,box(base,V(.146,.082,.117),.015),1.);
 take(h,box(V(base.x,base.y-.088,base.z),V(.09,.012,.077),.005),3.);
 if(active){
  float x=p.x-pulse;
  take(h,box(V(x+.85,p.y-.051,p.z),V(.85,.012,.022),.006),lamp);
  take(h,length(V(x,p.y-.257,p.z))-.18,lamp);
  take(h,abs(length(V(x,p.y-.257,p.z))-.201)-.004,9.);
 }
 float opened=s.mode==1 && s.t>29. && lane<.5?ease((s.t-29.+abs(lane)*.26)*1.24):s.unlock;
 V door=V(p.x-.63,p.y-.38,flank-.34-.295*opened);
 take(h,box(door,V(.213,.409,.325),.061),2.);
 take(h,box(door-V(-.205,.025,0),V(.032,.30,.27),.026),3.);
 take(h,box(V(door.x+.24,rep(door.y,.061),door.z-.04),V(.009,.011,.112),.006),2.);
  take(h,box(door-V(-.24,.02,-.19),V(.012,.237,.019),.009),active?lamp:1.);
 take(h,box(door-V(0,.403,0),V(.037,.019,.214),.014),active?lamp:1.);
 take(h,box(V(door.x-.05,door.y-.03,flank-.678),V(.32,.51,.08),.035),1.);
 take(h,box(door-V(-.075,.51,.32),V(.13,.014,.052),.01),4.);
 return h;
}
F lockField(V p,Shot s){
 float r=length(p.xz),a=atan2(p.z,p.x),t=s.t;
 F h=F(p.y+.19,1.);
 take(h,cyl(p,2.15,.17,.055),2.);
 take(h,rect(F(r-1.86,p.y-.192),F(.178,.071),.036),3.);
 take(h,rect(F(r-1.625,p.y-.218),F(.019,.029),.008),4.);
 take(h,rect(F(r-1.51,p.y-.221),F(.087,.068),.026),2.);
 take(h,rect(F(r-1.365,p.y-.221),F(.022,.02),.009),s.unlock>.54?6.:5.);
 take(h,cyl(p-V(0,.21,0),1.31,.09,.038),3.);
 float ang=rep(a+.32*s.unlock+.075*t,TAU/12.);
 V b=V(r*cos(ang)-1.06-.15*s.unlock,p.y-.35,r*sin(ang));
 b.xz=rot(b.xz,.36+.4*s.unlock);
 take(h,box(b,V(.294,.089,.196),.028),2.);
 take(h,box(b-V(.085,.088,0),V(.025,.005,.14),.004),4.);
 float turn=rep(a-.55*s.unlock,TAU/24.);
 V tooth=V(r*cos(turn)-1.88,p.y-.262,r*sin(turn));
 take(h,box(tooth,V(.145,.062,.18),.025),2.);
 take(h,cyl(tooth-V(0,.064,0),.066,.013,.006),3.);
 take(h,box(tooth-V(0,.077,0),V(.041,.006,.01),.003),1.);
 float y=p.y-.31-.117*s.unlock;
 take(h,rect(F(r-.706,y),F(.06,.138),.024),4.);
 take(h,rect(F(r-.636,y),F(.014,.141),.009),s.unlock>.6?6.:5.);
 take(h,cyl(V(p.x,y,p.z),.62,.136,.032),8.);
 if(s.unlock>.74)take(h,max(abs(y-.448+.31)-.004,mark(p.xz*1.95)/1.95),6.);
 return h;
}
F field(V p,Shot s){
 if(s.mode<=1)return pathField(p,s);
 if(s.mode==2)return lockField(p,s);
 if(s.mode==3){
  F h=F(p.y+.24,1.);
  V b=p;b.x-=.88;
  float i=clamp(round(b.x/.72),-2.,2.),j=clamp(round(b.z/.74),-1.,1.);
  b.x-=i*.72;b.z-=j*.74;
  float state=ease((s.t-71.8-(i+2)*.21-(j+1)*.68)*3.);
  take(h,box(b-V(0,-.16,0),V(.352,.139,.36),.034),2.);
  take(h,cyl(b,.29,.097,.034),3.);
  take(h,cyl(b,.256,.105,.025),1.);
  take(h,cyl(b-V(0,.091+.075*state,0),.211,.082,.035),state>.45?6.:(j<-.5?7.:2.));
  return h;
 }
 F h=F(p.y+.23,1.);
 take(h,box(p,V(.89,.123,.89),.118),3.);
 take(h,box(p-V(0,.1,0),V(.85,.114,.85),.105),8.);
 take(h,max(mark(p.xz),abs(p.y-.225)-.033),6.);
 return h;
}
V sky(V d,float blur,float t){
 V k=V(.016,.025,.031)+V(.048,.084,.12)*saturate(d.y+.2);
 float a=.38*sin(t*.54);
 float rim=pow(saturate(dot(d,normalize(V(-.6,.48,-1)))),12.);
 k+=V(.15,.27,.56)*rim;
 float v=abs(d.z+.53+a*.36);
 k+=V(.76,.86,1.)*(1.-S(.028,.05+blur*.4,v))*(.52+saturate(d.y))*(2.-blur);
 float u=abs(d.x-.42+.25*a);
 k+=V(.95,.9,.76)*1.8*(1.-S(.01,.033+blur*.15,u))*S(.12,.8,d.y);
 k+=V(.32,.52,.92)*2.*pow(saturate(dot(d,normalize(V(-1,.42,.02)))),42.);
 k+=V(.7,.38,.15)*1.15*pow(saturate(dot(d,normalize(V(1,.35,.35)))),35.);
 return k;
}
V normalAt(V p,Shot s){
 F d=F(.0013,-.0013);
 return normalize(d.xyy*field(p+d.xyy,s).x+d.yyx*field(p+d.yyx,s).x+d.yxy*field(p+d.yxy,s).x+d.xxx*field(p+d.xxx,s).x);
}
V traceScene(V ro,V rd,Shot s){
 float t=max(.001,(ro.y-1.05)/max(-rd.y,.001));F hit=F(1,0);
 for(int i=0;i<104;i++){
  V q=ro+rd*t;hit=field(q,s);
  if(hit.x<max(.00045,.00019*t)||t>26.||q.y<-.24)break;
  t+=hit.x*.91;
 }
 if(t>26.||hit.x>.01)return sky(rd,.45,s.t)*.42;
 V p=ro+rd*t,n=normalAt(p,s),d=reflect(rd,n);
 float occ=1.;
 for(int i=1;i<=4;i++){
  float l=.024*float(i*i);
  occ-=.19*saturate(1.-field(p+n*l,s).x/l);
 }
 occ=max(.13,occ*occ);
 float mat=hit.y;
 F uv=p.xz+F(.7,.42)*p.y;
 float rough=noise(uv*F(19,965))-.5;
 float grind=hash(floor(uv*1200.))-.5;
 if(s.mode==2)rough=noise(F(length(uv-p.y*F(.7,.42))*840.,0.))-.5;
 float fres=pow(1.-saturate(dot(-rd,n)),4.);
 V spec=sky(d,.18+rough*.176,s.t);
 V surf=V(.028,.041,.072);
 if(mat==1.)surf=V(.052,.069,.102);
 if(mat==2.)surf=V(.107,.139,.146);
 if(mat==3.)surf=V(.36,.402,.485);
 if(mat==4.)surf=V(.98,.429,.172);
 if(mat==8.)surf=V(.023,.04,.067);
 if(mat==9.)surf=V(.91,.56,.22);
 float shine=mat==8.?.36:mat==1.?.44:.94;
 V c=surf*(.15+.44*max(0.,dot(n,normalize(V(-.8,.46,-.5)))))*.65;
 c+=mix(surf,V(1),fres*.86)*spec*shine;
 c*=1.+rough*.45+grind*.16;
 c*=occ;
 if(mat>=5.&&mat<=7.){
  V hue=mat==5.?amber:mat==6.?ice:red;
  float power=s.mode==3?1.7:3.4;
  if(s.mode==4)power=.75+1.2*S(79.,80.5,s.t);
  c=hue*power*(.6+.4*max(n.y,0.))+spec*.32;
 }
 if(s.mode<=1){
  float spacing=laneZ(p,s);
  float lane=clamp(round(p.z/spacing),-1.,1.);
  float x=signalX(s,lane);
  bool good=(s.t>29.&&s.t<36.&&lane<.5)||s.unlock>.5;
  V light=good?ice:((s.t>=10.&&s.t<12.1)||(s.t>28.&&s.t<36.)||(s.t>52.&&s.t<56.))?red:amber;
  V delta=V(x,.257,lane*spacing)-p;
  float dist=length(delta);V l=delta/max(.001,dist);
  float nl=max(.0,dot(n,l));
  float refl=pow(saturate(dot(d,l)),max(3.,dist*36.));
  float visible=s.mode==1||abs(lane)<.5?1.:0.;
  c+=light*(.08*nl+refl*.55)/(.045+dist*dist)*visible;
  if(mat==9.)c=light*(1.25+3.6*pow(saturate(dot(-rd,n)),3.))+spec*.55;
  if(mat==2.&&p.y>0.&&p.y<.018){
    float engraved=1.-S(.003,.007,abs(rep(p.x,.052)));
    c*=1.-.5*engraved*S(.34,.4,abs(delta.z));
  }
  float trail=S(-2.8,-.08,p.x-x)*(1.-S(-.03,.2,p.x-x));
  c+=light*.29*exp(-abs(delta.z)*7.)*trail*visible;
 }
 if(s.mode==2){
  float r=length(p.xz);float a=atan2(p.z,p.xz.x);
  c+=mix(amber,ice,S(.42,.65,s.unlock))*(.14*exp(-abs(r-1.365)*13.)+.12*exp(-abs(r-.64)*11.));
  if(mat==8.){
   float engrave=S(.477,.495,r)*(1.-S(.527,.54,r))*(1.-S(.003,.014,abs(rep(a,TAU/54.))));
   c+=V(.27,.38,.52)*engrave;
  }
 }
 if(s.mode==3){
  float u=length(F(rep(p.x-.88,.72),rep(p.z,.74)));
  float f=ease((s.t-71.8-(p.x+.56)*.292-(p.z+.74)*.92)*3.);
  if(p.x>-.92&&p.x<2.68&&abs(p.z)<1.11)c+=mix(p.z<-.36?red:V(0),ice,f)*exp(-abs(u-.21)*16.)*.24;
 }
 if(s.mode==4){
  c+=ice*.113*exp(-abs(mark(p.xz))*9.);
  c+=V(.36,.45,.61)*exp(-abs(p.x-.56*p.z+1.5-1.6*(s.t-79.)) * 6.)*.8;
 }
 return mix(c,V(.009,.016,.038),S(5.,22.,t)*.86);
}
kernel void photograph(texture2d<half,access::write> dest [[texture(0)]],constant float4& q[[buffer(0)]],uint2 id[[thread_position_in_grid]]){
 F xy=F(id);if(any(xy>=q.xy))return;
 Shot a=compose(q.z);
 V front=normalize(a.aim-a.cam),right=normalize(cross(front,V(0,1,0))),up=normalize(cross(right,front));
 V col=0.;
 for(int j=0;j<int(q.w);j++){
  F seed=xy+F(1.1,2.3)*float(j);
  F uv=rot((xy+F(hash(seed+.47),hash(seed+1.54))-q.xy*.5)/q.y,-a.roll);
  uv.y=-uv.y;
  uv*=1.+.016*dot(uv,uv);
  float r=sqrt((float(j)+hash(seed+.81))/q.w)*a.eye;
  float theta=2.39996*float(j)+hash(xy+.3)*TAU;
  V off=r*(right*cos(theta)+up*sin(theta));
  V dir=normalize(front*a.lens+right*uv.x+up*uv.y);
  V look=a.cam+dir*a.focus/dot(dir,front);
  col+=traceScene(a.cam+off,normalize(look-a.cam-off),a);
 }
 dest.write(half4(half3(min(col/q.w,V(14))),1),id);
}
V tap(texture2d<half,access::read> src,F p,F size){return V(src.read(uint2(clamp(p,F(0),size-1))).rgb);}
kernel void develop(texture2d<half,access::read> src[[texture(0)]],constant float4& q[[buffer(0)]],device uchar4* buffer[[buffer(1)]],uint2 id[[thread_position_in_grid]]){
 F xy=F(id);if(any(xy>=q.xy))return;
 F uv=xy/q.xy-.5;
 V c=tap(src,xy,q.xy);
 V bloom=0.,streak=0.;
 float a=hash(xy)*TAU;
 for(int i=0;i<36;i++){
  float r=(float(i)+.5)/36.;
  F v=F(cos(a),sin(a));a+=2.39996;
  bloom+=max(V(0),tap(src,xy+v*(1.+r*r*44.)*(q.y/900.),q.xy)-.62);
  streak+=max(V(0),tap(src,xy+F(v.x*165.*r,v.y*1.5),q.xy)-1.65);
 }
 c+=.41*bloom/36.+.16*streak/36.;
 c*=1.07-1.18*dot(uv,uv);
 c=max(c-.008,V(0));
 c=saturate(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14));
 c=pow(c,V(.475));
 c+=.018*(hash(xy+fract(q.z*13.43))-.5);
 buffer[id.y*uint(q.x)+id.x]=uchar4(uchar3(saturate(c)*255.),255);
}
