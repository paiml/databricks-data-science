#version 300 es
uniform mat4 camera;
uniform mat4 light;
out vec3 v_light;

void main() {
    vec2 corner = vec2(float(gl_VertexID % 2), float(gl_VertexID / 2)) * 2.0 - 1.0;
    vec4 world = vec4(corner.x * 90.0, 0.0, corner.y * 90.0, 1.0);
    vec4 in_light = light * world;
    v_light = in_light.xyz * 0.5 + 0.5;
    gl_Position = camera * world;
}
