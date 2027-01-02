#version 300 es
// White ground with a soft shadow: many looks into the shadow map, in a spiral.
precision highp float;
precision highp sampler2DShadow;
uniform sampler2DShadow shadows;
in vec3 v_light;
out vec4 result;

const int LOOKS = 64;
const float SPREAD = 0.014;
const vec3 SHADE = vec3(0.84, 0.81, 0.76);

void main() {
    if (any(lessThan(v_light, vec3(0.0))) || any(greaterThan(v_light, vec3(1.0)))) {
        result = vec4(1.0);
        return;
    }
    float lit = 0.0;
    for (int i = 0; i < LOOKS; i++) {
        float reach = sqrt((float(i) + 0.5) / float(LOOKS)) * SPREAD;
        float turn = float(i) * 2.39996323;
        vec2 at = v_light.xy + reach * vec2(cos(turn), sin(turn));
        lit += texture(shadows, vec3(at, v_light.z - 0.001));
    }
    result = vec4(mix(SHADE, vec3(1.0), lit / float(LOOKS)), 1.0);
}
