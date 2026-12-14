// The Relay / exterior. All dimensions in metres, apartment window centred on the origin.
#include <metal_stdlib>
using namespace metal;
#define V float3
#define P float2
#define S smoothstep
constant V dusk=V(.195,.44,1.), gold=V(1.,.36,.078), lamp=V(1.,.485,.175);
constant float tau=6.283185307;
float hash(P p){
    uint2 a=as_type<uint2>(int2(floor(p)));
    uint h=a.x*1664525u + a.y*1013904223u;
    h^=h>>16;h*=0x7feb352du;h^=h>>15;h*=0x846ca68bu;h^=h>>16;
    return float(h) / 4294967296.;
}
float n(P p){
    P i=floor(p),a=fract(p);a=a*a*(3.-2.*a);
    return mix(mix(hash(i),hash(i+P(1,0)),a.x),mix(hash(i+P(0,1)),hash(i+1.),a.x),a.y);
}
float cloud(P p){
    float a=0.,g=.5;
    for(int k=0;k<6;k++){ a+=g*n(p);p=P(1.89*p.x-.91*p.y,.91*p.x+1.89*p.y)+20.;g*=.5;}
    return a;
}
float sq(float a){return a*a;}
float keep(float x,float w){return 1.-S(w-.004,w+.004,abs(x));}
float repeat(float p,float w){return (fract(p/w+.5)-.5)*w;}
float rect(P p,P b){P q=abs(p)-b;return max(q.x,q.y);}
float seg(P p,P a,P b){
    P e=b-a;return length(p-a-e*saturate(dot(p-a,e)/dot(e,e)));
}
float box(V ro,V rd,V lo,V hi){
    V a=(lo-ro)/rd,b=(hi-ro)/rd;
    V k=min(a,b),m=max(a,b);
    float hit=max(max(k.x,k.y),k.z);
    return hit>0. && hit<min(min(m.x,m.y),m.z)?hit:1e5;
}
V sky(V rd,float t){
    float vapor=cloud(P(rd.x*5.3+t*.022,rd.y*18.+16.));
    float storm=cloud(P(rd.x*2.-3.,rd.y*11.-5.));
    float band=exp(-sq((rd.y+.032)*5.6));
    V c=mix(V(.004,.009,.027),V(.074,.165,.32),band);
    c*=.24+1.13*vapor+.68*storm;
    c+=V(.15,.074,.024)*exp(-sq((rd.y+.019)*13.))*storm;
    return c;
}

// Bands of lights fall off in the rain and the long lens compresses the skyline.
V tower(P p,float w,float seed,float floorH,float depth,float t){
    P uv=P(p.x/(1.12+seed*.83),p.y/floorH);
    P pane=abs(fract(uv)-.5);
    float column=hash(P(floor(uv.x),seed*999));
    float row=hash(P(floor(uv.y),seed*500));
    float id=hash(floor(uv)+floor(seed*2000.));
    float edge=abs(p.x)/w;
    float side=step(.42+.31*seed,p.x/w);
    float reflect=.003+.018*sq(column)*(.1+.9*step(.36,seed));
    V col=dusk*(.002+reflect*(.45+.55*id)+.009*side);
    if(pane.y<.22+.15*seed && pane.x<.385 && p.y>2.8){
        float rank=id+row*.47+column*.027;
        V tint=mix(V(.30,.53,1.),V(1.,.54,.23),step(.44,hash(P(row*50,seed*45)+id*1.5)));
        float v=step(1.024+.092*seed,rank)*(.06+1.1*pow(id*column,2.5));
        col+=tint*v*(.41+.59*step(pane.y,.21));
        if(pane.x<.03 || pane.y<.022)col*=.54;
    }
    if(p.y<.14 || abs(edge-.975)<.005)col+=dusk*.04;
    if(seed>.79 && p.y>.85 && p.y<1.11)col+=V(.57,.57,.6)*(.018+.091*row);
    if(p.y>0. && p.y<1.9) col*=.31+.64*step(.92,p.y);
    if(seed>.43 && pane.x>.477)col+=dusk*.012;
    col*=1.-.46*side;
    if(depth>190. && (hash(P(seed*821.,floor(p.y/4.)))>.91))
        col+=gold*step(.3,column)*.046*(1.-S(.04,.26,abs(pane.y-.3)));
    if(row<.05)col*=.34;
    if(seed>.89 && p.y>2.8 && p.y<3.04)col+=dusk*.17;
    return col;
}

