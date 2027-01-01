shader_type spatial;
render_mode unshaded,cull_disabled;
#include "res://speech.gdshaderinc"
#include "res://motion.gdshaderinc"
uniform sampler2D plate : source_color, filter_linear_mipmap;
uniform sampler2D flowers : source_color, filter_linear_mipmap;
uniform int shot;
uniform float t;
uniform float age;

float square(float n) { return n*n; }
float bell(float n) { return exp(-n*n); }
float mass(vec2 p, vec2 origin, vec2 scale) {
    vec2 v = (p-origin)/scale;
    return exp(-dot(v,v));
}

void vertex() {
    vec2 p = UV*vec2(1672,941);
    vec3 q = vec3(p.x,-p.y,0.0);
    float air = sin(age*2.07);
    float cuff = 0.0;
    float turn = 0.0;
    float free_hair = 0.0;
    float head = 0.0;
    vec3 joint = vec3(760,-420,0);
    if (shot==0) {
        q.z = 80.0+400.0*mass(p,vec2(1460,59),vec2(320,200));
    }
    if (shot==1 || shot==9 || shot==11 || shot==14) {
        float back = mass(p,vec2(351,625),vec2(133,287));
        free_hair = mass(p,vec2(250,550),vec2(68,53));
        q.z = 180.0*back + 145.0*smoothstep(606.0,878.0,p.y)+128.0*mass(p,vec2(1240,400),vec2(300,500));
        q.y += 3.0*air*back;
    }
    if (shot==2 || shot==13) {
        q.z = 320.0*mass(p,vec2(1078,585),vec2(440,360))+175.0*mass(p,vec2(470,392),vec2(250,240));
    }
    if (shot==3) {
        joint = vec3(470,-563,60);
        head = mass(p,vec2(530,223),vec2(356,335));
        float incline=smoothstep(.065,.21,t)-smoothstep(.245,.401,t);
        float ask=smoothstep(.47,.597,t)-.68*smoothstep(.75,.925,t);
        turn = -.139*incline+.182*ask;
        q.xy+=head*vec2(39.*ask-8.*incline,20.*ask-27.*incline);
        q.y+=mass(p,vec2(565,270),vec2(61,22))*7.*ask;
        cuff = mass(p,vec2(756,642),vec2(284,165));
        free_hair = mass(p,vec2(120,362),vec2(204,110));
        q.z = 180.0*head+235.0*cuff+410.0*smoothstep(1060.0,1590.0,p.x);
        q += vec3(21.0,21.0,82.0)*cuff*smoothstep(0.03,0.67,t);
    }
    if (shot==5 || shot==8) {
        bool striking = shot==8;
        head = mass(p,striking ? vec2(675,254) : vec2(945,227),vec2(255,312));
        joint = striking ? vec3(560,-353,0) : vec3(839,-339,0);
        turn = striking ? -0.043*exp(-4.0*t) : 0.044*smoothstep(0.0,0.72,t);
        free_hair = mass(p,striking ? vec2(263,261) : vec2(217,258),vec2(225,123));
        cuff = mass(p,vec2(705,640),vec2(288,199));
        q.z = head*168.0 + cuff*218.0;
        if (striking) {
            vec2 shoulder=drive(t);
            float lean=mass(p,vec2(610,290),vec2(420,390));
            float waist=mass(p,vec2(511,515),vec2(281,159));
            q.xy+=lean*shoulder+waist*(drive(min(1.,t+.049))-shoulder)*.76;
            q.y+=head*(-21.*smoothstep(.025,.132,t)+39.*smoothstep(.156,.293,t)-28.*smoothstep(.31,.48,t));
            q.x-=free_hair*64.*(smoothstep(.18,.316,t)-smoothstep(.368,.67,t));
            q.y+=34.*sin(11.*t)*mass(p,vec2(215,603),vec2(245,113));
        } else {
            q.y+=13.*air*head;
        }
    }
    if (shot==6) {
        // Hand, hilt and guard travel as one along the axis of the blade.
        float along = dot(p-vec2(837,465),vec2(0.918,0.396));
        float pull = (1.0-smoothstep(72.0,170.0,abs(dot(p-vec2(837,465),vec2(-0.396,0.918)))))*(1.0-smoothstep(-33.0,45.0,along)) * mass(p,vec2(531,381),vec2(740,648));
        q.z += 160.0*pull;
        q += vec3(-119.0,51.0,52.0)*pull*(0.14*t+0.86*smoothstep(.68,1.0,t));
    }
    if (shot==10) {
        q.z = 245.0*mass(p,vec2(819,410),vec2(151,203));
    }
    if (shot==12) {
        joint = vec3(1090,-620,64);
        head = mass(p,vec2(1056,350),vec2(367,390));
        cuff = mass(p,vec2(498,765),vec2(264,196));
        q.z = 231.0*head+251.0*cuff;
        float soften=smoothstep(.14,.28,t)-.81*smoothstep(.42,.60,t);
        float sigh=smoothstep(.69,.827,t)-.58*smoothstep(.84,.98,t);
        turn=-.13*soften-.092*sigh;
        q.xy+=head*vec2(-25.*soften-9.*sigh,-21.*soften-14.*sigh);
        free_hair = mass(p,vec2(263,519),vec2(359,120));
        q.y += cuff*(35.0*smoothstep(0.01,0.77,t)+4.0*air);
    }
    vec3 skull = q-joint;
    skull.yz = mat2(vec2(cos(turn),-sin(turn)),vec2(sin(turn),cos(turn)))*skull.yz;
    q = mix(q,joint+skull,head);
    q.y += free_hair*(15.0*sin(3.3*age+0.009*p.x+0.012*p.y)+6.0*air);
    q.z += free_hair*20.0*cos(3.3*age+0.009*p.x);
    if(shot==1) {
        q.z=0.;
    }
    if(shot==3 || shot==12 || shot==5) {
        vec2 chin=shot==3 ? vec2(665,456) : (shot==5?vec2(980,330):vec2(1053,592));
        float jaw=mass(p,chin,shot==5?vec2(34,24):vec2(93,74));
        q.y-=jaw*voice.x*(shot==5?3.:9.);
        q.z-=jaw*voice.x*7.;
    }
    // Keep motion inside the outer edge of the background plate.
    vec2 border=min(p,vec2(1672.,941.)-p);
    q.xy=mix(vec2(p.x,-p.y),q.xy,smoothstep(0.,100.,min(border.x,border.y)));
    VERTEX=q;
}

