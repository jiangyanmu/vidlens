shader_type spatial;
render_mode unshaded, cull_disabled, blend_mix;

#include "res://speech.gdshaderinc"
uniform sampler2D art : source_color, filter_linear;
uniform float seconds;
uniform float blink;
uniform float attention;
uniform float breath;
uniform float dip;
uniform float tilt;
uniform vec2 gaze;
uniform float brow;

float gauss(vec2 p, vec2 center, vec2 radius) {
    vec2 local = (p-center)/radius;
    return exp(-dot(local,local));
}

void vertex() {
    // Coordinates in the original matte painting. Orthographic projection
    // keeps the texture registered on the rest pose at every depth.
    vec2 p = UV * vec2(1672.0,941.0);
    float head = gauss(p,vec2(892,307),vec2(340,410));
    float cheek = gauss(p,vec2(958,385),vec2(228,272));
    float nose = gauss(p,vec2(1027,469),vec2(50,89));
    float coat = smoothstep(537.0,800.0,p.y+0.27*abs(p.x-903.0));
    float pony = 1.0-smoothstep(160.0,715.0,p.x+0.08*p.y);
    float depth = 116.0*head + 95.0*cheek + 52.0*nose + 165.0*coat - 160.0*pony;
    vec3 pos = vec3(p.x,-p.y,depth);
    vec3 pivot = vec3(804.0,-519.0,57.0);
    float yaw = 0.125*attention + 0.008*breath;
    float pitch = 0.104*attention - 0.054*dip + 0.009*breath;
    vec3 skull = pos-pivot;
    skull.yz = mat2(vec2(cos(pitch),-sin(pitch)),vec2(sin(pitch),cos(pitch)))*skull.yz;
    skull.xz = mat2(vec2(cos(yaw),-sin(yaw)),vec2(sin(yaw),cos(yaw)))*skull.xz;
    skull.xy = mat2(vec2(cos(tilt),sin(tilt)),vec2(-sin(tilt),cos(tilt)))*skull.xy;
    float neck = 1.0-smoothstep(620.0,756.0,p.y+0.29*abs(p.x-924.0));
    pos = mix(pos,skull+pivot,neck);
    pos.y += (4.0+7.0*coat)*breath - 3.0*neck*dip;
    pos.x += 4.0*coat*breath;

    // Wind waves travel down the tail. The root and the shoulder are pinned.
    float length_along = clamp((660.0-p.x+0.32*(p.y-315.0))/705.0,0.0,1.0);
    float free_end = length_along*length_along * (1.0-smoothstep(671.0,902.0,p.y+p.x*0.36));
    float phase = seconds*3.5-6.4*length_along + 0.011*p.y;
    float gust = 0.56 + 0.44*sin(seconds*2.25-1.4);
    pos.y += free_end*gust*(44.0*sin(phase)+8.5*sin(1.71*phase+1.0));
    pos.x -= free_end*(18.0*gust+10.0*cos(phase));
    pos.z += free_end*41.0*sin(phase+0.85);
    float jaw=gauss(p,vec2(992,596),vec2(92,64));
    pos.y-=14.*voice.x*jaw;
    pos.y+=brow*(gauss(p,vec2(932,319),vec2(62,18))*10.+gauss(p,vec2(1061,312),vec2(38,18))*6.);
    pos.y-=voice.x*3.*gauss(p,vec2(947,502),vec2(61,46));
    pos.z-=7.*voice.x*jaw;
    VERTEX = pos;
}

// Parametric eyelid arcs, fitted to the inner and outer canthus of each eye.
// The upper lid crosses most of the cornea. The lower lid rises a little.
vec3 eyelids(vec3 base, vec2 p, bool far_eye) {
    float u = far_eye ? (p.x-1041.0)/60.0 : (p.x-883.0)/83.0;
    if (u<=0.0 || u>=1.0) { return base; }
    float arch = pow(sin(3.141593*u),0.71);
    float chord = far_eye ? mix(363.0,336.0,u) : mix(357.0,370.0,u);
    float upper = chord-arch*(far_eye ? 7.8 : 10.9);
    float lower = chord+arch*(far_eye ? 11.3 : 11.0);
    float aperture = smoothstep(upper-1.,upper+4.,p.y)*(1.-smoothstep(lower-4.,lower+1.,p.y));
    float iris = far_eye ? 1080.:937.;
    float focus=1.-smoothstep(16.,far_eye?24.:32.,abs(p.x-iris));
    vec2 sample_eye=p-gaze*vec2(far_eye?.70:1.,.80)*focus*aperture;
    base=texture(art,sample_eye/vec2(1672.,941.)).rgb;
    float lash = mix(upper,lower-1.9*arch,blink);
    float distance = p.y-lash;
    float edge = smoothstep(0.0,0.23,arch)*smoothstep(0.0,0.24,blink);
    float coverage = smoothstep(upper-5.5,upper+1.0,p.y)*(1.0-smoothstep(0.0,2.5,distance));
    vec2 sample_pos = vec2(p.x,lower+12.0+distance*0.21)/vec2(1672.0,941.0);
    vec3 skin = (texture(art,sample_pos).rgb+texture(art,sample_pos+vec2(0.002,0.001)).rgb+texture(art,sample_pos-vec2(0.002,0.0)).rgb)/3.0;
    skin *= 0.67+0.32*exp(-0.019*(distance+6.0)*(distance+6.0));
    skin *= vec3(1.04,0.92,0.87);
    vec3 c = mix(base,skin,edge*coverage);
    float width = 1.38*arch+0.36;
    vec3 lashes = vec3(0.124,0.075,0.066);
    return mix(c,lashes,edge*(1.0-smoothstep(width-0.65,width+1.2,abs(distance))));
}

void fragment() {
    vec2 p = UV*vec2(1672.0,941.0);
    vec3 c = speak(art,UV,4);
    float warm = c.r-c.b;
    float luma = dot(c,vec3(0.28,0.56,0.16));
    float strand = max(1.0-smoothstep(0.19,0.53,luma),smoothstep(-0.09,0.035,warm));
    // Blue textile and dark hair meet the blue-gray sky on the right.
    float border = 1180.0 - 0.24*max(0.0,p.y-210.0) + 1.12*max(0.0,p.y-497.0);
    float alpha = 1.0;
    if (p.x<670.0) {
        float left = 496.0-0.38*p.y;
        float outside = 1.0-smoothstep(left-22.0,left+52.0,p.x);
        alpha = mix(1.0,strand,outside);
        if (p.y<200.0 && p.x<452.0) {
            alpha = min(alpha,smoothstep(-0.09,0.015,warm));
        }
    }
    if (p.x>1000.0) {
        float shoulder = 1320.0+2.5*(p.y-660.0);
        float limit = max(border,shoulder);
        float outside = smoothstep(limit-53.0,limit-4.0,p.x);
        outside *= smoothstep(1108.0,1122.0,p.x);
        if(p.y>620.0){
            float hem = 659.0 + 0.205*max(0.0,p.x-1310.0)
                      + 0.18*max(0.0,p.x-1420.0) + 0.36*max(0.0,p.x-1524.0);
            outside *= 1.0-smoothstep(hem-12.0,hem+1.0,p.y);
        }
        alpha = mix(alpha,1.0-smoothstep(0.18,0.41,luma),outside);
        alpha *= 1.0-smoothstep(limit+68.0,limit+136.0,p.x);
    }
    if (p.y>326.0 && p.y<387.0) {
        c = eyelids(c,p,p.x>1000.0);
    }
    ALBEDO = c;
    ALPHA = alpha;
}