V skyline(V ro,V rd,float time,thread float &depth){
    V col=sky(rd,time);
    depth=1000.;
    for(int row=0;row<11;row++){
        float r=float(row),gap=20.+r*3.7,z=-46.-r*21.-r*r*4.8;
        float x=ro.x+rd.x*((z-ro.z)/rd.z);
        float grid=floor(x/gap+.31*r);
        P key=P(grid,124.+r);
        float seed=hash(key);
        float center=(grid+.5-.31*r)*gap;
        float w=(.23+.254*hash(key+9.))*gap;
        float rise=hash(key+3.);
        float height=-12.+r*2.3+(.65+1.84*r)*pow(rise,3.)*6.2+4.*seed;
        float dz=(z-ro.z)/rd.z;
        P p=P(x-center,height-ro.y-rd.y*dz);
        float dx=abs(p.x);
        float top=rise*7.;
        if(p.y>0. && dx<w){
            col=tower(p,w,seed,2.86+.81*rise,dz,time);
        }else if(p.y>-top && dx<w*.53 && p.y<0.){
            col=tower(p+P(1.,top),w*.53,seed,3.7,dz,time)*.63;
        }else if(seed>.72 && abs(p.x-w*.22)<.067 && p.y<0. && p.y>-11.){
            col=dusk*.012;
        }else if(seed>.72 && length(p-P(w*.22,-11.))<.21){
            col=V(2.,.085,.016)*(.75+.25*sin(time*4.+seed*40.));
        }else continue;
        depth=dz;
        break;
    }
    if(depth>950.)return col;
    float fog=(1.-exp(-max(depth-35.,0.)*.0026))*(.68+.71*cloud(P(rd.x*3.,rd.y*10.+1.)));
    V haze=mix(V(.011,.021,.044),V(.055,.108,.212),S(-.275,.055,rd.y));
    float scatter=exp(-sq((rd.y+.145)*6.));
    return mix(col,haze,min(.84,fog)) + V(.044,.023,.008)*scatter*fog;
}

