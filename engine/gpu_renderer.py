"""GT 1030 GPU-accelerated offscreen shader & animation renderer via ModernGL (OpenGL 3.3+).

Uses the NVIDIA GT 1030's 384 Pascal shader cores to render anti-aliased procedural
diagrams, animated progress bars, wave/quantum/BCI signal animations, and custom GLSL
shaders directly into background-matched looping GIFs or PNG plates.
"""

from pathlib import Path
from typing import Optional
import struct
import time

import moderngl
import numpy as np
from PIL import Image


VERTEX_SHADER = """
#version 330
in vec2 in_pos;
out vec2 v_uv;
void main() {
    v_uv = in_pos * 0.5 + 0.5;
    gl_Position = vec4(in_pos, 0.0, 1.0);
}
"""

PROGRESS_BAR_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec3 u_c1;
uniform vec3 u_c2;
uniform vec3 u_c3;

void main() {
    float wave = 0.5 + 0.5 * sin((v_uv.x * 6.2831853) - (u_time * 6.2831853));
    float sheen = smoothstep(0.72, 1.0, 0.5 + 0.5 * sin((v_uv.x * 12.56637) - (u_time * 6.2831853 * 2.0)));
    vec3 col = mix(u_c1, u_c2, wave);
    col = mix(col, u_c3, sheen * 0.35);
    f_color = vec4(col, 1.0);
}
"""

WAVE_FIELD_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec2 u_res;
uniform vec3 u_bg;
uniform vec3 u_primary;
uniform vec3 u_accent;

void main() {
    vec2 uv = v_uv;
    float aspect = u_res.x / u_res.y;
    vec2 p = vec2((uv.x - 0.5) * aspect, uv.y - 0.5);

    // Subtle editorial grid lines
    float gx = smoothstep(0.008, 0.0, abs(fract(uv.x * 10.0) - 0.5));
    float gy = smoothstep(0.010, 0.0, abs(fract(uv.y * 6.0) - 0.5));
    vec3 col = mix(u_bg, u_primary, (gx + gy) * 0.06);

    // Two interfering harmonic waves (physics / signal / BCI aesthetic)
    float t = u_time * 6.2831853;
    float y1 = 0.5 + 0.16 * sin(uv.x * 18.8495 - t) * cos(uv.x * 3.14159);
    float y2 = 0.5 + 0.14 * sin(uv.x * 12.5663 + t) * sin(uv.x * 6.28318);
    float y_sum = 0.5 + ((y1 - 0.5) + (y2 - 0.5)) * 0.85;

    float d1 = smoothstep(0.012, 0.002, abs(uv.y - y1));
    float d2 = smoothstep(0.012, 0.002, abs(uv.y - y2));
    float ds = smoothstep(0.016, 0.003, abs(uv.y - y_sum));

    col = mix(col, u_primary, d1 * 0.45);
    col = mix(col, u_accent, d2 * 0.45);
    col = mix(col, mix(u_primary, u_accent, 0.35), ds * 0.95);

    // Crisp hairline border
    float edge = step(0.006, uv.x) * step(uv.x, 0.994) * step(0.008, uv.y) * step(uv.y, 0.992);
    col = mix(u_primary * 0.7 + u_bg * 0.3, col, edge);

    f_color = vec4(col, 1.0);
}
"""

VERTICAL_RAIL_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec3 u_c1;
uniform vec3 u_c2;
uniform vec3 u_c3;

void main() {
    float t = u_time * 6.2831853;
    float wave = 0.5 + 0.5 * sin(v_uv.y * 6.2831853 - t);
    float sheen = smoothstep(0.68, 1.0, 0.5 + 0.5 * sin(v_uv.y * 12.56637 + t * 2.0));
    vec3 col = mix(u_c1, u_c2, wave);
    col = mix(col, u_c3, sheen * 0.40);
    f_color = vec4(col, 1.0);
}
"""

SHIMMER_DIVIDER_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec3 u_bg;
uniform vec3 u_c1;
uniform vec3 u_c2;

void main() {
    float band = smoothstep(0.28, 0.0, abs(v_uv.y - 0.5));
    float sweep = smoothstep(0.22, 0.0, abs(fract(v_uv.x - u_time) - 0.5));
    vec3 line_col = mix(u_c1, u_c2, smoothstep(0.0, 1.0, v_uv.x));
    line_col = mix(line_col, vec3(0.18, 0.82, 0.96), sweep * 0.55);
    vec3 col = mix(u_bg, line_col, band);
    f_color = vec4(col, 1.0);
}
"""

