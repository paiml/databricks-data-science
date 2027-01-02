#version 300 es
// A rectangle in pixels of the page, from the top left.
uniform vec4 place;
uniform vec2 page;
out vec2 v_at;

void main() {
    v_at = vec2(float(gl_VertexID % 2), float(gl_VertexID / 2));
    vec2 pixel = (place.xy + v_at * place.zw) / page;
    gl_Position = vec4(pixel.x * 2.0 - 1.0, 1.0 - pixel.y * 2.0, 0.0, 1.0);
}