// A desk, linen lamp, Venetian blind, shelves and a potted fig are visible behind real glazing.
V apartment(P p,V rd,float time){
    P back=p+rd.xy*(-3.3/rd.z);
    P light=p+rd.xy*(-.94/rd.z);
    P desk=p+rd.xy*(-.57/rd.z);
    P lampPos=P(-.38,-.12);
    V c=gold*(.124+.67*exp(-.48*length(back-P(.4,-.12))));
    c*=.88+.24*n(back*5.);
    c+=V(.2,.12,.058)*S(-1.1,1.9,back.y);
    if(back.y>1.35)c*=.57;
    if(back.y>1.41)c+=lamp*.32;
    if(back.x>1.68){
        c*=.18;
        if(abs(repeat(back.y,.45))<.028)c=gold*.013;
        else if(repeat(back.y,.45)<.10)c+=gold*.19*hash(floor(back*P(13.,2.2)));
    }
    float frame=rect(back-P(.95,.39),P(.43,.51));
    if(frame<0.)c=gold*(frame<-.039?.057+.32*cloud(back*4.):.015);
    P l=light-lampPos;
    float d=length(l);
    c+=gold*(.38/(.035+1.9*d*d));
    if(abs(l.x)<.014 && l.y<-.06)c=gold*.068;
    if(abs(l.y)<.128 && abs(l.x)<.207-.32*l.y)c=lamp*(5.+1.15*(1.-l.y*4.));
    if(abs(l.y+.126)<.014 && abs(l.x)<.245)c=V(1,.74,.38)*8.;
    if(desk.y<-.65 && desk.y>-.729)c=gold*.018;
    if(rect(desk-P(.27,-.49),P(.296,.16))<0.)c=V(.012,.008,.009);
    if(rect(desk-P(.37,-.642),P(.41,.018))<0.)c=gold*.019;
    if(rect(desk-P(-.87,-.58),P(.072,.067))<0. || abs(length(desk-P(-.949,-.575))-.043)<.011)c=gold*.073;
    if(rect(desk-P(.838,-.593),P(.16,.057))<0.)c=gold*.039;
    if(rect(desk-P(.836,-.584),P(.154,.018))<0.)c=gold*.13;
    if(length(desk-P(.27,-.49))<.011)c=lamp*.23;
    if(desk.y<-.69)c*=.13;
    P plant=p+rd.xy*(-.38/rd.z)-P(1.13,-.76);
    if(abs(plant.x)<.153+plant.y*.13 && abs(plant.y)<.19)c=gold*.035;
    for(int j=0;j<13;j++){
        float k=float(j);
        P root=P(.04*sin(k*.86),.11+k*.066);
        P end=root+P((j%2==0?1.:-1.)*(.17+.11*sin(k*1.34)),.11+.102*cos(k));
        float a=saturate(dot(plant-root,end-root)/dot(end-root,end-root));
        if(seg(plant,root,end)<.007+.058*sin(3.14159*a*a))c=gold*.026;
    }
    if(abs(plant.x-.04*sin((plant.y-.11)*13.))<.009 && plant.y<1.05)c=gold*.021;
    float folds=.73+.12*sin(38.*p.x+sin(p.y*1.6))+.07*sin(81.*p.x);
    if(abs(p.x)>1.12+.12*sin(p.y*2.4)+.025*sin(time*2.))c=lamp*folds*(.46-.19*p.x);
    if(p.y>.81+.026*p.x && abs(repeat(p.y+.026*p.x,.058))<.016)c*=.28;
    return c;
}