NEURAL_PULSE_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec2 u_res;
uniform vec3 u_bg;
uniform vec3 u_primary;
uniform vec3 u_accent;

float segDist(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a;
    vec2 ba = b - a;
    float h = clamp(dot(pa, ba) / max(dot(ba, ba), 1e-6), 0.0, 1.0);
    return length(pa - ba * h);
}

vec2 nodePos(int layer, int idx, int count, float aspect) {
    float x = mix(0.14, 0.86, float(layer) / 3.0) * aspect;
    float span = (count == 3) ? 0.38 : 0.56;
    float y = 0.44 + (float(idx) - 0.5 * float(count - 1)) * (span / float(count - 1));
    return vec2(x, y);
}

void main() {
    float aspect = u_res.x / u_res.y;
    vec2 p = vec2(v_uv.x * aspect, v_uv.y);
    vec3 col = u_bg;

    // Subtle drafting grid inside diagram area
    if (v_uv.x > 0.04 && v_uv.x < 0.96 && v_uv.y > 0.08 && v_uv.y < 0.84) {
        float gx = smoothstep(0.005, 0.0, abs(fract(v_uv.x * 16.0) - 0.5));
        float gy = smoothstep(0.008, 0.0, abs(fract(v_uv.y * 10.0) - 0.5));
        col = mix(col, u_primary, (gx + gy) * 0.045);
    }

    int counts[4] = int[4](3, 5, 5, 3);
    vec3 lineBase = mix(u_bg, u_primary, 0.22);

    // Draw edges and travelling synaptic pulses
    for (int l = 0; l < 3; l++) {
        int cA = counts[l];
        int cB = counts[l + 1];
        for (int i = 0; i < 5; i++) {
            if (i >= cA) break;
            vec2 a = nodePos(l, i, cA, aspect);
            for (int j = 0; j < 5; j++) {
                if (j >= cB) break;
                vec2 b = nodePos(l + 1, j, cB, aspect);
                float d = segDist(p, a, b);
                float lineMask = smoothstep(0.0038, 0.0012, d);
                col = mix(col, lineBase, lineMask * 0.65);

                // Travelling pulse dot staggered across connections
                float phase = fract(u_time * 1.0 - float(l) * 0.30 + float(i * 3 + j * 5) * 0.11);
                if ((i + j + l) % 2 == 0) {
                    vec2 pt = mix(a, b, phase);
                    float pd = length(p - pt);
                    float glow = smoothstep(0.022, 0.004, pd);
                    float core = smoothstep(0.009, 0.003, pd);
                    vec3 pCol = (l == 2) ? u_accent : u_primary;
                    col = mix(col, pCol, glow * 0.32 + core * 0.90);
                }
            }
        }
    }

    // Draw nodes on top
    for (int l = 0; l < 4; l++) {
        int c = counts[l];
        vec3 ringCol = (l == 3) ? u_accent : u_primary;
        float waveAct = 0.5 + 0.5 * sin((u_time * 6.2831853) - float(l) * 1.45);
        for (int i = 0; i < 5; i++) {
            if (i >= c) break;
            vec2 center = nodePos(l, i, c, aspect);
            float nd = length(p - center);
            float outer = smoothstep(0.036, 0.030, nd);
            float inner = smoothstep(0.027, 0.021, nd);
            float pulse = smoothstep(0.015, 0.005, nd) * (0.40 + 0.60 * waveAct);
            vec3 fillCol = mix(u_bg, ringCol, 0.10 + 0.16 * waveAct);
            col = mix(col, ringCol, outer);
            col = mix(col, fillCol, inner);
            col = mix(col, ringCol, pulse * 0.65);
        }
    }

    f_color = vec4(col, 1.0);
}
"""

EEG_BCI_SIGNAL_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec2 u_res;
uniform vec3 u_bg;
uniform vec3 u_primary;
uniform vec3 u_accent;

void main() {
    float aspect = u_res.x / u_res.y;
    vec2 uv = v_uv;
    vec3 col = u_bg;

    // Plot window for 3 EEG channels on right side (leaving room on left for labels)
    float x0 = 0.25;
    float x1 = 0.96;
    float y0 = 0.11;
    float y1 = 0.82;
    bool inBox = (uv.x >= x0 && uv.x <= x1 && uv.y >= y0 && uv.y <= y1);

    if (inBox) {
        vec3 panel = mix(u_bg, vec3(0.92, 0.89, 0.82), 0.70);
        col = panel;

        float nx = (uv.x - x0) / (x1 - x0);
        float ny = (uv.y - y0) / (y1 - y0);

        float gx = smoothstep(0.007, 0.0, abs(fract(nx * 10.0) - 0.5));
        float gy = smoothstep(0.010, 0.0, abs(fract(ny * 6.0) - 0.5));
        col = mix(col, u_primary, (gx + gy) * 0.06);

        // Sweep cursor
        float sweepX = fract(u_time);
        float cursorDist = abs(nx - sweepX);
        float trail = smoothstep(0.08, 0.0, fract(sweepX - nx));
        col = mix(col, u_accent, trail * 0.07);
        col = mix(col, u_accent, smoothstep(0.004, 0.001, cursorDist) * 0.65);

        float t = u_time * 6.2831853;
        // Alpha band (8-12 Hz): smooth rhythmic wave
        float yA = 0.70 + 0.055 * sin(nx * 18.8495 - t) * (0.78 + 0.22 * sin(nx * 6.2831 + t));
        float dA = smoothstep(0.0075, 0.0020, abs(uv.y - yA));
        col = mix(col, u_primary, dA * 0.95);

        // Beta band (13-30 Hz): active cognitive rhythm
        float yB = 0.46 + 0.048 * (0.65 * sin(nx * 37.6991 - t * 2.0) + 0.35 * cos(nx * 25.1327 + t));
        float dB = smoothstep(0.0070, 0.0018, abs(uv.y - yB));
        col = mix(col, u_accent, dB * 0.95);

        // Gamma band (30-80 Hz): high-frequency bursts
        float envG = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(nx * 12.5663 - t), 2.0);
        float yG = 0.23 + 0.045 * envG * sin(nx * 62.8318 - t * 3.0);
        float dG = smoothstep(0.0065, 0.0016, abs(uv.y - yG));
        col = mix(col, vec3(0.106, 0.102, 0.090), dG * 0.90);

        // Channel separator rules
        col = mix(col, mix(u_bg, u_primary, 0.28), smoothstep(0.003, 0.0, abs(uv.y - 0.58)));
        col = mix(col, mix(u_bg, u_primary, 0.28), smoothstep(0.003, 0.0, abs(uv.y - 0.345)));

        // Glowing tracking dots on the sweep cursor
        float sA = 0.70 + 0.055 * sin(sweepX * 18.8495 - t) * (0.78 + 0.22 * sin(sweepX * 6.2831 + t));
        float sB = 0.46 + 0.048 * (0.65 * sin(sweepX * 37.6991 - t * 2.0) + 0.35 * cos(sweepX * 25.1327 + t));
        float sEnv = 0.45 + 0.55 * pow(0.5 + 0.5 * sin(sweepX * 12.5663 - t), 2.0);
        float sG = 0.23 + 0.045 * sEnv * sin(sweepX * 62.8318 - t * 3.0);

        vec2 pA = vec2(mix(x0, x1, sweepX) * aspect, sA);
        vec2 pB = vec2(mix(x0, x1, sweepX) * aspect, sB);
        vec2 pG = vec2(mix(x0, x1, sweepX) * aspect, sG);
        vec2 pa = vec2(uv.x * aspect, uv.y);

        col = mix(col, u_primary, smoothstep(0.015, 0.006, length(pa - pA)));
        col = mix(col, u_accent,  smoothstep(0.015, 0.006, length(pa - pB)));
        col = mix(col, vec3(0.106, 0.102, 0.090), smoothstep(0.015, 0.006, length(pa - pG)));
    }

    // Crisp frame border around plot window
    float bx = step(abs(uv.x - x0), 0.0025) * step(y0, uv.y) * step(uv.y, y1);
    float bx2 = step(abs(uv.x - x1), 0.0025) * step(y0, uv.y) * step(uv.y, y1);
    float by = step(abs(uv.y - y0), 0.0035) * step(x0, uv.x) * step(uv.x, x1);
    float by2 = step(abs(uv.y - y1), 0.0035) * step(x0, uv.x) * step(uv.x, x1);
    col = mix(col, mix(u_bg, u_primary, 0.45), clamp(bx + bx2 + by + by2, 0.0, 1.0));

    f_color = vec4(col, 1.0);
}
"""

