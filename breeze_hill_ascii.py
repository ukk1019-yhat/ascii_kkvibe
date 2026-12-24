#!/usr/bin/env python3
# Copyright (c) 2026 ukk1019-yhat
# All rights reserved.
"""
BREEZE HILL ASCII — Dreamy Fade-In / Emerging / Fade-Out Video-to-ASCII Art
Converts the reference anime breeze video into glowing colored ASCII art with a
smooth wave-ripple fade-in, living motion playback, and dreamy fade-out loop.

Pure Python + NumPy + Pillow + SciPy + FFmpeg (+ optional pygame-ce live preview).
Zero external fonts or OpenCV needed on Windows.

Examples:
    python breeze_hill_ascii.py                                      # live preview window
    python breeze_hill_ascii.py --at 3.5 --out breeze_preview.png    # single preview frame
    python breeze_hill_ascii.py --snap 0.8,3.5,7.8 --out breeze_snaps
    python breeze_hill_ascii.py --out breeze_hill_ascii.mp4          # full MP4 export
"""
import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

DEFAULT_INPUT = Path(r"c:\Users\ukkuk\Downloads\b98f294a646cd969b43d62c985bb8142.mp4")

# Crisp 16:9 widescreen grid (1600x900)
COLS, ROWS = 200, 75
CELL_W, CELL_H = 8, 12
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H

# Rich ASCII ramp (dark -> bright sunlit clouds & white shirt)
RAMP = " .,:;i!+*?rsvcoakuxnZ0O8Q#%@M"
RAMP_ARR = np.frombuffer(RAMP.encode("ascii"), dtype=np.uint8)