V apartmentWall(V hit,V rd,float time){
    bool side=hit.z<-.01;
    float x=side?-hit.z-4.1:hit.x;
    float h=hit.y;
    P p=P(repeat(x,4.06),repeat(h,3.86));
    P id=floor(P(x/4.06,h/3.86)+.5);
    bool hero=all(id==P(0)) && !side;
    float floorId=hash(id+P(42,8));
    float width=1.49;
    float chance=hash(id+P(11,31));
    float brick=h/.105;
    P st=P(x/.25+floor(brick)*.5,brick);
    P gaps=abs(fract(st)-.5);
    float seam=S(.445,.5,max(gaps.x,gaps.y));
    V c=mix(V(.007,.009,.016),V(.022,.026,.041),.32+hash(st)*.33+.22*seam);
    float sun=.5+.48*n(P(x*.38,h*.7));
    c*=.53+sun*.58;
    c+=dusk*.009*sq(n(P(x*3.,h*.19)));
    if(side)c*=.63;
    c*=1.-.55*exp(-abs(p.y-1.72)*8.);
    float aperture=rect(p,P(width,1.28));
    if(aperture<.11)c*=.51;
    if(aperture<.048)c=dusk*.044*(p.x<0.?.8:.27);
    if(aperture<0.){
        P inside = p+P(.125*rd.x/abs(rd.z),.11*rd.y/abs(rd.z));
        if(rect(inside,P(width,1.28))<0.){
            if(hero)c=apartment(inside,rd,time);
            else{
                c=dusk*(.011+.027*chance+.016*p.y+.014*n(hit.xy));
                c+=V(.003,.003,.006);
                c*=.18+.82*S(-.34,.34,n(P(x*.49+12.,h*.74+7.))-.45);
                if(floorId>.81)c+=lamp*(.028+.015*sin(x*48.))*(1.-S(.7,1.,abs(p.x)));
                if(chance>.6 && abs(repeat(p.y,.095))<.018)c*=.41;
            }
            float sash=min(abs(inside.x),abs(abs(inside.x)-.826));
            bool frame=sash<.025 || abs(inside.y-.51)<.028 || abs(inside.y+.58)<.019;
            if(frame)c=hero?V(.027,.015,.009):dusk*.006;
            c+=dusk*(.007+.021*sq(n(P(x*2.,h*.16))));
            if(hero)c+=gold*.043*exp(-6.*abs(inside.x+.98));
        }
    }
    if(hero && aperture>.0)c+=gold*.075*exp(-aperture*7.);
    if(abs(p.y+1.34)<.073 && abs(p.x)<1.67){
        c=mix(V(.005,.006,.011),dusk*.115,S(-1.31,-1.27,p.y));
        if(hero)c+=gold*.27*exp(-sq((p.x+.76)*1.4))*S(-1.35,-1.275,p.y);
    }
    if(abs(p.y-1.34)<.088 && abs(p.x)<1.62)c*=1.8;
    if(abs(p.x)>1.78)c*=1.35;
    if(abs(p.x)>1.91)c*=.49;
    if(abs(p.x)>1.969)c+=dusk*.032;
    // Air conditioner housings with wet upper edges.
    if(!hero && chance>.42 && abs(p.x-.35)<.64 && abs(p.y+.998)<.282){
        c=V(.012,.014,.019);
        if(p.y>-.761)c=dusk*.062;
        else if(p.x<.66 && p.y> -1.208 && abs(repeat(p.y,.041))<.011)c*=.28;
        if(abs(p.x-.748)<.024)c+=dusk*.04;
    }
    // Runoff and intermittent blue reflections from passing traffic on the wet masonry.
    float wet=n(P(x*3.,h*.35+time*.11));
    float passing=exp(-sq((x+4.-4.2*time)*.16)-sq((h+6.)*.18));
    c+=dusk*(.011+.018*passing)*sq(wet)*S(.005,.12,aperture)*(.64+.36*seam);
    if(h>5.4){
        c=dusk*(.009+.011*step(.02,repeat(h,.17)));
        if(abs(repeat(h,.175))<.018)c+=dusk*.08;
        if(h>5.96)c=dusk*.12;
    }
    if(h<5.48 && h>5.04)c*=.33;
    if(!side && h<5.45 && abs(x+1.921)<.064){
        float spec=exp(-sq((x+1.947)*55.));
        c=dusk*(.004+.047*spec)*(.63+.37*wet);
        if(abs(p.y+.47)<.036)c+=dusk*.03;
    }
    return c;
}