float spark(vec2 v) {
    return 1.4*exp(-length(v)/24.0)+0.6*bell(v.y/2.2)*bell(v.x/148.0);
}
float vapor(vec2 p, vec2 cup) {
    vec2 d = p-cup;
    float h = -d.y;
    float axis = d.x-18.0*sin(0.027*h-age*2.3)-h*0.14;
    return (bell(axis/(9.0+h*.11)) + 0.65*bell((axis-45.0+23.0*sin(h*.02-age))/(8.0+h*.1))) *
        smoothstep(0.0,32.0,h)*(1.0-smoothstep(50.0,277.0,h));
}

void fragment() {
    vec2 p = UV*vec2(1672,941);
    vec3 col = texture(plate,UV).rgb;
    if(shot==3 || shot==12 || shot==5) {
        col=speak(plate,UV,shot);
        if(shot==3){
            col=lid(col,p,vec2(548,312),vec2(604,297),9.,vec3(.65,.421,.318));
            col=lid(col,p,vec2(657,278),vec2(701,253),7.,vec3(.61,.368,.26));
        }else if(shot==12){
            col=lid(col,p,vec2(875,377),vec2(950,378),9.,vec3(.40,.26,.214));
            col=lid(col,p,vec2(1042,361),vec2(1134,331),9.,vec3(.394,.242,.201));
        }
    }
    vec3 sun = vec3(1.0,.63,.24);
    if(shot==1) {
        vec4 foot=feet(t*149./30.);
        col*=1.-.61*mass(p,vec2(420.+foot.x,897.),vec2(48.,7.))*exp(-foot.z/23.)
               -.51*mass(p,vec2(306.+foot.y,897.),vec2(58.,7.))*exp(-foot.w/23.)
               -.24*mass(p,vec2(360.+.5*(foot.x+foot.y),897.),vec2(133.,21.));
    }
    if(shot==8) {
        vec2 relative=p-vec2(690.,405.);
        float phase=smoothstep(.231,.359,t);
        float angle=atan(-relative.y,relative.x);
        float radius=length(relative);
        float sweep=bell((angle-mix(-.66,.41,phase))*4.4);
        float tail=smoothstep(.22,.31,t)*(1.-smoothstep(.35,.61,t));
        col+=sun*tail*sweep*(.6*bell((radius-888.)/20.)+.25*bell((radius-800.)/104.));
    }
    if (shot==2 || shot==13) {
        float steam = vapor(p,vec2(434,335))+vapor(p,vec2(1050,499));
        if (shot==13) {
            vec2 d = (p-vec2(1080,507))*vec2(1.0,3.74);
            float r = length(d);
            float wave = r-(t-0.43)*685.0;
            float ring = bell(wave/42.0)*sin(wave*.185)*smoothstep(.43,.48,t)*(1.0-smoothstep(133.0,232.0,r));
            col = col*vec3(1.072,1.01,.917)+vec3(.067,.018,.003)+ring*.115;
            col += vec3(.24,.12,.05)*mass(p,vec2(480,122),vec2(510,445));
        }
        col += vec3(0.157)*steam;
    }
    if (shot==3) {
        vec2 cup=vec2(720.,702.)+offer_tea(t)*vec2(1.,-1.);
        col += .14*vapor(p,cup);
        col += vec3(1.0,.81,.55)*(.76*exp(-7.0*t)+.6*smoothstep(.88,1.0,t));
    }
    if (shot==8 && t>.31) col+=sun*(.45*exp(-abs(t-.33)*45.)+.51*smoothstep(.84,1.,t));
    if (shot==6) {
        vec2 start = shot==6 ? vec2(766,441) : vec2(1086,372);
        vec2 end = shot==6 ? vec2(915,501) : vec2(1660,243);
        vec2 v = normalize(end-start);
        float u = dot(p-start,v)/length(end-start);
        float h = dot(p-start,vec2(-v.y,v.x));
        float energy = shot==6 ? smoothstep(.36,.91,t) : smoothstep(.02,.34,t);
        float gate = smoothstep(-.1,.055,u)*(1.0-smoothstep(.97,1.1,u));
        float light = gate*(.95*bell(h/7.0)+.35*bell(h/31.0)) * energy;
        float point = shot==6 ? mix(.04,.92,energy) : 0.10+1.12*smoothstep(.1,.72,t);
        col += sun*(light+spark(p-mix(start,end,point))*energy);
        if (shot==8) {
            float trail = h-65.0*sin(9.0*u-age*9.0)*(1.0-u);
            col += sun*gate*(.83*bell(trail/3.0)+.22*bell(trail/21.0))*energy;
            col += sun*(0.44*exp(-19.0*t)+.62*smoothstep(.84,1.0,t));
        }
    }
    if (shot==9) {
        vec2 d = p-vec2(1326,570);
        float progress = smoothstep(0.0,.49,t);
        float wave = p.y-570.0+0.19*d.x+36.0*sin(.006*d.x-3.0*t);
        float lead = d.x+1450.0*(1.0-progress);
        float beam = (bell(wave/4.0)+.63*bell(wave/28.0))*smoothstep(-745.0,-86.0,lead)*(1.0-smoothstep(-9.0,24.0,lead));
        beam *= 1.0-smoothstep(.45,.7,t);
        vec2 pos = vec2(1326.0+90.0*sin(6.0*t-3.0)-260.0*smoothstep(.72,1.0,t),570.0-300.0*smoothstep(.49,1.0,t));
        col += sun*(beam+spark(p-pos)*smoothstep(.34,.52,t)+.53*bell((t-.49)*17.0));
    }
    if (shot==10) {
        col += sun*(spark(p-vec2(817,278))*smoothstep(.19,.78,t)+.72*smoothstep(.75,1.0,t));
    }
    if (shot==11) {
        float r = length((p-vec2(1192,480))*vec2(.72,1.0));
        float wave = r+19.0*sin(.029*p.x)*cos(.024*p.y)-mix(-141.0,1202.0,smoothstep(.04,.93,t));
        col = mix(texture(flowers,UV).rgb,col,smoothstep(-75.0,75.0,wave));
        col += sun*(.24*bell(wave/81.0)+.48*exp(-17.0*t));
    }
    if (shot==12) {
        vec2 tear = vec2(901.0+39.0*t,404.0+102.0*t*t);
        col += .41*vec3(1.0,.89,.79)*mass(p,tear,vec2(2.3,3.5))*(1.0-smoothstep(.58,.9,t));
    }
    ALBEDO=col;
}
