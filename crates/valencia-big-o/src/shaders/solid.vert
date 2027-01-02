#version 300 es
// One box per instance. The 36 corners come from gl_VertexID.
layout(location = 0) in vec3 base;
layout(location = 1) in vec3 size;
layout(location = 2) in vec3 color;
layout(location = 3) in vec2 form; // sides or not, slope
uniform mat4 camera;
uniform mat4 light;
out vec3 v_color;
out vec3 v_light;
flat out vec3 v_normal;

const vec2 CORNERS[6] = vec2[6](
    vec2(0.0, 0.0), vec2(1.0, 0.0), vec2(1.0, 1.0),
    vec2(0.0, 0.0), vec2(1.0, 1.0), vec2(0.0, 1.0));

void main() {
    int face = gl_VertexID / 6;
    int axis = face / 2;
    float side = float(face % 2);
    vec2 corner = CORNERS[gl_VertexID % 6];
    vec3 p;
    p[axis] = side;
    p[(axis + 1) % 3] = corner.x;
    p[(axis + 2) % 3] = corner.y;
    vec3 normal = vec3(0.0);
    normal[axis] = side * 2.0 - 1.0;
    vec3 place = base + size * (p - vec3(0.5, 0.0, 0.5));
    place.y += form.y * (place.x - base.x);
    vec4 world = vec4(place, 1.0);
    vec4 in_light = light * world;
    v_light = in_light.xyz * 0.5 + 0.5;
    v_normal = normal;
    v_color = color;
    gl_Position = camera * world;
    // Without sides the left and right faces have no area.
    if (axis == 0 && form.x < 0.5) {
        gl_Position = vec4(0.0, 0.0, 0.0, 1.0);
    }
}