// Timber tank, bolts, riveted retaining bands, weather cap and braced steel legs.
void waterTower(V ro,V rd,thread V &c,thread float &depth){
    V o=ro-V(-20.,.56,-7.);
    float z=-o.z/rd.z;
    if(z>depth+4.)return;
    P p=o.xy+z*rd.xy;
    float x=abs(p.x),y=p.y;
    if(x>9.)return;
    if(x<4.3){
        float d=dot(rd.xz,rd.xz);
        float b=dot(o.xz,rd.xz);
        float disc=b*b-d*(dot(o.xz,o.xz)-4.);
        if(disc>=0.){
            float h=(-b-sqrt(disc))/d;
            V hp=o+rd*h;
            float phase=atan2(hp.z,hp.x)*2.;
            float a=hp.y;
            if(a>-2.2 && a<1.69){
                depth=h;
                float slat=hash(P(phase*9.,723));
                float rim=pow(1.-abs(dot(normalize(rd.xz),hp.xz*.5)),3.);
                c=V(.004,.005,.008)+dusk*(.005*slat+.073*rim+.004*step(0.,hp.x));
                if(abs(repeat(a,.49))<.023)c=dusk*(.053*rim+.006);
                if(abs(repeat(phase,.12))<.008)c*=.58;
            }
        }
        if(y>=1.54 && y<2.53-.44*x && x<2.2){
            depth=z;
            c=dusk*(.006+.051*S(1.64,2.01,y)*S(-1.,1.,p.x));
            if(y>2.46-.44*x)c+=dusk*.077;
        }
        if(y>=2.37 && y<3.13 && x<.038){depth=z;c=dusk*.008;}
        if(y< -2.07 && y> -5.67 && x<2.1){
            if(y> -2.39 || abs(x-1.47)<.081 || abs(x-.77)<.05 ||
               abs(x-.88*abs(y+3.89))<.062 || abs(repeat(y+.17,1.14))<.031){
                depth=z;c=dusk*.007;
            }
        }
        if(y>-5.5 && y<1.92 && (abs(p.x+2.19)<.029 || abs(p.x+1.8)<.021 ||
            (abs(p.x+2.)<.22 && abs(repeat(y,.33))<.024))){
            depth=z-.57;c=dusk*.014;
        }
        if(y>-2.4 && y< -1.37 && x<2.52 && (y< -2.23 || abs(y+1.42)<.03 ||
             abs(repeat(p.x,.47))<.019)){depth=z-1.;c=dusk*.012;}
    }
    float h=box(o,rd,V(-9.,-65.,-3.7),V(7.2,-5.31,3.82));
    if(h<depth){
        V hit=o+h*rd;
        depth=h;
        c=dusk*(.006+.005*n(hit.xy*P(3.,.2)));
        if(abs(hit.y+5.39)<.056)c=dusk*.081;
        float panel=abs(repeat(hit.x,3.1));
        if(panel>1.36)c*=1.53;
        if(hit.y< -6.41 && abs(repeat(hit.y+.2,3.6))<1.18 && panel<1.1){
            c=dusk*(.021+.011*n(hit.xy));
            if(abs(repeat(hit.x,.72))<.037 || abs(repeat(hit.y,.81))<.032)c*=.2;
        }
    }
}

void fireEscape(V ro,V rd,thread V &c,thread float &depth){
    for(int i=0;i<3;i++){
        float z=.53+.53*float(i);
        float dist=(z-ro.z)/rd.z;
        P p=ro.xy+rd.xy*dist-P(4.05,0.);
        float x=abs(p.x);
        if(x>1.78 || p.y>3.59 || dist>=depth)continue;
        float h=repeat(p.y+1.46,3.86);
        bool bars=abs(h)<.091 || (x>1.54 && h<-.02 && h>-.3);
        float spec=step(.053,h);
        if(i==1){
            float k=fract((p.y+1.46)/3.86);
            float u=p.x-2.5*(k-.5);
            bars=bars || abs(u)<.09 || abs(u+.61)<.035 ||
                 (abs(u+.295)<.315 && abs(repeat(p.y,.305))<.019) ||
                 (abs(u)<.23 && abs(repeat(p.y,.262))<.027);
            if(abs(u)<.08)spec=.24;
        }
        if(i==2 && h>.08 && h<1.08){
            bars=bars || h>1.03 || abs(h-.67)<.019 ||
                abs(repeat(p.x,.166))<.014 || abs(repeat(p.x,.88))<.031;
            spec=h>1.05?1.:.12;
        }
        if(i==2 && abs(p.x+1.66)<.021 && p.y> -4.9 && p.y<2.61)bars=true;
        if(bars){c=dusk*(.004+.029*spec);depth=dist;}
    }
}