RADAR_SCAN_FRAGMENT = """
#version 330
in vec2 v_uv;
out vec4 f_color;
uniform float u_time;
uniform vec2 u_res;
uniform vec3 u_bg;
uniform vec3 u_primary;
uniform vec3 u_accent;

void main() {
    float aspect = u_res.x / u_res.y;
    vec2 p = vec2(v_uv.x * aspect, v_uv.y);
    vec2 c = vec2(0.35 * aspect, 0.46);
    vec2 dp = p - c;
    float r = length(dp);
    float maxR = 0.34;
    vec3 col = u_bg;

    if (r <= maxR) {
        col = mix(u_bg, vec3(0.92, 0.90, 0.84), 0.65);

        // Sweeping beam sector (clockwise)
        float theta = atan(dp.y, dp.x);
        float scan = -u_time * 6.2831853 + 1.5707963;
        float diff = mod(scan - theta, 6.2831853);
        float cone = smoothstep(1.35, 0.0, diff);
        float lead = smoothstep(0.032, 0.0, diff);
        col = mix(col, u_accent, cone * 0.24 + lead * 0.75);

        // Concentric radar rings
        for (int i = 1; i <= 4; i++) {
            float rr = maxR * (float(i) / 4.0);
            float ring = smoothstep(0.0045, 0.0012, abs(r - rr));
            col = mix(col, mix(u_bg, u_primary, 0.55), ring * 0.65);
        }

        // Crosshair axes
        float ax = smoothstep(0.0032, 0.0008, abs(dp.x));
        float ay = smoothstep(0.0032, 0.0008, abs(dp.y));
        col = mix(col, mix(u_bg, u_primary, 0.38), clamp(ax + ay, 0.0, 1.0));

        // 3 pulsing detection blips brightening as beam sweeps past
        vec2 blips[3] = vec2[3](
            c + vec2(0.14, 0.12),
            c + vec2(-0.18, 0.07),
            c + vec2(0.08, -0.20)
        );
        for (int b = 0; b < 3; b++) {
            vec2 bdp = blips[b] - c;
            float bTheta = atan(bdp.y, bdp.x);
            float bAge = mod(scan - bTheta, 6.2831853) / 6.2831853;
            float alive = smoothstep(0.75, 0.0, bAge);
            float bd = length(p - blips[b]);
            vec3 bCol = (b == 1) ? u_primary : u_accent;
            float core = smoothstep(0.017, 0.006, bd);
            float pulseR = 0.016 + bAge * 0.055;
            float ring = smoothstep(0.005, 0.001, abs(bd - pulseR)) * alive;
            col = mix(col, bCol, core * (0.28 + 0.72 * alive) + ring * 0.65);
        }
    }

    // Outer crisp circle rim
    float rim = smoothstep(0.006, 0.0015, abs(r - maxR));
    col = mix(col, u_primary, rim);

    // Center hub dot
    col = mix(col, u_primary, smoothstep(0.016, 0.008, r));

    f_color = vec4(col, 1.0);
}
"""


