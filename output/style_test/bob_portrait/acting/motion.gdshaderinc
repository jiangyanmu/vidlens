// World-space ankle tracks. Contact frames correspond to the four foley cues.
vec4 feet(float s) {
    float a=smoothstep(-.13,.60,s);
    float b=smoothstep(.72,1.59,s);
    float c=smoothstep(1.71,2.55,s);
    float d=smoothstep(2.72,3.28,s);
    return vec4(-281.+111.*a+170.*c,-186.+204.*b+27.*d,
                27.*(sin(3.14159*a)+sin(3.14159*c)),
                23.*sin(3.14159*b)+11.*sin(3.14159*d));
}
vec2 offer_tea(float t) {
    float lift=smoothstep(.044,.30,t);
    float settle=smoothstep(.293,.408,t);
    float give=smoothstep(.462,.654,t);
    float ease=smoothstep(.643,.799,t);
    return vec2(36.*lift+132.*give-16.*ease,
               143.*lift-22.*settle+82.*give-17.*ease+19.*sin(3.14159*give));
}
// The shoulder attachment is common to the coat and the sword arm.
vec2 drive(float t) {
    float load=smoothstep(.015,.147,t);
    float push=smoothstep(.153,.297,t);
    float catch_up=smoothstep(.304,.472,t);
    float exhale=smoothstep(.55,.94,t);
    return vec2(-81.-29.*load+132.*push-25.*catch_up-24.*exhale,
                 30.-40.*load+13.*push-10.*catch_up+19.*exhale);
}