V camera(V ro,V rd,float t,thread float &depth){
    V c=skyline(ro,rd,t,depth);
    float h=box(ro,rd,V(-6.05,-86.,-13.),V(12.,6.,0.));
    if(h<depth){
        depth=h;
        V hit=ro+rd*depth;
        c=apartmentWall(hit,rd,t);
        if(hit.y>5.999)c=dusk*.104;
    }
    // Roofline chimneys and flues.
    for(int i=0;i<5;i++){
        float x=float(i)*3.7-5.3;
        float z=-2.-hash(P(i,1))*9.;
        float high=6.2+hash(P(0,i))*1.4;
        h=box(ro,rd,V(x,5.,z),V(x+.42,high,z+.54));
        if(h<depth){depth=h;c=dusk*.018;}
        h=box(ro,rd,V(x-.04,high,z-.04),V(x+.46,high+.12,z+.58));
        if(h<depth){depth=h;c=dusk*.042;}
    }
    // A rooftop aerial with a guy wire and louvered ventilation plant.
    float roof=(-2.1-ro.z)/rd.z;
    if(roof<depth){
        P m=ro.xy+roof*rd.xy-P(5.58,6.);
        if(m.y>0. && m.y<3.42){
            if(abs(m.x)<.028 || seg(m,P(0.,2.71),P(-1.38,.03))<.011 ||
               seg(m,P(0.,2.71),P(1.03,.03))<.011 ||
               (m.y>2.56 && abs(repeat(m.y,.295))<.019 && abs(m.x)<1.1-m.y*.215)){
                c=dusk*.017;depth=roof;
            }
        }
        P grille=m+P(8.,0.);
        if(abs(grille.x)<1.06 && grille.y>0. && grille.y<.91){
            c=dusk*(.006+.024*step(.059,abs(repeat(grille.y,.15))));
            if(abs(grille.x)>.95 || grille.y>.87)c=dusk*.046;
            depth=roof;
        }
    }
    waterTower(ro,rd,c,depth);
    fireEscape(ro,rd,c,depth);
    return max(c,V(.0002));
}

struct Rig {
    V eye, front, right, up;
};
Rig track(float t){
    float u=t/6.;
    V eye=V(-17.+11.8*u,2.3-3.1*u,33.-13.2*u);
    V target=V(-6.7+5.8*u,1.43-.9*u,0.);
    V front=normalize(target-eye), right=normalize(cross(front,V(0,1,0)));
    return Rig{eye,front,right,cross(right,front)};
}

kernel void photograph(texture2d<half,access::write> dest [[texture(0)]],
                       constant float4& q[[buffer(0)]],uint2 id[[thread_position_in_grid]]){
    P xy=P(id);if(any(xy>=q.xy))return;
    V rgb=0.;float z=0.;
    P offset=P(hash(xy),hash(xy+111.));
    for(int j=0;j<int(q.w);j++){
        float t=q.z+((float(j)+.5)/q.w-.5)/48.;
        Rig r=track(t);
        P sample=xy+fract(offset+float(j)*P(.75487767,.56984029));
        P uv=(sample-q.xy*.5)/q.y;uv.y=-uv.y;
        uv*=1.-.021*dot(uv,uv);
        V dir=normalize(r.front*1.61+uv.x*r.right+uv.y*r.up);
        float d;
        rgb+=camera(r.eye,dir,t,d);
        z+=d;
    }
    dest.write(half4(half3(rgb/q.w),half(z/q.w)),id);
}

V tap(texture2d<half,access::read> tex,P pos,P size){
    return V(tex.read(uint2(clamp(pos,P(0.),size-1.))).rgb);
}
// Drops on the near pane act as little lenses. Their trails shed secondary beads.
float drops(P uv,float t,float scale,float motion,thread P &deflection,thread V &glint){
    P p=uv*scale;
    p.y-=.127*t*motion;
    P cell=floor(p);
    float seed=hash(cell);
    P loc=fract(p)-.5;
    float wiggle=.033*sin((loc.y+seed*2.)*7.+t*.57);
    loc.x-=(hash(cell+31.)-.5)*.655+motion*wiggle;
    float center=(hash(cell+312.)-.5)*.49+motion*.164*sin(t*(.8+.77*seed)+seed*92.);
    loc.y-=center;
    float radius=.024+.076*sq(hash(cell+41.));
    float edge=1.-S(.06,.24,abs(uv.x-.14));
    float density=S(.37+.42*edge,.42+.48*edge,seed);
    P v=loc/radius;
    if(motion>.5){
        v.y*=.64;
        v.x*=1.-.23*clamp(v.y,-1.,1.);
    }
    float r=length(v);
    float top=saturate(-v.y*.73+.27);
    float opacity=1.-S(.54,1.25,r);
    float ring=exp(-sq((r-.81)*4.7));
    float spec=exp(-sq(length(v-P(-.24,-.55))*3.87));
    float bead=(opacity+.11*ring)*S(-.49,-.33,loc.y+center)*(1.-S(.34,.49,loc.y+center));
    float trace=motion*exp(-sq(v.x*3.2))*S(1.,1.3,-v.y)*S(-.49,-.29,loc.y+center);
    deflection+=density*(v*bead+P(trace*.31,0.))/sqrt(scale*.14);
    glint+=density*(dusk*(.041*ring*(.25+1.7*top)+.17*spec)+V(.007,.008,.009)*trace);
    return density*(bead*.58+.1*trace);
}