def load_mono_font(size):
    for candidate in (
        Path(__file__).with_name("IBMPlexMono-Bold.ttf"),
        Path(r"C:\Windows\Fonts\consolab.ttf"),
        Path(r"C:\Windows\Fonts\courbd.ttf"),
        Path(r"C:\Windows\Fonts\lucon.ttf"),
        Path(r"C:\Windows\Fonts\consola.ttf"),
    ):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def build_glyph_masks(w=CELL_W, h=CELL_H):
    """Pre-rasterize ASCII glyphs preserving natural aspect ratio and baseline."""
    scale = 10
    sw, sh = w * scale, h * scale
    face = load_mono_font(int(sh * 0.96))
    masks = np.zeros((128, h, w), dtype=np.uint8)
    for code in range(33, 127):
        ch = chr(code)
        page = Image.new("L", (sw, sh), 0)
        draw = ImageDraw.Draw(page)
        draw.text((sw // 2, int(sh * 0.78)), ch, font=face, fill=255, anchor="ms")
        small = page.resize((w, h), Image.Resampling.BOX)
        arr = np.asarray(small, dtype=np.float32) / 255.0
        masks[code] = np.clip(np.rint(255.0 * (arr ** 0.65)), 0, 255).astype(np.uint8)
    return masks


def draw_ascii_glow(codes, colors, masks):
    """Composite colored ASCII glyphs onto RGB canvas with soft cinematic sunlight bloom."""
    strokes = masks[codes].astype(np.uint16)                    # (R, C, h, w)
    pixels = strokes[..., None] * colors[:, :, None, None, :]   # (R, C, h, w, 3)
    tiles = ((pixels + 127) // 255).astype(np.uint8)
    canvas = tiles.swapaxes(1, 2).reshape(HEIGHT, WIDTH, 3)

    paper = Image.fromarray(canvas)
    small = np.asarray(paper.resize((COLS, ROWS), Image.Resampling.BOX), dtype=np.float32)
    near = gaussian_filter(small, (0.65, 0.75, 0.0))
    far = gaussian_filter((small / 255.0) ** 1.75, (2.2, 2.8, 0.0)) * 135.0
    glow_small = np.clip(near * 0.52 + far, 0.0, 255.0).astype(np.uint8)
    bloom = Image.fromarray(glow_small).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    return np.asarray(ImageChops.screen(paper, bloom))


def probe_video(path):
    """Return (fps, duration) via ffprobe."""
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate:format=duration",
        "-of", "default=noprint_wrappers=1", str(path),
    ]
    out = subprocess.check_output(cmd, text=True)
    fps, dur = 30.0, 8.0
    for line in out.splitlines():
        if line.startswith("r_frame_rate="):
            num, den = line.split("=", 1)[1].split("/")
            fps = float(num) / max(float(den), 1.0)
        elif line.startswith("duration="):
            dur = float(line.split("=", 1)[1])
    return fps, dur


def load_video_grid_frames(path, cols=COLS, rows=ROWS):
    """Decode all video frames directly downsampled to (N, ROWS, COLS, 3) float32 via ffmpeg."""
    cmd = [
        "ffmpeg", "-v", "error", "-i", str(path),
        "-vf", f"scale={cols}:{rows}:flags=area",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    raw = subprocess.check_output(cmd)
    frame_bytes = cols * rows * 3
    n = len(raw) // frame_bytes
    if n == 0:
        raise RuntimeError(f"No frames decoded from {path}")
    arr = np.frombuffer(raw[: n * frame_bytes], dtype=np.uint8).reshape(n, rows, cols, 3)
    return arr.astype(np.float32)


def smoothstep(x):
    x = np.clip(x, 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


class BreezeAsciiShow:
    def __init__(self, video_path=DEFAULT_INPUT):
        if not Path(video_path).exists():
            raise FileNotFoundError(f"Video not found: {video_path}")
        self.fps, self.duration = probe_video(video_path)
        self.frames = load_video_grid_frames(video_path)
        self.n_frames = len(self.frames)
        self.masks = build_glyph_masks()

        # Per-cell dreamy diagonal wave + subtle noise offset for emerging / fading animation
        rng = np.random.default_rng(77)
        rr, cc = np.indices((ROWS, COLS), dtype=np.float32)
        self.rn = rr / max(ROWS - 1, 1)
        self.cn = cc / max(COLS - 1, 1)
        # Diagonal breeze wave sweeping gracefully from bottom-left grassy hill across the boy & clouds!
        self.wave_order = (self.cn * 0.62 + (1.0 - self.rn) * 0.38) + rng.uniform(-0.10, 0.10, (ROWS, COLS)).astype(np.float32)
        self.wave_order = np.clip(self.wave_order, 0.0, 1.0)
        self.cell_ph = rng.uniform(0.0, math.tau, (ROWS, COLS)).astype(np.float32)
        self.scramble = np.frombuffer(b".:,;*+i!o", dtype=np.uint8)[rng.integers(0, 9, (ROWS, COLS))]

    def render_frame(self, t):
        t_mod = t % self.duration
        idx = min(self.n_frames - 1, int(t_mod * self.fps))
        rgb = self.frames[idx].copy()

        # Slight saturation & warm sunlight lift so sky blues, green grass, and white shirt glow beautifully
        lum = (0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]) / 255.0
        rgb = np.clip(lum[..., None] * 255.0 + (rgb - lum[..., None] * 255.0) * 1.22, 0.0, 255.0)
        rgb = np.clip(rgb * 1.06, 0.0, 255.0)

        # Dreamy fade-in (0.0 -> 2.3s), alive playback (2.3 -> dur-2.1s), fade-out (dur-2.1 -> dur)
        fade_in_end = min(2.35, self.duration * 0.30)
        fade_out_start = max(self.duration - 2.15, self.duration * 0.70)

        if t_mod < fade_in_end:
            p = t_mod / fade_in_end
            vis = smoothstep((p * 1.45 - self.wave_order * 0.55) / 0.45)
        elif t_mod > fade_out_start:
            p = (t_mod - fade_out_start) / (self.duration - fade_out_start)
            vis = 1.0 - smoothstep((p * 1.45 - (1.0 - self.wave_order) * 0.55) / 0.45)
        else:
            vis = np.ones((ROWS, COLS), dtype=np.float32)

        # Subtle glowing edge sparkle right along the emerging / fading wavefront!
        edge_glow = np.exp(-((vis - 0.5) / 0.22) ** 2) * ((t_mod < fade_in_end) | (t_mod > fade_out_start))

        # Apply visibility fade to ink brightness & character density
        lum_vis = np.clip(lum * vis + edge_glow * 0.35, 0.0, 1.0)
        c_idx = np.clip(np.rint(np.power(lum_vis, 0.76) * (len(RAMP) - 1)), 0, len(RAMP) - 1).astype(np.intp)
        codes = RAMP_ARR[c_idx].copy()

        # Transitioning frontier cells twinkle with soft emerging symbols (., : * +)
        frontier = (vis > 0.08) & (vis < 0.72)
        codes[frontier] = self.scramble[frontier]
        codes[vis <= 0.04] = ord(" ")

        # Blend original rich anime colors + crisp white-gold glint on emerging edge
        col = rgb * vis[..., None] + edge_glow[..., None] * np.array([255.0, 248.0, 224.0], np.float32) * 0.45

        # Subtle floating breeze pollen / light specks gently drifting across the scene
        phase = math.tau * t_mod / self.duration
        for k in range(28):
            pr = int(((k * 19 + 5) - t_mod * (2.5 + (k % 3))) % ROWS)
            pc = int(((k * 29 + 11) + t_mod * (6.5 + (k % 4)) + math.sin(phase * 2.0 + k) * 3.0) % COLS)
            if vis[pr, pc] > 0.35:
                codes[pr, pc] = ord("*") if k % 3 == 0 else ord(".")
                col[pr, pc] = np.clip(col[pr, pc] * 0.3 + np.array([255.0, 252.0, 232.0]) * 0.9, 0.0, 255.0)

        # Clean bottom-right watermark "@ukk1019-yhat"
        tag = b"@ukk1019-yhat"
        wr, wc0 = ROWS - 2, COLS - len(tag) - 3
        codes[wr, wc0:wc0 + len(tag)] = list(tag)
        col[wr, wc0:wc0 + len(tag)] = (255, 242, 204)

        ink_u8 = np.clip(col, 0.0, 255.0).astype(np.uint8)
        return draw_ascii_glow(codes, ink_u8, self.masks)


def run_live(show):
    import pygame

    pygame.init()
    info = pygame.display.Info()
    scale = min(1.0, (info.current_w - 80) / WIDTH, (info.current_h - 110) / HEIGHT)
    win_w, win_h = int(round(WIDTH * scale)), int(round(HEIGHT * scale))
    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption("Breeze Hill ASCII  |  Space: Restart · Esc: Quit")
    clock = pygame.time.Clock()
    t = 0.0
    running = True
    while running:
        dt = min(0.05, clock.tick(30) / 1000.0)
        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_SPACE:
                    t = 0.0
        t = (t + dt) % show.duration
        frame = show.render_frame(t)
        surf = pygame.image.frombuffer(frame.tobytes(), (WIDTH, HEIGHT), "RGB")
        screen.blit(pygame.transform.smoothscale(surf, (win_w, win_h)), (0, 0))
        pygame.display.set_caption(f"Breeze Hill ASCII — {t:.1f}/{show.duration:.1f}s · {clock.get_fps():.0f} FPS  |  Space: Restart · Esc: Quit")
        pygame.display.flip()
    pygame.quit()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="source video path")
    ap.add_argument("--at", type=float, default=None, help="save a single preview PNG at this second")
    ap.add_argument("--snap", type=str, default=None, help="comma-separated timestamps to save in --out dir")
    ap.add_argument("--out", type=Path, default=None, help="output file path (.png with --at, dir with --snap, .mp4 otherwise)")
    args = ap.parse_args()

    show = BreezeAsciiShow(args.input)
    if args.snap is not None:
        out_dir = args.out or Path(".")
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in args.snap.split(","):
            t = float(s.strip()) % show.duration
            p = out_dir / f"breeze_{t:05.2f}s.png"
            Image.fromarray(show.render_frame(t)).save(p)
            print(f"saved {p}")
        return
    if args.at is not None:
        out_path = args.out or Path("breeze_preview.png")
        Image.fromarray(show.render_frame(args.at % show.duration)).save(out_path)
        print(f"saved {out_path}")
        return
    if args.out is None:
        run_live(show)
        return

    out_path = args.out
    fps_out = int(round(show.fps))
    total_frames = show.n_frames
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(fps_out), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-preset", "veryfast", "-movflags", "+faststart",
        str(out_path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(total_frames):
            frame = show.render_frame(i / show.fps)
            proc.stdin.write(frame.tobytes())
            if i % fps_out == 0:
                print(f"\r{i / show.fps:5.1f}/{show.duration:.1f} s", end="", flush=True)
    if proc.returncode:
        raise SystemExit("ffmpeg failed")
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
