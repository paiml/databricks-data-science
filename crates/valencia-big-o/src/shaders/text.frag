#version 300 es
precision highp float;
uniform sampler2D letters;
in vec2 v_at;
out vec4 result;

void main() {
    result = texture(letters, v_at);
}
