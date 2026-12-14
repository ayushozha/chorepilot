// The Relay — tungsten and steel. Companion plate for the Metal.swift host.
// 60 frames, 24 fps. World units correspond to 10 cm on the rack.
#include <metal_stdlib>
using namespace metal;
using V=float3;
using F=float2;
constant float TAU=6.28318530718;
constant V tungsten=V(1,.41,.139);
constant V sky=V(.38,.565,.97);
float hash(F p){
 V q=fract(p.xyx*V(.1031,.103,.0973));q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);
}
float noise(F p){
 F i=floor(p),a=fract(p);a=a*a*(3.-2.*a);
 return mix(mix(hash(i),hash(i+F(1,0)),a.x),mix(hash(i+F(0,1)),hash(i+1),a.x),a.y);
}
F rotate2(F p,float a){float c=cos(a),s=sin(a);return F(c*p.x-s*p.y,s*p.x+c*p.y);}
float unit(float x,float w){return x-w*round(x/w);}
float rect(F p,F b,float r){
 F q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,q.y),0.)-r;
}
float box(V p,V b,float r){
 V q=abs(p)-b+r;return length(max(q,0.))+min(max(q.x,max(q.y,q.z)),0.)-r;
}
float stroke(F p,F a,F b,float w){
 F axis=normalize(b-a);p-=(b+a)*.5;
 return rect(F(dot(p,axis),dot(p,F(-axis.y,axis.x))),F(.5*length(b-a)+.004,w),.004);
}
float wedge(F p,float r,float w,float a,float b){
 float angle=atan2(p.y,p.x);
 if(angle<a)angle+=TAU;
 if(angle<=b)return abs(length(p)-r)-w;
 return min(length(p-r*F(cos(a),sin(a))),length(p-r*F(cos(b),sin(b))))-w;
}
// Block numeral tooling with inset unit marks, in local end-cap coordinates.
float stamp(F p){
 p=rotate2(p,.069);
 float d=2.;
 if(p.y>-.183){
   F a=p+F(.178,-.105);
   float w=.048;
   d=wedge(a-F(0,.106),.102,w,-.661,3.14159);
   d=min(d,stroke(a,F(.080,.043),F(-.107,-.182),w));
   d=min(d,rect(a-F(.001,-.205),F(.151,w),.004));
   d=min(d,rect(a-F(-.103,-.195),F(.048,.029),.004));
   F b=p-F(.177,.105);
   d=min(d,rect(b-F(.005,.207),F(.144,.047),.005));
   d=min(d,rect(b-F(-.099,.115),F(.046,.132),.006));
   d=min(d,rect(b-F(-.071,.02),F(.075,.046),.005));
   d=min(d,wedge(b-F(.001,-.081),.101,.046,0.,1.571));
   d=min(d,rect(b-F(.102,-.091),F(.046,.022),.008));
   d=min(d,wedge(b-F(.001,-.106),.101,.047,3.1416,6.2832));
 }
 F t=p+F(0,.305);
 d=min(d,rect(t-F(-.118,0),F(.018,.079),.003));
 d=min(d,rect(t-F(-.079,-.062),F(.057,.017),.002));
 d=min(d,rect(t-F(.023,0),F(.018,.079),.002));
 for(int i=-1;i<=1;i+=2) {
  F v=t-F(.062,i*.037);
  float oval=rect(v,F(.066,.043),.039);
  d=min(d,max(oval,-rect(v-F(0,0),F(.032,.014),.013)));
 }
 d=min(d,rect(F(abs(t.x)-.235,t.y),F(.045,.006),.002));
 return d;
}
void take(thread F &a,float x,float mat){if(x<a.x)a=F(x,mat);}
F field(V w) {
 // Three dumbbells. The hero is the last weight on the rack.
 V p=w;
 p.x-=clamp(round(p.x/2.24),-2.,0.)*2.24;
 float r=length(p.xy), z=abs(p.z);
 F a=F(rect(F(r,z),F(.156,1.18),.014),1.);
 take(a,rect(F(r,z-.978),F(.21,.088),.017),2.);
 take(a,rect(F(r,z-1.081),F(.328,.074),.032),3.);
 take(a,rect(F(r,z-1.53),F(.878,.42),.103),4.);
 take(a,rect(F(r,z-1.53),F(.887,.283),.021),5.);
 take(a,rect(F(r,abs(z-1.53)-.247),F(.891,.012),.007),3.);
 take(a,rect(F(r,z-1.53),F(.89,.212),.011),4.);
 take(a,rect(F(r,z-1.935),F(.713,.044),.031),3.);
 take(a,rect(F(r,z-1.961),F(.663,.029),.012),6.);
 take(a,rect(F(r,z-1.979),F(.637,.021),.016),7.);
 take(a,length(F(r-.562,z-1.999))-.0061,6.);
 take(a,length(F(r-.616,z-1.999))-.0038,3.);
 take(a,length(F(r-.744,z-1.95))-.0043,3.);
 take(a,length(F(r-.584,z-1.999))-.0028,3.);
 // Rubber rests on a channel with machined lips and a powder-coated beam.
 V bed=V(w.x+2.2,w.y+1.021,z-1.532);
 V saddle=V(abs(p.x)-.43,p.y+.872,z-1.526);
 take(a,box(saddle,V(.089,.111,.31),.033),4.);
 take(a,box(V(saddle.x,saddle.y+.091,saddle.z),V(.066,.014,.295),.01),3.);
 take(a,box(bed,V(3.41,.134,.38),.039),8.);
 take(a,box(V(bed.xy,abs(bed.z)-.368),V(3.423,.138,.037),.018),3.);
 take(a,box(V(p.x,p.y+1.309,p.z),V(.158,.16,1.786),.029),8.);
 take(a,box(V(w.x-1.,w.y+2.46,w.z),V(.177,1.39,1.531),.05),8.);
 return a;
}
V normalAt(V p){
 const F o=F(.0007,0.);
 return normalize(V(field(p+o.xyy).x-field(p-o.xyy).x,
                    field(p+o.yxy).x-field(p-o.yxy).x,
                    field(p+o.yyx).x-field(p-o.yyx).x));
}
float occlusion(V p,V n){
 float ao=0.;
 for(int i=0;i<4;i++){
  float r=.022*exp2(1.55*float(i));
  ao+=max(0.,1.-field(p+n*r).x/r);
 }
 return max(.13,1.-ao*.32);
}
float shadow(V p,V d){
 float h=.025,s=1.;
 for(int i=0;i<13;i++){
  float f=field(p+d*h).x;
  s=min(s,5.*f/h);h+=max(f,.015);
  if(h>3.7||s<.02)break;
 }
 return saturate(s);
}
float lobe(V ray,V axis,float spread){
 return exp(-max(0.,1.-dot(ray,normalize(axis)))*spread);
}
float softbox(V d,V axis,V up,F aperture,float blur){
 axis=normalize(axis);V side=normalize(cross(axis,up));up=cross(side,axis);
 float facing=dot(axis,d);
 if(facing<.07)return 0.;
 F u=F(dot(d,side),dot(d,up))/facing;
 return 1.-smoothstep(-blur,blur,rect(u,aperture,.028));
}
V reflection(V d,V p,float rough){
 float b=rough;
 V c=sky*(.013+.047*saturate(d.y));
 c+=sky*softbox(d,V(-.75,.66,.43)-p*.044,V(.32,1,0),F(.62,.095),b)*1.32;
 c+=V(.74,.82,1.)*softbox(d,V(-.85,.24,-.31)-p*.051,V(-.34,1,0),F(.048,.67),b*.5)*1.56;
 c+=sky*softbox(d,V(.28,.94,.07)-p*.082,V(.1,1,0),F(.62,.27),b)*.68;
 c+=tungsten*softbox(d,V(.31,.64,-.78)-p*.09,V(.24,1,.03),F(.67,.145),b)*3.6;
 c+=tungsten*softbox(d,V(.83,.12,-.38)-p*.073,V(.08,1,0),F(.091,.58),b)*1.12;
 c+=sky*lobe(d,V(-.52,.77,.48),5.)*.19+tungsten*lobe(d,V(.43,.33,-.73),21.)*.87;
 return c;
}
// Distant windows, practical fixtures, uprights and streaks on the glass.
V studio(V eye,V d) {
 V p=eye+d*((-7.7-eye.x)/d.x);
 F uv=F(p.z,p.y);
 F window=F(unit(uv.x,2.42),unit(uv.y-.4,3.45));
 float frame=1.-smoothstep(0.,.02,rect(window,F(1.155,1.654),.02));
 V col=sky*(.015+.061*noise(uv*.53))*(.1+.9*frame);
 col*=.45+.55*smoothstep(-2.,3.,uv.y);
 F rows=uv*F(3.2,4.);
 float h=hash(floor(rows));
 float spot=length((fract(rows)-.5)*F(1.,1.4));
 if(h>.887)col+=mix(sky,tungsten,step(.933,h))*frame*smoothstep(.15,.06,spot)*2.6;
 F tube=rotate2(uv-F(.4,3.07),-.145);
 float light=rect(F(unit(tube.x,5.5),abs(tube.y)-.1),F(2.46,.037),.026);
 col+=V(.55,.76,1.)*exp(-max(light,0.)*3.)*.23;
 col+=V(.8,.92,1.)*(1.-smoothstep(.0,.016,light))*5.5;
 F strip=rotate2(uv-F(-4.75,1.4),.32);
 col+=tungsten*exp(-21.*abs(strip.x))*2.9;
 float pole=abs(unit(p.z-.44,5.13));
 col*=.05+.95*smoothstep(.153,.171,pole);
 col+=V(.04,.068,.1)*exp(-260.*abs(pole-.151));
 return col;
}
V render(V eye,V rd,thread float& depth){
 float t=.24; F h=F(0.);
 for(int i=0;i<90;i++){
  V p=eye+rd*t;
  h=field(p);
  if(h.x<.00068)break;
  t+=h.x;
  if(t>14.2)break;
 }
 depth=t;
 if(t>14.2||h.x>.0012){depth=48.;return studio(eye,rd);}
 V p=eye+rd*t;
 V q=p; q.x-=clamp(round(p.x/2.24),-2.,0.)*2.24;
 V n=normalAt(p);
 float r=length(q.xy),a=atan2(q.y,q.x),z=abs(p.z),m=h.y;
 V base=V(.038,.046,.057);
 float rough=.26,spec=.075;
 F st=F(a*.88,z);
 float wear=noise(q.xy*4.1)*.53+noise(q.yz*5.3)*.47;
 float grit=hash(floor(F(r+a,z+r)*383.));
 float brush=noise(F(a*7.,r*431.));
 float text=0.;
 if(m==4.||m==7.||m==8.){
  F uv=(m==7.)?q.xy:(m==8.?q.xz+q.y:st);
  float bump=noise(uv*138.)-.5;
  rough=.29+grit*.105;
  n=normalize(n+V(bump,noise(uv*212.)-.5,noise(uv*96.)-.5)*.085);
  base*=.56+wear*.72+bump*.43;
  spec=.045;
  if(m==4.&&z>1.1){
    float grain=noise(F(a*96.,z*478.));
    float tears=pow(noise(F(a*18.,z*119.)),6.)*2.2;
    float streaks=noise(F(a*4.,z*226.));
    float nick=noise(F(a*29.+r*14.,z*99.));
    float center=1.-smoothstep(.205,.229,abs(z-1.53));
    base*=.70+.5*grain+.25*grit+.70*tears;
    spec+=center*(.041+.039*streaks+.062*tears);
    base+=center*V(.047,.056,.084)*(.62+.95*streaks);
    n=normalize(n+V(.02*(grain-.5),.01*grit,.047*(streaks-.5))*(1.+tears));
    if(z>1.91)base+=V(.19,.18,.16)*smoothstep(.79,.94,nick)*smoothstep(.63,.85,r);
  }
  if(m==7.){
    float swirl=sin(2.*a+.16-.43*p.x)*.5+.5;
    float rings=noise(F(a*1.4,r*676.));
    base=V(.035,.043,.054)*(.4+.25*wear+.57*brush+.25*grit+.27*rings);
    base+=V(.18,.21,.28)*pow(swirl,7.)*(.16+.84*rings)*.83;
    base*=1.-.46*smoothstep(.504,.626,r);
    float taper=smoothstep(.57,.629,r);
    float turns=unit(a+.146,TAU/114.);
    base*=1.-taper*.86*(1.-smoothstep(.002,.008,abs(turns)));
    spec=.15;
    F cap=rotate2(q.xy,(q.x-p.x)*.115);
    float dist=stamp(cap);
    float lip=exp(-abs(dist)*320.);
    text=(1.-smoothstep(-.0005,.002,dist));
    if(lip>.004){
      F g=F(stamp(cap+F(.0015,0))-dist,stamp(cap+F(0,.0015))-dist);
      n=normalize(n+V(g*510.,0.)*lip);
    }
    float chips=noise(q.xy*58.);
    float abrasion=pow(noise(rotate2(q.xy,.83)*F(18,290)),7.);
    float pigment=.52+.28*wear+.22*grit-.28*step(.963,grit)-.35*step(.89,chips)-.67*abrasion;
    pigment*=.72+.28*smoothstep(-.28,.31,cap.y);
    base=mix(base,V(.92,.85,.71)*pigment,text);
    base*=1.-.79*lip;
    spec=mix(spec,.085,text);
    // Countersunk hex fasteners and the glancing highlight inside each socket.
    F bolt=F(length(q.xy)*cos(unit(a+.07,TAU/4.))-.496,length(q.xy)*sin(unit(a+.07,TAU/4.)));
    float br=length(bolt);
    if(br<.049){
      float hex=br*cos(unit(atan2(bolt.y,bolt.x)+.5,TAU/6.));
      float chamfer=exp(-abs(br-.039)*360.);
      float inside=exp(-abs(hex-.016)*310.);
      n=normalize(n+V(bolt*22.*(chamfer-inside),0.));
      base=V(.128,.15,.18)*(.67+.73*grit)*smoothstep(.015,.021,hex)*(1.-smoothstep(.043,.048,br));
      spec=.66*smoothstep(.015,.019,hex)*(1.-smoothstep(.041,.045,br));
    }
  }
 } else {
  spec=m==6.?.71:.47;
  base=V(.105,.111,.123);
  rough=.11;
  if(m==3.){base=V(.051,.068,.09);spec=.28;}
  if(m==5.){base=V(.04,.048,.065);spec=.23;}
  if(m==1.){
    F u=F(.156*a,z);
    F k=cos(F(u.x+u.y,u.x-u.y)*265.);
    float cut=saturate((.897-z)*250.)*smoothstep(.034,.039,abs(unit(z-.084,.572)));
    float knurl=(k.x+k.y)*.11;
    V tangent=V(-sin(a),cos(a),0.);
    n=normalize(n+cut*(tangent*knurl+V(0.,0.,(k.x-k.y)*.155)));
    base=V(.14,.17,.22)*(.74+.3*cut*knurl);
    spec=.56;
  }
  if(m!=1.)n=normalize(n+V(.01*grit,.015*grit,.035*(noise(F(a*4.,z*390.))-.5)));
  spec*=.72+.37*brush+.21*grit;
 }
 V rim=normalize(V(.4,.64,-.65)),key=normalize(V(-.39,.84,.59));
 float o=occlusion(p,n);
 float backlit=shadow(p+n*.005,rim);
 float edge=pow(1.-max(0.,dot(n,-rd)),4.);
 V lit=base*(sky*(.20+.86*saturate(dot(n,key)))+tungsten*(.16+1.68*saturate(dot(n,rim))*backlit));
 V ref=reflect(rd,n);
 V env=reflection(ref,p,rough);
 V color=lit+env*(spec+edge*.29);
 if(m==7.){
   // A narrow cooler practical passes over the brushed face as the lens moves.
   float strip=softbox(ref, V(-.80,-.269,.548)-p*.018,V(.43,1.,0),F(.051,.42),.13);
   color+=V(.33,.49,.9)*strip*mix(.115,.027,text)*(.3+brush);
 }
 if(r>.852&&m==4.){
   float gm=noise(F(a*4.8,z*314.));
   color*=.72+.42*gm;
   V silver=V(.57,.68,.86);
   float strip=softbox(ref,V(-.22,.97,-.41)-p*.055,V(.0,1.,.0),F(.54,.058),.11);
   color+=silver*strip*(.07+.16*gm);
   color+=silver*pow(saturate(dot(n,normalize(V(.98,.19,0.)))),28.)*(.039+.045*gm);
 }
 if(m==8.)color*=.75+.15*noise(p.xz*5.1);

 if(m==1.)color*=V(.47,.76,.94);
 if(m==7.)color+=sky*.16*pow(saturate(n.x*.56+n.y*.79+n.z*.23),6.);
 if(m==4.)color+=sky*.07*pow(saturate(dot(n,key)),3.)*(.6+.55*grit);
 color+=tungsten*backlit*edge*1.41*saturate(n.y+.27);
 color*=o*(.78+.29*wear);
 color+=V(.008,.013,.026)*smoothstep(6.,12.,t);
 return color;
}
kernel void photograph(texture2d<half,access::write> dest [[texture(0)]],constant float4& cfg [[buffer(0)]],uint2 id [[thread_position_in_grid]]){
 F xy=F(id);if(any(xy>=cfg.xy))return;
 V c=0.;float coc=0.;
 for(int i=0;i<int(cfg.w);i++){
 // 180-degree shutter. Integrate camera motion with aperture samples.
 float dt=((float(i)+hash(xy+.059))/cfg.w-.5)/48.;
 float u=saturate((cfg.z+dt)/2.5);
 V target=V(.31-.28*u,.06-.075*u,.805+.26*u);
 V eye=target+mix(V(4.94,1.99,3.76),V(3.16,1.18,3.61),u);
 V fwd=normalize(target-eye),right=normalize(cross(fwd,V(0,1,0))),up=cross(right,fwd);
 float focus=dot(V(0,.04,2.)-eye,fwd)+.77*(1.-smoothstep(.0,.53,u));
  F seed=xy+F(1.1,2.3)*float(i);
  F uv=rotate2((xy+F(hash(seed+.47),hash(seed+1.54))-cfg.xy*.5)/cfg.y,-.043);
  uv.y=-uv.y;
  float theta=2.399963*float((i*37)%int(cfg.w))+TAU*hash(xy+.3);
  float rad=sqrt((float((i*37)%int(cfg.w))+hash(seed+.91))/cfg.w)*.101;
  V off=(right*cos(theta)+up*sin(theta))*rad;
  V d=normalize(fwd*1.88+right*uv.x+up*uv.y);
  V lens=eye+d*focus/dot(d,fwd);
  float depth=0.;
  c+=render(eye+off,normalize(lens-eye-off),depth);
  coc+=abs(1./max(.01,depth*dot(d,fwd))-1./focus)*.101*1.88*cfg.y;
 }
 dest.write(half4(half3(min(c/cfg.w,V(10.))),coc/cfg.w),id);
}
V tap(texture2d<half,access::read> src,F p,F size){return V(src.read(uint2(clamp(p,F(0),size-1))).rgb);}
kernel void develop(texture2d<half,access::read> src[[texture(0)]],constant float4& q[[buffer(0)]],device uchar4* buffer[[buffer(1)]],uint2 id[[thread_position_in_grid]]){
 F xy=F(id);if(any(xy>=q.xy))return;
 F uv=xy/q.xy-.5;
 V c=tap(src,xy,q.xy);
 float blur=.53+1.22*smoothstep(2.5,11.,float(src.read(id).a));
 if(blur>.6){
   V filtered=V(0.);float weights=0.;
   for(int j=-3;j<=3;j++) for(int k=-3;k<=3;k++){
     float weight=exp(-float(j*j+k*k)/max(.1,blur*blur*1.8));
     filtered+=weight*tap(src,xy+F(j,k),q.xy);
     weights+=weight;
   }
   c=filtered/weights;
 }
 V bloom=0.,streak=0.;
 float a=hash(xy)*TAU;
 for(int i=0;i<36;i++){
  float r=(float(i)+.5)/36.;
  F v=F(cos(a),sin(a));a+=2.39996;
  bloom+=max(V(0),tap(src,xy+v*(1.+r*r*44.)*(q.y/900.),q.xy)-.62);
  streak+=max(V(0),tap(src,xy+F(v.x*165.*r,v.y*1.5),q.xy)-1.65);
 }
 c+=.41*bloom/36.+.16*streak/36.;
 c*=1.06-1.56*dot(uv,uv);
 c=max(c-.008,V(0));
 c=saturate(c*(2.51*c+.03)/(c*(2.43*c+.59)+.14));
 c=pow(c,V(.475));
 c+=.018*(hash(xy+fract(q.z*13.43))-.5);
 buffer[id.y*uint(q.x)+id.x]=uchar4(uchar3(saturate(c)*255.),255);
}
