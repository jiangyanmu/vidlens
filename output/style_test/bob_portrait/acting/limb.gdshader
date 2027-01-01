shader_type spatial;
render_mode unshaded,cull_disabled;
uniform sampler2D art : source_color, filter_linear_mipmap;
#include "res://motion.gdshaderinc"
uniform int id;
uniform float t;

mat2 rot(float a) {
    return mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a)));
}

void vertex() {
    vec2 p = UV*vec2(1672,941);
    vec3 q=VERTEX;
    q.z=470.0;
    if(id==1 || id==21 || id==22) {
        float s=t*149./30.;
        vec4 foot=feet(s);
        float walk=1.-smoothstep(2.52,3.36,s);
        float beat=(s-.60)*3.23;
        float root=-232.+80.*min(s,2.62)+45.*smoothstep(2.38,3.31,s);
        if(id==1){
            float bow=smoothstep(3.31,3.99,s)-.35*smoothstep(4.36,4.92,s);
            float spine=1.-smoothstep(510.,748.,p.y);
            float hem=smoothstep(705.,875.,p.y);
            float lean=-.049*walk-.34*bow;
            vec2 pivot=vec2(356.,-655.);
            q.xy=mix(q.xy,pivot+rot(lean)*(q.xy-pivot),spine);
            q.x+=root+spine*(6.*sin(beat-.36)*walk+6.*bow);
            q.y+=(-6.*cos(beat*2.-.62)*walk-20.*bow)*spine;
            q.z+=spine*32.*sin(beat)*walk;
            float front=smoothstep(312.,432.,p.x);
            q.y+=hem*(3.+max(foot.z,foot.w)*.64+4.*walk);
            q.x+=hem*(mix(foot.y,foot.x,front)-root)*.25;
            q.y+=sin(10.*s+.017*p.y)*11.*(1.-smoothstep(180.,335.,p.x));
        }else{
            bool front=id==21;
            float shift=front?foot.x:foot.y;
            float lift=front?foot.z:foot.w;
            float ankle=420.;
            float shin=1.-smoothstep(868.,895.,p.y);
            vec2 pivot=vec2(ankle,-894.);
            q.xy=pivot+rot(-.009*lift)*(q.xy-pivot);
            q.x+=mix(shift,root,.49*shin)+(front?0.:-114.)+.21*(p.x-420.);
            q.y+=lift+shin*46.;
            q.z=front?415.:359.;
        }
    } else if(id==3){
        vec2 gesture=offer_tea(t);
        float weight=smoothstep(167.,645.,p.x);
        q.z+=weight*(76.*smoothstep(.04,.29,t)+155.*smoothstep(.46,.65,t));
        q.xy+=weight*(vec2(-124.,-168.)+gesture);
        q.y+=(1.-weight)*(28.-.19*gesture.y);
    } else if(id==8) {
        float wind=smoothstep(.02,.202,t);
        float snap=smoothstep(.205,.321,t);
        float release=smoothstep(.25,.352,t);
        float check=smoothstep(.355,.487,t);
        float recovery=smoothstep(.58,.97,t);
        float a=-.25-.26*wind+.65*snap-.10*check-.15*recovery;
        float wrist=-.13-.063*wind+.30*release-.087*check-.057*recovery;
        vec3 shoulder=vec3(686.,-405.,470.);
        vec3 h=vec3(997.,-379.,470.);
        float hand=smoothstep(857.,965.,p.x);
        vec3 sword=q-h;
        sword.xy=rot(wrist)*sword.xy;
        sword.xz=rot((1.-snap)*.21)*sword.xz;
        q=mix(q,sword+h,hand);
        vec3 arm=q-shoulder;
        arm.xy=rot(a)*arm.xy;
        arm.xz=rot(-.68*(1.-snap))*arm.xz;
        q=arm+shoulder;
        q.xy+=drive(t);
        q.y+=smoothstep(510.,640.,p.y)*(38.*(smoothstep(.26,.39,t)-smoothstep(.39,.58,t))-22.*(snap-smoothstep(.31,.46,t)));
        q.z+=135.;
    } else if(id==12){
        float reach=smoothstep(.02,.284,t)-.12*smoothstep(.29,.4,t)+.10*smoothstep(.49,.6,t)-.27*smoothstep(.72,.97,t);
        vec3 arm=q-vec3(714.,-962.,470.);
        arm.xy=rot(.42*(1.-reach))*arm.xy;
        arm.yz=rot(.43*(1.-reach))*arm.yz;
        q=arm+vec3(714.,-962.,470.);
        q.y+=116.*reach-68.;
        q.x+=68.*reach;
    }
    VERTEX=q;
}
void fragment(){
    vec2 p=UV*vec2(1672,941);
    vec3 c=texture(art,UV).rgb;
    float alpha=1.;
    if(id==22 || id==21) c=clamp(c,vec3(.072,.088,.11),vec3(.159,.177,.193))*(id==22?.78:.97);
    if (id==1) {
        if (p.y<617. && p.x<350.) {
            alpha=1.-smoothstep(.31,.72,dot(c,vec3(.25,.60,.15)));
        }
        if(p.y>659. && p.y<731. && p.x<285.) {
            alpha=1.-smoothstep(.38,.78,c.b);
        }
    }
    if(id==3) c+=vec3(1.0,.81,.55)*(.76*exp(-7.0*t)+.6*smoothstep(.88,1.0,t));
    if(id==8) {
        alpha *= smoothstep(649.,731.,p.x);
        float u=clamp((p.x-1080.)/581.,0.,1.);
        float h=p.y-(375.-133.*u);
        float power=smoothstep(.31,.54,t);
        float highlight=exp(-pow(abs((u-smoothstep(.38,.93,t))/.144),2.));
        c+=vec3(1.,.66,.28)*smoothstep(1070.,1098.,p.x)*power*(.43+highlight+.47*exp(-abs(h)/6.));
        c+=vec3(.96,.63,.23)*(.56*exp(-abs(t-.33)*45.0)+.62*smoothstep(.84,1.,t));
    }
    ALBEDO=c;
    ALPHA=alpha;
}
