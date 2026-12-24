#!/usr/bin/env python3
# Copyright (c) 2026 ukk1019-yhat
# All rights reserved.
"""
NEON RAIN ASCII — Cyberpunk Street at Night ("UKK CITY")
Seamless 15-second vertical 9:16 (1080x1920, 60 fps) glowing colored ASCII art video.
Pure Python + NumPy + Pillow + SciPy. Zero external fonts or assets needed on Windows.

Examples:
    python neon_rain_ascii.py --at 3.0 --out neon_preview.png
    python neon_rain_ascii.py --out neon_rain.mp4
"""
import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

# Exact 9:16 (1080x1920)
COLS, ROWS = 180, 160
CELL_W, CELL_H = 6, 12
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H
DURATION = 15.0
FPS = 60

RAMP = " .,:;i1tfLCG08@"
RAMP_ARR = np.frombuffer(RAMP.encode("ascii"), dtype=np.uint8)

# Crisp 3x5 bitmap font for the "UKK CITY" glowing sign
FONT_3X5 = {
    "U": ("#.#", "#.#", "#.#", "#.#", "###"),
    "K": ("#.#", "#.#", "##.", "#.#", "#.#"),
    "C": ("###", "#..", "#..", "#..", "###"),
    "I": ("###", ".#.", ".#.", ".#.", "###"),
    "T": ("###", ".#.", ".#.", ".#.", ".#."),
    "Y": ("#.#", "#.#", ".#.", ".#.", ".#."),
    " ": ("...", "...", "...", "...", "..."),
}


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
    """Pre-rasterize ASCII characters into uint8 alpha masks (128, h, w) preserving aspect & baseline."""
    scale = 12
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
    """Composite colored ASCII glyphs onto RGB canvas and apply neon bloom."""
    strokes = masks[codes].astype(np.uint16)                    # (R, C, h, w)
    pixels = strokes[..., None] * colors[:, :, None, None, :]   # (R, C, h, w, 3)
    tiles = ((pixels + 127) // 255).astype(np.uint8)
    canvas = tiles.swapaxes(1, 2).reshape(HEIGHT, WIDTH, 3)

    # Fast grid-space neon bloom (near + wide halo)
    paper = Image.fromarray(canvas)
    small = np.asarray(paper.resize((COLS, ROWS), Image.Resampling.BOX), dtype=np.float32)
    near = gaussian_filter(small, (0.75, 0.85, 0.0))
    far = gaussian_filter((small / 255.0) ** 1.6, (2.6, 3.2, 0.0)) * 195.0
    glow_small = np.clip(near * 0.85 + far, 0.0, 255.0).astype(np.uint8)
    bloom = Image.fromarray(glow_small).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    return np.asarray(ImageChops.screen(paper, bloom))


def stamp_bitmap_text(codes, colors, text, r0, c_center, fg, bg_border=None):
    """Draw bold 3x5 bitmap text onto the ASCII grid."""
    total_w = len(text) * 4 - 1
    c0 = c_center - total_w // 2
    if bg_border is not None:
        r_top, r_bot = r0 - 2, r0 + 6
        c_left, c_right = c0 - 3, c0 + total_w + 2
        codes[r_top:r_bot + 1, c_left:c_right + 1] = ord(" ")
        colors[r_top:r_bot + 1, c_left:c_right + 1] = 0
        codes[r_top, c_left:c_right + 1] = ord("-")
        codes[r_bot, c_left:c_right + 1] = ord("=")
        codes[r_top:r_bot + 1, c_left] = ord("|")
        codes[r_top:r_bot + 1, c_right] = ord("|")
        colors[r_top, c_left:c_right + 1] = bg_border
        colors[r_bot, c_left:c_right + 1] = bg_border
        colors[r_top:r_bot + 1, c_left] = bg_border
        colors[r_top:r_bot + 1, c_right] = bg_border
    for idx, ch in enumerate(text.upper()):
        pat = FONT_3X5.get(ch, FONT_3X5[" "])
        cc = c0 + idx * 4
        for dr, row_s in enumerate(pat):
            for dc, px in enumerate(row_s):
                if px == "#":
                    if 0 <= r0 + dr < ROWS and 0 <= cc + dc < COLS:
                        codes[r0 + dr, cc + dc] = ord("@")
                        colors[r0 + dr, cc + dc] = fg


class NeonRainScene:
    def __init__(self, seed=2077):
        self.masks = build_glyph_masks()
        self.rng = np.random.default_rng(seed)

        # Coordinate grids
        rr, cc = np.indices((ROWS, COLS), dtype=np.float32)
        self.rr = rr
        self.cc = cc
        self.horizon = 98.0  # wet pavement starts at row 98

        # Precompute static cyberpunk skyscraper silhouettes & lit windows
        self.base_lum = np.zeros((ROWS, COLS), dtype=np.float32)
        self.base_col = np.zeros((ROWS, COLS, 3), dtype=np.float32)
        self._build_city()

        # Neon hanging signs: (r0, r1, c0, c1, color_rgb, flicker_speed, phase)
        self.signs = [
            (30, 56, 18, 23, np.array([255, 65, 165], np.float32), 3, 0.4),   # Hot pink
            (46, 74, 34, 39, np.array([55, 195, 255], np.float32), 2, 1.8),   # Electric cyan
            (62, 82, 48, 52, np.array([255, 198, 65], np.float32), 4, 2.7),   # Gold
            (28, 54, 155, 160, np.array([65, 185, 255], np.float32), 2, 1.1), # Blue
            (48, 76, 138, 143, np.array([255, 70, 175], np.float32), 5, 0.9), # Magenta-pink
            (60, 82, 125, 129, np.array([255, 205, 75], np.float32), 3, 3.2), # Warm gold
        ]

        # Precompute rain streaks (seamless periodic over 15s)
        n_rain = 420
        self.rain_c = self.rng.uniform(0.0, COLS, n_rain).astype(np.float32)
        self.rain_r0 = self.rng.uniform(0.0, ROWS, n_rain).astype(np.float32)
        self.rain_spd = self.rng.choice([3.0, 4.0, 5.0], n_rain).astype(np.float32)  # exact loops/15s
        self.rain_len = self.rng.integers(3, 8, n_rain)
        self.rain_col = np.array([
            [115, 210, 255],
            [185, 225, 255],
            [255, 165, 220],
        ], dtype=np.float32)[self.rng.integers(0, 3, n_rain)]

        # Precompute puddle ripple centers on the wet pavement
        n_rip = 14
        self.rip_r = self.rng.uniform(self.horizon + 6, ROWS - 8, n_rip).astype(np.float32)
        self.rip_c = self.rng.uniform(22, COLS - 22, n_rip).astype(np.float32)
        self.rip_ph = self.rng.uniform(0.0, 1.0, n_rip).astype(np.float32)
        self.rip_freq = self.rng.choice([2.0, 3.0], n_rip).astype(np.float32)
        self.rip_col = np.array([
            [255, 85, 175],
            [70, 205, 255],
            [255, 205, 85],
        ], dtype=np.float32)[self.rng.integers(0, 3, n_rip)]

        # Subtle background rain noise / atmospheric stars
        self.grain = self.rng.random((ROWS, COLS)).astype(np.float32)

    def _build_city(self):
        rng = self.rng
        # Deep midnight indigo-violet sky gradient
        sky_t = np.clip(self.rr / self.horizon, 0.0, 1.0)
        self.base_col[:, :, 0] = 6.0 + 26.0 * (sky_t ** 2.2)
        self.base_col[:, :, 1] = 8.0 + 14.0 * (sky_t ** 1.8)
        self.base_col[:, :, 2] = 24.0 + 48.0 * (sky_t ** 1.5)
        self.base_lum[:] = 0.08 + 0.14 * (sky_t ** 2.0)

        # Distant glowing horizon mist between skyscrapers
        dist_center = np.abs(self.cc - COLS * 0.5)
        mist = np.exp(-((self.rr - (self.horizon - 6.0)) / 14.0) ** 2) * np.exp(-(dist_center / 36.0) ** 2)
        self.base_col += mist[..., None] * np.array([95.0, 48.0, 118.0], np.float32)
        self.base_lum += mist * 0.45

        # Left and right receding skyscrapers
        buildings = [
            # Left canyon
            (0, 28, 12, (16, 18, 38)),
            (24, 48, 22, (20, 16, 42)),
            (44, 64, 38, (14, 20, 38)),
            (60, 74, 54, (18, 16, 34)),
            # Right canyon
            (152, 180, 10, (16, 18, 38)),
            (132, 156, 20, (20, 16, 42)),
            (116, 136, 36, (14, 20, 38)),
            (106, 120, 52, (18, 16, 34)),
        ]
        win_pal = np.array([
            [255, 195, 85],
            [255, 95, 175],
            [70, 205, 255],
            [255, 235, 190],
        ], dtype=np.float32)

        for c0, c1, r_top, body in buildings:
            r_bot = int(self.horizon)
            self.base_col[r_top:r_bot, c0:c1] = body
            self.base_lum[r_top:r_bot, c0:c1] = 0.22
            # Vertical building edge highlight
            self.base_col[r_top:r_bot, c0] = (65, 95, 155)
            self.base_col[r_top:r_bot, c1 - 1] = (145, 70, 135)
            self.base_lum[r_top:r_bot, c0] = 0.55
            self.base_lum[r_top:r_bot, c1 - 1] = 0.55
            # Lit skyscraper windows
            for r in range(r_top + 3, r_bot - 4, 4):
                for c in range(c0 + 2, c1 - 2, 4):
                    if rng.random() < 0.52:
                        wc = win_pal[rng.integers(0, len(win_pal))]
                        self.base_col[r:r + 2, c:c + 2] = wc * rng.uniform(0.55, 0.95)
                        self.base_lum[r:r + 2, c:c + 2] = rng.uniform(0.55, 0.90)

        # Distant silhouette towers right in the vanishing valley
        for c0, c1, r_top in ((74, 86, 66), (86, 98, 58), (98, 108, 70)):
            r_bot = int(self.horizon)
            self.base_col[r_top:r_bot, c0:c1] = (16, 18, 36)
            self.base_lum[r_top:r_bot, c0:c1] = 0.18

    def render_frame(self, t):
        ang = math.tau * t / DURATION
        lum = self.base_lum.copy()
        col = self.base_col.copy()

        # 1. Gently flickering shop neon signs (pink, blue, gold)
        sign_glow = np.zeros((ROWS, COLS, 3), dtype=np.float32)
        for r0, r1, c0, c1, scol, spd, ph in self.signs:
            flick = 0.78 + 0.22 * math.sin(ang * spd + ph)
            if math.sin(ang * (spd * 2 + 1) + ph * 3.0) > 0.96:
                flick *= 0.45
            sign_glow[r0:r1, c0:c1] = scol * flick
            lum[r0:r1, c0:c1] = np.maximum(lum[r0:r1, c0:c1], 0.88 * flick)
            # Soft neon halo around sign
            pr0, pr1 = max(0, r0 - 4), min(ROWS, r1 + 4)
            pc0, pc1 = max(0, c0 - 5), min(COLS, c1 + 5)
            col[pr0:pr1, pc0:pc1] += scol * (0.14 * flick)

        col = np.where(sign_glow.max(axis=2, keepdims=True) > 0, sign_glow, col)

        # 2. Wet asphalt pavement with vertically smeared neon reflections
        h = int(self.horizon)
        pave_rows = ROWS - h
        # Mirror upper street rows onto pavement
        src_r = np.clip((h - 1 - np.arange(pave_rows) * 1.15).astype(int), 0, h - 1)
        refl = col[src_r].copy()
        refl_lum = lum[src_r].copy()
        # Horizontal water-streak smear & perspective fade
        refl = gaussian_filter(refl, (1.2, 2.2, 0.0))
        wave = 0.55 + 0.45 * np.sin(np.arange(pave_rows)[:, None] * 0.55 + ang * 4.0)
        fade = np.linspace(0.68, 0.32, pave_rows)[:, None]
        col[h:] = np.array([6.0, 8.0, 20.0], np.float32) + refl * (wave * fade)[..., None] * 0.82
        lum[h:] = 0.14 + refl_lum * (wave * fade) * 0.72

        # Soft reflected glow from the overhead "UKK CITY" sign down the wet road center
        pulse = 0.86 + 0.14 * math.sin(ang * 3.0)
        road_y = np.arange(pave_rows, dtype=np.float32)[:, None]
        road_x = np.arange(COLS, dtype=np.float32)[None, :]
        sign_rx = np.exp(-((road_x - COLS * 0.5) / 16.0) ** 2)
        sign_ry = np.exp(-((road_y - 26.0) / 22.0) ** 2)
        sign_shimmer = 0.62 + 0.38 * np.sin(road_y * 0.85 + ang * 5.0)
        sign_refl = sign_rx * sign_ry * sign_shimmer * pulse
        col[h:] += sign_refl[..., None] * np.array([150.0, 95.0, 145.0], np.float32) * 0.55
        lum[h:] = np.maximum(lum[h:], sign_refl * 0.52)

        # Perspective road lane markings receding into horizon
        road_t = np.arange(pave_rows, dtype=np.float32) / max(pave_rows - 1, 1)
        for side in (-1.0, 1.0):
            lane_c = (COLS * 0.5 + side * (10.0 + 78.0 * road_t)).astype(int)
            rows_idx = np.arange(h, ROWS)
            valid = (lane_c >= 0) & (lane_c < COLS)
            col[rows_idx[valid], lane_c[valid]] += np.array([85.0, 110.0, 165.0], np.float32)
            lum[rows_idx[valid], lane_c[valid]] = np.maximum(lum[rows_idx[valid], lane_c[valid]], 0.50)

        # Map luminance to ASCII characters
        idx = np.clip(np.rint(np.power(np.clip(lum, 0.0, 1.0), 0.78) * (len(RAMP) - 1)), 0, len(RAMP) - 1).astype(np.intp)
        codes = RAMP_ARR[idx].copy()

        # Draw glowing neon sign outlines/characters
        for r0, r1, c0, c1, scol, spd, ph in self.signs:
            codes[r0:r1, c0:c1] = ord("#")
            codes[r0, c0:c1] = ord("-")
            codes[r1 - 1, c0:c1] = ord("-")
            codes[r0:r1, c0] = ord("|")
            codes[r0:r1, c1 - 1] = ord("|")
            for rr in range(r0 + 2, r1 - 2, 2):
                codes[rr, c0 + 1:c1 - 1] = ord("=")

        # 3. Expanding glowing ripples on wet puddles
        for pr, pc, ph, freq, rcol in zip(self.rip_r, self.rip_c, self.rip_ph, self.rip_freq, self.rip_col):
            p = (t / DURATION * freq + ph) % 1.0
            rx = 2.0 + p * 16.0
            ry = 0.8 + p * 4.5
            alpha = (1.0 - p) ** 1.6
            if alpha < 0.05:
                continue
            r0 = max(h, int(pr - ry - 1))
            r1 = min(ROWS, int(pr + ry + 2))
            c0 = max(0, int(pc - rx - 1))
            c1 = min(COLS, int(pc + rx + 2))
            yy, xx = np.ogrid[r0:r1, c0:c1]
            d = np.sqrt(((xx - pc) / rx) ** 2 + ((yy - pr) / ry) ** 2)
            ring = np.abs(d - 1.0) < (0.18 / max(p, 0.25))
            if ring.any():
                sub_col = col[r0:r1, c0:c1]
                sub_col[ring] = np.clip(sub_col[ring] + rcol * alpha * 0.95, 0.0, 255.0)
                sub_codes = codes[r0:r1, c0:c1]
                sub_codes[ring] = ord("o") if p < 0.45 else ord("~")

        # 4. Slanted falling rain streaks (seamless loop)
        for c_base, r_base, spd, rlen, rcol in zip(self.rain_c, self.rain_r0, self.rain_spd, self.rain_len, self.rain_col):
            progress = (t / DURATION) * spd
            head_r = (r_base + progress * ROWS) % ROWS
            head_c = (c_base - progress * 24.0) % COLS
            for s in range(int(rlen)):
                rr = int(head_r - s) % ROWS
                cc = int(head_c + s * 0.32) % COLS
                fade = (1.0 - s / max(rlen, 1)) * 0.88
                codes[rr, cc] = ord("/")
                col[rr, cc] = np.clip(col[rr, cc] * 0.35 + rcol * fade, 0.0, 255.0)

        # 5. Prominent glowing "UKK CITY" overhead sign
        pulse = 0.86 + 0.14 * math.sin(ang * 3.0)
        sign_fg = np.array([255, 224, 130], np.float32) * pulse
        sign_border = np.array([255, 78, 178], np.float32) * pulse
        # Clear interior dark backing so rain/city noise never muddies the letters
        fr0, fr1, fc0, fc1 = 23, 40, COLS // 2 - 12, COLS // 2 + 12
        codes[fr0:fr1 + 1, fc0:fc1 + 1] = ord(" ")
        col[fr0:fr1 + 1, fc0:fc1 + 1] = (14, 10, 28)
        stamp_bitmap_text(codes, col, "UKK", 26, COLS // 2, sign_fg, None)
        stamp_bitmap_text(codes, col, "CITY", 33, COLS // 2, np.array([95, 225, 255], np.float32) * pulse, None)
        # Outer glowing neon frame around UKK CITY
        codes[fr0, fc0:fc1 + 1] = ord("=")
        codes[fr1, fc0:fc1 + 1] = ord("=")
        codes[fr0:fr1 + 1, fc0] = ord("|")
        codes[fr0:fr1 + 1, fc1] = ord("|")
        codes[fr0, fc0] = codes[fr0, fc1] = codes[fr1, fc0] = codes[fr1, fc1] = ord("+")
        col[fr0, fc0:fc1 + 1] = sign_border
        col[fr1, fc0:fc1 + 1] = sign_border
        col[fr0:fr1 + 1, fc0] = sign_border
        col[fr0:fr1 + 1, fc1] = sign_border

        # 6. Bottom-right watermark "@ukk1019-yhat"
        tag = b"@ukk1019-yhat"
        wr, wc0 = ROWS - 3, COLS - len(tag) - 3
        codes[wr, wc0:wc0 + len(tag)] = list(tag)
        col[wr, wc0:wc0 + len(tag)] = (255, 224, 168)

        # Clamp uint8 ink and render glowing ASCII image
        ink_u8 = np.clip(col, 0.0, 255.0).astype(np.uint8)
        return draw_ascii_glow(codes, ink_u8, self.masks)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", type=float, default=None, help="save a single preview PNG at this second (0..15)")
    ap.add_argument("--out", type=Path, default=None, help="output file path (.png with --at, .mp4 otherwise)")
    ap.add_argument("--fps", type=int, default=FPS, help="frame rate for video export (default: 60)")
    args = ap.parse_args()

    scene = NeonRainScene()
    if args.at is not None:
        out_path = args.out or Path("preview.png")
        frame = scene.render_frame(args.at % DURATION)
        Image.fromarray(frame).save(out_path)
        print(f"saved {out_path}")
        return

    out_path = args.out or Path("video.mp4")
    total_frames = int(round(DURATION * args.fps))
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{WIDTH}x{HEIGHT}", "-r", str(args.fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-preset", "veryfast", "-movflags", "+faststart",
        str(out_path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(total_frames):
            frame = scene.render_frame(i / args.fps)
            proc.stdin.write(frame.tobytes())
            if i % args.fps == 0:
                print(f"\r{i / args.fps:5.1f}/{DURATION:.1f} s", end="", flush=True)
    if proc.returncode:
        raise SystemExit("ffmpeg failed")
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