def _hex_to_vec3(hex_str: str) -> tuple[float, float, float]:
    h = hex_str.lstrip("#")
    return (int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0)


def gpu_info() -> dict[str, str]:
    """Query active OpenGL GPU vendor, renderer, and version."""
    ctx = moderngl.create_standalone_context()
    try:
        return {
            "vendor": ctx.info.get("GL_VENDOR", "unknown"),
            "renderer": ctx.info.get("GL_RENDERER", "unknown"),
            "version": ctx.info.get("GL_VERSION", "unknown"),
        }
    finally:
        ctx.release()


def render_shader_frames(
    fragment_shader: str,
    width: int = 900,
    height: int = 560,
    frames: int = 36,
    uniforms: Optional[dict] = None,
) -> tuple[list[Image.Image], dict]:
    """Render seamless shader frames on the GPU and return RGB Pillow images plus timing info."""
    t0 = time.perf_counter()
    ctx = moderngl.create_standalone_context()
    info = {
        "renderer": ctx.info.get("GL_RENDERER", "unknown"),
        "frames": frames,
        "resolution": f"{width}x{height}",
    }
    rgb_frames: list[Image.Image] = []

    try:
        prog = ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=fragment_shader)
        quad = ctx.buffer(struct.pack("8f", -1.0, -1.0, 1.0, -1.0, -1.0, 1.0, 1.0, 1.0))
        vao = ctx.simple_vertex_array(prog, quad, "in_pos")
        fbo = ctx.simple_framebuffer((width, height), components=4)
        fbo.use()

        if "u_res" in prog:
            prog["u_res"].value = (float(width), float(height))
        if uniforms:
            for k, v in uniforms.items():
                if k in prog:
                    prog[k].value = v

        for i in range(frames):
            if "u_time" in prog:
                prog["u_time"].value = i / float(frames)
            fbo.clear(0.0, 0.0, 0.0, 1.0)
            vao.render(moderngl.TRIANGLE_STRIP)
            raw = fbo.read(components=3, alignment=1)
            arr = np.frombuffer(raw, dtype=np.uint8).reshape((height, width, 3))
            rgb_frames.append(Image.fromarray(np.flipud(arr), mode="RGB"))
    finally:
        ctx.release()

    info["elapsed_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return rgb_frames, info


def save_zero_dither_gif(
    frames: list[Image.Image],
    output_path: Path,
    fps: int = 18,
    snap_bg_rgb: Optional[tuple[int, int, int]] = (246, 241, 228),
    colors: int = 128,
) -> Path:
    """Save RGB Pillow frames with a shared palette, LZW optimization, and ZERO dithering."""
    if not frames:
        raise ValueError("Cannot save GIF with zero frames.")

    sample_idx = sorted({0, len(frames) // 4, len(frames) // 2, (3 * len(frames)) // 4, len(frames) - 1})
    bg_fill = snap_bg_rgb if snap_bg_rgb is not None else (255, 255, 255)
    w, h = frames[0].size
    strip = Image.new("RGB", (w, h * len(sample_idx)), bg_fill)
    for idx, fi in enumerate(sample_idx):
        strip.paste(frames[fi], (0, idx * h))

    master_pal = strip.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    if snap_bg_rgb is not None:
        br, bg, bb = snap_bg_rgb
        pal = master_pal.getpalette()
        for k in range(colors):
            pr, pg, pb = pal[3 * k], pal[3 * k + 1], pal[3 * k + 2]
            if abs(pr - br) <= 4 and abs(pg - bg) <= 4 and abs(pb - bb) <= 4:
                pal[3 * k:3 * k + 3] = [br, bg, bb]
        master_pal.putpalette(pal)

    p_frames = [f.quantize(palette=master_pal, dither=Image.Dither.NONE) for f in frames]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = max(20, int(round(1000 / max(1, fps))))
    p_frames[0].save(
        str(output_path),
        save_all=True,
        append_images=p_frames[1:],
        duration=duration_ms,
        loop=0,
        optimize=True,
    )
    return output_path


def render_shader_gif(
    output_path: Path,
    fragment_shader: str = WAVE_FIELD_FRAGMENT,
    width: int = 800,
    height: int = 450,
    frames: int = 48,
    fps: int = 20,
    uniforms: Optional[dict] = None,
) -> tuple[Path, dict]:
    """Render a seamless looping GIF on the GPU using a GLSL fragment shader."""
    rgb_frames, info = render_shader_frames(
        fragment_shader=fragment_shader,
        width=width,
        height=height,
        frames=frames,
        uniforms=uniforms,
    )
    save_zero_dither_gif(rgb_frames, output_path, fps=fps, snap_bg_rgb=None)
    return output_path, info


def render_progress_bar_gif(
    output_path: Path,
    c1_hex: str = "#2743D8",
    c2_hex: str = "#146C38",
    c3_hex: str = "#82B11C",
    width: int = 1200,
    height: int = 18,
    frames: int = 36,
    fps: int = 20,
) -> tuple[Path, dict]:
    """GPU-render a smooth colour-shifting top progress bar GIF."""
    return render_shader_gif(
        output_path=output_path,
        fragment_shader=PROGRESS_BAR_FRAGMENT,
        width=width,
        height=height,
        frames=frames,
        fps=fps,
        uniforms={
            "u_c1": _hex_to_vec3(c1_hex),
            "u_c2": _hex_to_vec3(c2_hex),
            "u_c3": _hex_to_vec3(c3_hex),
        },
    )


def render_wave_demo_gif(
    output_path: Path,
    bg_hex: str = "#F6F1E4",
    primary_hex: str = "#2743D8",
    accent_hex: str = "#146C38",
    width: int = 800,
    height: int = 450,
    frames: int = 48,
    fps: int = 20,
) -> tuple[Path, dict]:
    """GPU-render a background-matched wave interference animation GIF."""
    return render_shader_gif(
        output_path=output_path,
        fragment_shader=WAVE_FIELD_FRAGMENT,
        width=width,
        height=height,
        frames=frames,
        fps=fps,
        uniforms={
            "u_bg": _hex_to_vec3(bg_hex),
            "u_primary": _hex_to_vec3(primary_hex),
            "u_accent": _hex_to_vec3(accent_hex),
        },
    )


if __name__ == "__main__":
    info = gpu_info()
    print(f"Active OpenGL GPU: {info['renderer']} ({info['vendor']}, {info['version']})")
