uniform vec2 voice;
uniform float closing;

// Parametric edges follow the resting lip line in texture pixels.
// Relative opening and rounding are separate controls, sampled from the voice.
vec3 speak(sampler2D src, vec2 uv, int actor) {
    vec2 p=uv*vec2(1672.,941.);
    bool master=actor==3;
    bool palm=actor==12;
    bool small=actor==5;
    vec2 bounds=master ? vec2(599.,701.) : (palm?vec2(981.,1121.):(small?vec2(967.,1004.):vec2(941.,1051.)));
    float w=bounds.y-bounds.x;
    float x=(p.x-bounds.x)/w;
    vec3 base=textureLod(src,uv,0.).rgb;
    if(x<-.3 || x>1.3) return base;
    float u=clamp(x,0.,1.);
    float arc=sin(u*3.141593);
    float mouth=voice.x*(palm?.83:(master?1.10:1.))*(1.+.40*(1.-smoothstep(.15,.73,voice.x)));
    float roundness=voice.y;
    float y=539.-14.*pow(u,3.)+1.2*sin(11.*u);
    if (master) y=400.-35.*u+7.*arc;
    if (palm) y=532.-26.*u+22.*arc;
    if (small) y=308.+5.*arc;
    float dy=p.y-y;
    if(abs(dy)>.72*w) return base;
    float support=exp(-pow(abs(dy/(.29*w)),2.));
    float width=pow(max(0.,arc),.79);
    float open=width*w*(.177*mouth+.017*roundness);
    open*=1.-roundness*smoothstep(.11,.43,abs(x-.50));
    // Separate the upper teeth from the mobile jaw and lower lip.
    float oldgap=master ? width*13. : 0.;
    float upper=-.18*open;
    float bottom=upper+open+(master?2.*width:0.);
    float shift=dy<upper ? -upper : oldgap-bottom;
    vec2 sample_pixel=p;
    sample_pixel.y+=shift*support;
    sample_pixel.x+=(x-.5)*w*support*roundness*.54*max(0.,1.-abs(x-.5)*1.31);
    vec3 face=textureLod(src,sample_pixel/vec2(1672.,941.),0.).rgb;
    if(dy<upper || dy>bottom || x<0. || x>1.) return face;
    float depth=(dy-upper)/max(1.,bottom-upper);
    float teeth=(1.-smoothstep(.016*w,.039*w,dy-upper))*(1.-smoothstep(.26,.43,abs(x-.49)));
    vec3 inside=mix(vec3(.087,.027,.033),vec3(.39,.153,.128),.65*smoothstep(.39,.98,depth)*width);
    float highlight=.56+.19*arc-.12*roundness;
    inside=mix(inside,vec3(.71,.614,.534)*highlight,teeth*smoothstep(.08,.35,mouth)*(1.-.76*roundness));
    if(master && dy<oldgap*.91) inside=textureLod(src,vec2(p.x,y+dy-upper)/vec2(1672.,941.),0.).rgb;
    return mix(face,inside,smoothstep(0.,1.6,min(dy-upper,bottom-dy)));
}

vec3 lid(vec3 c,vec2 p,vec2 left,vec2 right,float height,vec3 skin){
    float u=(p.x-left.x)/(right.x-left.x);
    if (closing<=.01 || u<0. || u>1.) return c;
    float arc=pow(sin(u*3.14159),.72);
    float center=mix(left.y,right.y,u);
    float top=center-height*arc;
    float lash=top+1.8*height*arc*closing;
    float amount=smoothstep(top-2.3,top+.6,p.y)*(1.-smoothstep(lash,lash+1.3,p.y));
    float edge=smoothstep(.0,.25,arc)*smoothstep(.0,.26,closing);
    vec3 result=mix(c,skin*(.75+.25*arc),amount*edge);
    return mix(result,vec3(.154,.074,.051),edge*(1.-smoothstep(.7,2.,abs(p.y-lash))));
}
