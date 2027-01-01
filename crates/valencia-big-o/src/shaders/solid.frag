#version 300 es
// A face towards the viewer keeps its exact colour where the light reaches it.
precision highp float;
precision highp sampler2DShadow;
uniform sampler2DShadow shadows;
in vec3 v_color;
in vec3 v_light;
flat in vec3 v_normal;
out vec4 result;

const int LOOKS = 32;
const float SPREAD = 0.006;

float lit() {
    if (any(lessThan(v_light, vec3(0.0))) || any(greaterThan(v_light, vec3(1.0)))) {
        return 1.0;
    }
    float sum = 0.0;
    for (int i = 0; i < LOOKS; i++) {
        float reach = sqrt((float(i) + 0.5) / float(LOOKS)) * SPREAD;
        float turn = float(i) * 2.39996323;
        vec2 at = v_light.xy + reach * vec2(cos(turn), sin(turn));
        sum += texture(shadows, vec3(at, v_light.z - 0.004));
    }
    return sum / float(LOOKS);
}

void main() {
    vec3 color = v_color;
    if (v_normal.x > 0.5) {
        color *= 0.78;
    } else if (v_normal.y < -0.5) {
        color *= 0.7;
    } else {
        if (v_normal.y > 0.5) {
            color = mix(color, vec3(1.0), 0.25);
        } else if (v_normal.x < -0.5) {
            color *= 0.9;
        }
        color *= mix(0.88, 1.0, lit());
    }
    result = vec4(color, 1.0);
}