float shower(P uv,float t,float k){
    P p=P(uv.x+.173*uv.y,uv.y)*P(83.,4.8)*k;
    float rnd=hash(P(floor(p.x),100.*k));
    p.y-=t*(2.77+2.34*rnd)+33.*rnd;
    float f=hash(floor(p));
    P v=fract(p)-.5;
    v.x-=(rnd-.5)*.71;
    return exp(-sq(v.x*31.)-sq(v.y*12.))*S(.73,1.,f);
}

kernel void develop(texture2d<half,access::read> src[[texture(0)]],constant float4& q[[buffer(0)]],
                    device uchar4* buffer[[buffer(1)]],uint2 id[[thread_position_in_grid]]){
    P xy=P(id);if(any(xy>=q.xy))return;
    P uv=(xy-q.xy*.5)/q.y;
    float d=float(src.read(id).a);
    float scale=q.y/900.;
    float time=q.z;
    float focus=S(.06,1.1,time);
    float blur=scale*(.63+S(38.,245.,d)*4.5+(1.-focus)*6.7);
    P wind=uv+P(.035*time,.006*time);
    P shift=0.;V glint=0.;
    float wet=drops(wind+3.1,time,6.2,1.,shift,glint)+drops(wind+1.42,time,10.6,0.,shift,glint)
            +drops(wind-5.2,time,19.,0.,shift,glint)+drops(wind+3.5,time,34.,0.,shift,glint);
    float mask=mix(1.,.362,focus);
    xy+=shift*scale*52.*mask;
    blur+=scale*wet*2.4;
    V glow=0.,color=0.;float a=hash(xy)*tau;
    for(int i=0;i<128;i++){
        float f=(float(i)+.5)/128.;
        P p=P(cos(a),sin(a));a+=2.39996;
        color+=tap(src,xy+p*sqrt(f)*blur,q.xy);
        glow+=min(V(1.7),max(V(0),tap(src,xy+p*(1.+96.*f*f)*scale,q.xy)-.126));
    }
    color=(color+.34*glow)/128.;
    // Narrow anamorphic scatter at the apartment fixture, aligned to the 3D camera.
    Rig r=track(time);
    V ray=V(-.38,-.12,-.94)-r.eye;
    P lampUV=1.61*P(dot(ray,r.right),-dot(ray,r.up))/dot(ray,r.front);
    P offset=uv-lampUV;
    float halation=.038*exp(-22.*length(offset))+.018*exp(-9.*abs(offset.x)-46.*abs(offset.y));
    color+=gold*halation+lamp*.022*exp(-sq(offset.y*290.)-sq(offset.x*4.5));
    color+=dusk*.008*exp(-sq((uv.y+.041)*3.)-sq((uv.x+.54)*2.));
    float water=shower(uv,time,.81)+.67*shower(uv+.5,time,1.61)+.37*shower(uv-.2,time,2.75);
    color=color*(1.-wet*mask*.8)+glint*mask+dusk*.066*water;
    color*=1.-.49*dot(uv*P(.83,1.15),uv*P(.83,1.15));
    color=max(color-.002,V(.0001));
    color=saturate(color*(2.51*color+.03)/(color*(2.43*color+.59)+.14));
    color=pow(color,V(.485));
    color+=.019*(hash(xy+floor(q.z*24.)*732.)-.5);
    buffer[id.y*uint(q.x)+id.x]=uchar4(uchar3(saturate(color)*255.),255);
}
