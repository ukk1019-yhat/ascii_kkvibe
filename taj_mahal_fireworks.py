#!/usr/bin/env python3
# Copyright (c) 2026 ukk1019-yhat
# All rights reserved.
"""
TAJ MAHAL FIREWORKS — Glowing Golden-White ASCII Art Animation
Seamless 16-second vertical 9:16 (1080x1920, 60 fps) fireworks show over the Taj Mahal
with live water reflections in the foreground Yamuna/reflecting pool.

Pure Python + NumPy + Pillow + SciPy (+ optional pygame-ce live preview).
Zero external assets or font downloads needed on Windows.

Examples:
    python taj_mahal_fireworks.py                                 # live preview window
    python taj_mahal_fireworks.py --at 4.5 --out taj_preview.png  # single preview PNG
    python taj_mahal_fireworks.py --snap 1,4.5,8,12 --out snaps   # multiple keyframes
    python taj_mahal_fireworks.py --out taj_mahal.mp4             # full 60 fps MP4 (needs ffmpeg)
"""
import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

# Exact vertical 9:16 (1080x1920)
COLS, ROWS = 180, 160
CELL_W, CELL_H = 6, 12
WIDTH, HEIGHT = COLS * CELL_W, ROWS * CELL_H
DURATION = 16.0
FPS = 60

# Horizon / reflecting pool waterline (rows 0..WATER_ROW-1 = sky + Taj Mahal; WATER_ROW..ROWS-1 = reflection)
WATER_ROW = 132

RAMP = " .,:;i!|+*=oO08Q#%@M"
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
    """Pre-rasterize crisp ASCII glyphs preserving natural aspect ratio and baseline."""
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
    """Composite colored ASCII glyphs onto RGB canvas with cinematic golden-white bloom."""
    strokes = masks[codes].astype(np.uint16)                    # (R, C, h, w)
    pixels = strokes[..., None] * colors[:, :, None, None, :]   # (R, C, h, w, 3)
    tiles = ((pixels + 127) // 255).astype(np.uint8)
    canvas = tiles.swapaxes(1, 2).reshape(HEIGHT, WIDTH, 3)

    paper = Image.fromarray(canvas)
    small = np.asarray(paper.resize((COLS, ROWS), Image.Resampling.BOX), dtype=np.float32)
    near = gaussian_filter(small, (0.72, 0.85, 0.0))
    far = gaussian_filter((small / 255.0) ** 1.48, (2.8, 3.4, 0.0)) * 285.0
    glow_small = np.clip(near * 0.95 + far, 0.0, 255.0).astype(np.uint8)
    bloom = Image.fromarray(glow_small).resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    return np.asarray(ImageChops.screen(paper, bloom))


def paint_taj_mahal(scale=4):
    """Paint an iconic, crisp, symmetrical illuminated Taj Mahal above WATER_ROW."""
    tw, th = COLS * scale, ROWS * scale
    img = Image.new("RGB", (tw, th), (0, 0, 0))
    d = ImageDraw.Draw(img)

    cx = tw * 0.50
    base_y = WATER_ROW * scale           # marble platform meets waterline
    plinth_h = 6 * scale                 # elevated marble terrace plinth
    plinth_top = base_y - plinth_h

    # Palette: moonlit ivory marble + warm golden arch uplighting + deep arch shadows
    marble = (224, 220, 214)
    marble_hi = (255, 250, 240)
    marble_sh = (146, 148, 166)
    marble_dp = (86, 90, 114)
    arch_dark = (22, 18, 28)
    arch_warm = (255, 198, 98)
    arch_amber = (224, 138, 52)
    gold = (255, 218, 112)
    tree_col = (18, 26, 26)
    tree_rim = (52, 68, 66)

    def rect(x0, y0, x1, y1, fill, outline=None, ow=1):
        d.rectangle([x0, y0, x1, y1], fill=fill, outline=outline, width=ow)

    def poly(pts, fill, outline=None, ow=1):
        d.polygon(pts, fill=fill, outline=outline, width=ow)

    def ell(x, y, rx, ry, fill, outline=None, ow=1):
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=fill, outline=outline, width=ow)

    def onion_dome(dcx, dbase_y, rx, ry, finial_h, col_main=marble, col_hi=marble_hi, col_sh=marble_sh):
        """Draw a graceful Mughal onion dome with inverted lotus crown & golden kalasha spire."""
        # Slight inward neck + bulbous upper dome + pointed apex
        pts_l, pts_r = [], []
        n = 28
        for i in range(n + 1):
            t = i / n  # 0 at base, 1 at apex
            if t < 0.22:
                w = rx * (0.86 + 0.14 * math.sin(t / 0.22 * math.pi * 0.5))
            elif t < 0.72:
                u = (t - 0.22) / 0.50
                w = rx * math.cos(u * math.pi * 0.42)
            else:
                u = (t - 0.72) / 0.28
                w = rx * math.cos(0.42 * math.pi) * ((1.0 - u) ** 1.35)
            y = dbase_y - t * ry
            pts_l.append((dcx - w, y))
            pts_r.append((dcx + w, y))
        poly(pts_l + list(reversed(pts_r)), fill=col_main, outline=col_sh, ow=max(1, scale // 2))
        # Left moonlight / warm highlight crescent
        hi_pts_l, hi_pts_r = [], []
        for i in range(n + 1):
            t = i / n
            y = dbase_y - t * ry
            xl, _ = pts_l[i]
            xr, _ = pts_r[i]
            w_half = (xr - xl) * 0.5
            hi_pts_l.append((dcx - w_half * 0.78, y))
            hi_pts_r.append((dcx - w_half * 0.12, y))
        poly(hi_pts_l + list(reversed(hi_pts_r)), fill=col_hi)
        # Right shadow band
        sh_l, sh_r = [], []
        for i in range(n + 1):
            t = i / n
            y = dbase_y - t * ry
            xl, _ = pts_l[i]
            xr, _ = pts_r[i]
            w_half = (xr - xl) * 0.5
            sh_l.append((dcx + w_half * 0.32, y))
            sh_r.append((dcx + w_half * 0.96, y))
        poly(sh_l + list(reversed(sh_r)), fill=col_sh)
        # Golden kalasha finial spire
        top_y = dbase_y - ry
        d.line([(dcx, top_y + 2), (dcx, top_y - finial_h)], fill=gold, width=max(2, scale))
        for k in (0.28, 0.58):
            ell(dcx, top_y - finial_h * k, max(2, rx * 0.13), max(2, rx * 0.10), gold)

    def pointed_arch(acx, abot_y, hw, ah, fill=arch_dark, inner_glow=None):
        pts = [(acx - hw, abot_y), (acx - hw, abot_y - ah * 0.56)]
        for i in range(1, 13):
            u = i / 12.0
            x = acx - hw * (1.0 - u)
            y = abot_y - ah * (0.56 + 0.44 * math.sin(u * math.pi * 0.5) ** 0.75)
            pts.append((x, y))
        for i in range(1, 13):
            u = i / 12.0
            x = acx + hw * u
            y = abot_y - ah * (0.56 + 0.44 * math.cos(u * math.pi * 0.5) ** 0.75)
            pts.append((x, y))
        pts.append((acx + hw, abot_y))
        poly(pts, fill=fill)
        if inner_glow is not None:
            ig_hw, ig_ah = hw * 0.56, ah * 0.58
            gpts = [(acx - ig_hw, abot_y), (acx - ig_hw, abot_y - ig_ah * 0.56)]
            for i in range(1, 9):
                u = i / 8.0
                gpts.append((acx - ig_hw * (1.0 - u), abot_y - ig_ah * (0.56 + 0.44 * math.sin(u * math.pi * 0.5) ** 0.75)))
            for i in range(1, 9):
                u = i / 8.0
                gpts.append((acx + ig_hw * u, abot_y - ig_ah * (0.56 + 0.44 * math.cos(u * math.pi * 0.5) ** 0.75)))
            gpts.append((acx + ig_hw, abot_y))
            poly(gpts, fill=inner_glow)

    def minaret(mcx, mbase_y, mh, bw, tw_top):
        """Draw a slender tapering Taj Mahal minaret with 3 balconies and domed chhatri."""
        poly([
            (mcx - bw, mbase_y),
            (mcx - tw_top, mbase_y - mh),
            (mcx + tw_top, mbase_y - mh),
            (mcx + bw, mbase_y),
        ], fill=marble, outline=marble_sh, ow=max(1, scale // 2))
        # Left bright edge
        poly([
            (mcx - bw, mbase_y),
            (mcx - tw_top, mbase_y - mh),
            (mcx - tw_top * 0.15, mbase_y - mh),
            (mcx - bw * 0.15, mbase_y),
        ], fill=marble_hi)
        # Right cool shadow
        poly([
            (mcx + tw_top * 0.25, mbase_y - mh),
            (mcx + bw * 0.25, mbase_y),
            (mcx + bw, mbase_y),
            (mcx + tw_top, mbase_y - mh),
        ], fill=marble_sh)
        # Three projecting balconies
        for bf in (0.30, 0.60, 0.90):
            by = mbase_y - mh * bf
            bw_b = (bw + (tw_top - bw) * bf) * 1.48
            rect(mcx - bw_b, by - scale * 0.7, mcx + bw_b, by + scale * 0.7, marble_dp, marble_hi, max(1, scale // 3))
        # Top chhatri lantern + dome
        top_y = mbase_y - mh
        rect(mcx - tw_top * 0.85, top_y - scale * 2.2, mcx + tw_top * 0.85, top_y, arch_warm)
        rect(mcx - tw_top * 1.15, top_y - scale * 2.5, mcx + tw_top * 1.15, top_y - scale * 1.9, marble_hi)
        onion_dome(mcx, top_y - scale * 2.4, tw_top * 1.25, scale * 3.8, scale * 2.2)

    # ── 1. Flanking silhouetted cypress trees & distant garden wall ─────────
    for side in (-1, 1):
        for dx_f, th_f, tw_f in ((0.44, 15, 3.2), (0.38, 12, 2.8), (0.32, 10, 2.4), (0.27, 8, 2.1)):
            tx = cx + side * tw * dx_f
            poly([
                (tx - tw_f * scale, base_y),
                (tx - tw_f * 0.75 * scale, base_y - th_f * 0.55 * scale),
                (tx, base_y - th_f * scale),
                (tx + tw_f * 0.75 * scale, base_y - th_f * 0.55 * scale),
                (tx + tw_f * scale, base_y),
            ], fill=tree_col, outline=tree_rim, ow=max(1, scale // 3))

    # ── 2. Elevated Marble Plinth Terrace ───────────────────────────────────
    pl_w = tw * 0.36
    rect(cx - pl_w, plinth_top, cx + pl_w, base_y, marble_sh, marble_hi, max(1, scale // 2))
    rect(cx - pl_w, plinth_top, cx + pl_w, plinth_top + 1.4 * scale, marble_hi)
    # Recessed plinth arches
    for ax in np.linspace(cx - pl_w + 5 * scale, cx + pl_w - 5 * scale, 13):
        pointed_arch(ax, base_y - 0.5 * scale, 1.5 * scale, 3.8 * scale, fill=marble_dp)

    # ── 3. Four Iconic Minarets (outer pair taller, inner pair slightly recessed) ─
    minaret(cx - tw * 0.335, plinth_top, 31.5 * scale, 2.1 * scale, 1.25 * scale)
    minaret(cx + tw * 0.335, plinth_top, 31.5 * scale, 2.1 * scale, 1.25 * scale)
    minaret(cx - tw * 0.255, plinth_top, 25.0 * scale, 1.65 * scale, 1.0 * scale)
    minaret(cx + tw * 0.255, plinth_top, 25.0 * scale, 1.65 * scale, 1.0 * scale)

    # ── 4. Main Mausoleum Facade ────────────────────────────────────────────
    b_hw = tw * 0.175
    b_h = 19.0 * scale
    b_top = plinth_top - b_h
    rect(cx - b_hw, b_top, cx + b_hw, plinth_top, marble, marble_sh, max(1, scale // 2))
    # Subtle side chamfers shaded darker for crisp 3D depth
    rect(cx - b_hw, b_top, cx - b_hw * 0.72, plinth_top, marble_hi)
    rect(cx + b_hw * 0.72, b_top, cx + b_hw, plinth_top, marble_sh)
    # Delicate corner spires (guldastas) flanking facade
    for sx in (cx - b_hw, cx - b_hw * 0.42, cx + b_hw * 0.42, cx + b_hw):
        rect(sx - 0.55 * scale, b_top - 4.2 * scale, sx + 0.55 * scale, plinth_top, marble_hi)
        ell(sx, b_top - 4.6 * scale, 0.75 * scale, 0.9 * scale, gold)

    # Central raised Pishtaq (grand rectangular frame around central arch)
    p_hw = tw * 0.072
    p_top = b_top - 4.0 * scale
    rect(cx - p_hw, p_top, cx + p_hw, plinth_top, marble_hi, marble_sh, max(1, scale // 2))
    pointed_arch(cx, plinth_top, p_hw * 0.74, (plinth_top - p_top) * 0.80, fill=arch_dark, inner_glow=arch_warm)

    # Flanking two-story arched niches (left & right wings)
    for side in (-1, 1):
        for nx_f in (0.106, 0.148):
            nx = cx + side * tw * nx_f
            pointed_arch(nx, plinth_top, tw * 0.017, 7.6 * scale, fill=arch_dark, inner_glow=arch_amber)
            pointed_arch(nx, plinth_top - 9.4 * scale, tw * 0.017, 7.0 * scale, fill=arch_dark, inner_glow=arch_amber)

    # ── 5. Roofline Chhatris (flanking domed pavilions) ─────────────────────
    for side in (-1, 1):
        ch_x = cx + side * tw * 0.112
        ch_base = b_top
        rect(ch_x - 3.6 * scale, ch_base - 3.6 * scale, ch_x + 3.6 * scale, ch_base, marble_dp)
        # Pillars creating warm backlit glow inside chhatri
        for px_o in (-3.0, -1.0, 1.0, 3.0):
            rect(ch_x + (px_o - 0.35) * scale, ch_base - 3.6 * scale, ch_x + (px_o + 0.35) * scale, ch_base, marble_hi)
        rect(ch_x - 4.1 * scale, ch_base - 4.1 * scale, ch_x + 4.1 * scale, ch_base - 3.4 * scale, marble_hi)
        onion_dome(ch_x, ch_base - 4.0 * scale, 3.9 * scale, 5.2 * scale, 2.6 * scale)

    # ── 6. Grand Central Drum & Onion Dome ──────────────────────────────────
    drum_hw = tw * 0.072
    drum_h = 5.6 * scale
    rect(cx - drum_hw, b_top - drum_h, cx + drum_hw, b_top, marble, marble_sh, max(1, scale // 2))
    rect(cx - drum_hw, b_top - drum_h, cx - drum_hw * 0.25, b_top, marble_hi)
    rect(cx + drum_hw * 0.35, b_top - drum_h, cx + drum_hw, b_top, marble_sh)
    onion_dome(cx, b_top - drum_h, tw * 0.088, 17.5 * scale, 6.2 * scale)

    # Downsample cleanly to ASCII grid (ROWS, COLS, 3)
    return np.asarray(img.resize((COLS, ROWS), Image.Resampling.BOX), dtype=np.float32)


class FireworkShow:
    """Deterministic, seamless 16-second golden-white ASCII fireworks over the Taj Mahal."""

    def __init__(self, seed=2026):
        self.masks = build_glyph_masks()
        self.rng = np.random.default_rng(seed)

        # Static Taj Mahal layer (sky is pure starry midnight black)
        self.taj_rgb = paint_taj_mahal(scale=4)
        self.taj_lum = (0.299 * self.taj_rgb[:, :, 0] + 0.587 * self.taj_rgb[:, :, 1] + 0.114 * self.taj_rgb[:, :, 2]) / 255.0
        self.taj_mask = self.taj_lum > 0.05

        # Subtle background twinkling stars
        n_stars = 160
        self.star_r = self.rng.integers(2, WATER_ROW - 6, n_stars)
        self.star_c = self.rng.integers(2, COLS - 2, n_stars)
        self.star_freq = self.rng.choice([2.0, 3.0, 4.0], n_stars)
        self.star_ph = self.rng.uniform(0.0, math.tau, n_stars)

        # Vivid multi-color festival firework palettes: (core_white, mid_color, tail_color)
        rainbow_gold_pals = [
            (np.array([255, 250, 226], np.float32), np.array([255, 206, 86], np.float32), np.array([255, 118, 36], np.float32)),   # gold -> saffron
            (np.array([255, 240, 250], np.float32), np.array([255, 78, 178], np.float32), np.array([186, 52, 255], np.float32)),   # pink -> violet
            (np.array([236, 255, 255], np.float32), np.array([62, 222, 255], np.float32), np.array([58, 118, 255], np.float32)),   # cyan -> sapphire
            (np.array([240, 255, 242], np.float32), np.array([78, 255, 152], np.float32), np.array([32, 188, 128], np.float32)),   # mint -> emerald
        ]
        cyan_pal = [
            (np.array([245, 255, 255], np.float32), np.array([68, 232, 255], np.float32), np.array([56, 128, 255], np.float32)),
            (np.array([255, 252, 240], np.float32), np.array([148, 212, 255], np.float32), np.array([98, 92, 255], np.float32)),
        ]
        magenta_pal = [
            (np.array([255, 240, 248], np.float32), np.array([255, 68, 168], np.float32), np.array([178, 42, 245], np.float32)),
            (np.array([255, 248, 220], np.float32), np.array([255, 148, 220], np.float32), np.array([224, 52, 132], np.float32)),
        ]
        emerald_pal = [
            (np.array([242, 255, 244], np.float32), np.array([68, 255, 148], np.float32), np.array([28, 182, 98], np.float32)),
            (np.array([255, 255, 225], np.float32), np.array([178, 255, 76], np.float32), np.array([255, 186, 48], np.float32)),
        ]
        ruby_gold_pal = [
            (np.array([255, 242, 238], np.float32), np.array([255, 64, 78], np.float32), np.array([255, 142, 36], np.float32)),
            (np.array([255, 250, 220], np.float32), np.array([255, 208, 76], np.float32), np.array([235, 86, 48], np.float32)),
        ]

        # 6 rich overlapping multicolor bursts across the 16-second seamless loop
        self.bursts = [
            self._make_burst(1.6, 1.0, COLS * 0.50, 44.0, 520, 1.18, rainbow_gold_pals, sub_bursts=28),
            self._make_burst(4.6, 0.9, COLS * 0.24, 42.0, 270, 0.78, cyan_pal, sub_bursts=14),
            self._make_burst(6.4, 0.9, COLS * 0.76, 40.0, 275, 0.80, magenta_pal, sub_bursts=14),
            self._make_burst(8.4, 0.9, COLS * 0.34, 38.0, 260, 0.76, emerald_pal, sub_bursts=12),
            self._make_burst(10.2, 0.9, COLS * 0.66, 39.0, 270, 0.78, ruby_gold_pal, sub_bursts=12),
            self._make_burst(12.2, 1.0, COLS * 0.50, 45.0, 440, 1.06, rainbow_gold_pals, sub_bursts=24),
        ]

    def _make_burst(self, t_boom, launch_dur, bx, by, n_streaks, r_scale, pals, sub_bursts=10):
        g = self.rng
        az = g.uniform(0.0, math.tau, n_streaks).astype(np.float32)
        el = np.arccos(g.uniform(-0.98, 0.98, n_streaks)).astype(np.float32)
        speed = (g.uniform(16.0, 40.0, n_streaks) * r_scale).astype(np.float32)
        vx = np.sin(el) * np.cos(az) * speed * 1.48   # compensate CELL_H / CELL_W = 2 aspect
        vy = np.cos(el) * speed * 0.74
        life = g.uniform(4.2, 7.2, n_streaks).astype(np.float32)
        drag = g.uniform(0.55, 0.85, n_streaks).astype(np.float32)
        twk_ph = g.uniform(0.0, math.tau, n_streaks).astype(np.float32)
        # Assign each streak a vibrant palette (creates stunning multicolor rings/peonies!)
        pal_idx = g.integers(0, len(pals), n_streaks)
        c0 = np.array([pals[i][0] for i in pal_idx], dtype=np.float32)
        c1 = np.array([pals[i][1] for i in pal_idx], dtype=np.float32)
        c2 = np.array([pals[i][2] for i in pal_idx], dtype=np.float32)

        # Twinkling bright white star crackles nested inside the crown
        sb_az = g.uniform(0.0, math.tau, sub_bursts)
        sb_r = g.uniform(4.0, 32.0, sub_bursts) * r_scale
        sb_x = bx + np.cos(sb_az) * sb_r * 1.45
        sb_y = by + np.sin(sb_az) * sb_r * 0.70
        sb_t = t_boom + g.uniform(0.35, 1.85, sub_bursts)
        sb_ph = g.uniform(0.0, math.tau, sub_bursts)
        sb_col = [pals[int(i)][1] for i in g.integers(0, len(pals), sub_bursts)]
        return dict(
            t_boom=t_boom, launch_dur=launch_dur, bx=bx, by=by,
            vx=vx, vy=vy, life=life, drag=drag, twk_ph=twk_ph,
            c0=c0, c1=c1, c2=c2, flash_col=pals[0][1],
            sb_x=sb_x, sb_y=sb_y, sb_t=sb_t, sb_ph=sb_ph, sb_col=sb_col,
        )

    def _put(self, col, lum, codes, r, c, ch, rgb, strength=1.0):
        if 0 <= r < WATER_ROW and 0 <= c < COLS:
            l_val = strength * (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
            if l_val >= lum[r, c] * 0.68:
                col[r, c] = np.clip(col[r, c] * 0.30 + rgb * strength, 0.0, 255.0)
                lum[r, c] = max(lum[r, c], l_val)
                codes[r, c] = ch

    def render_frame(self, t):
        phase = math.tau * t / DURATION
        col = np.zeros((ROWS, COLS, 3), dtype=np.float32)
        lum = np.zeros((ROWS, COLS), dtype=np.float32)
        codes = np.full((ROWS, COLS), ord(" "), dtype=np.uint8)

        # ── 1. Starry midnight sky ──────────────────────────────────────────
        for sr, sc, sf, sp in zip(self.star_r, self.star_c, self.star_freq, self.star_ph):
            if self.taj_mask[sr, sc]:
                continue
            tw = 0.25 + 0.75 * max(0.0, math.sin(phase * sf + sp))
            if tw > 0.38:
                self._put(col, lum, codes, sr, sc, ord("+") if tw > 0.86 else ord("."),
                          np.array([215.0, 222.0, 255.0], np.float32), strength=0.45 * tw)

        # ── 2. Composite illuminated Taj Mahal ──────────────────────────────
        col[:WATER_ROW] = np.where(self.taj_mask[:WATER_ROW, :, None], self.taj_rgb[:WATER_ROW], col[:WATER_ROW])
        lum[:WATER_ROW] = np.where(self.taj_mask[:WATER_ROW], self.taj_lum[:WATER_ROW], lum[:WATER_ROW])
        t_idx = np.clip(np.rint(np.power(np.clip(self.taj_lum[:WATER_ROW], 0.0, 1.0), 0.78) * (len(RAMP) - 1)), 0, len(RAMP) - 1).astype(np.intp)
        codes[:WATER_ROW] = np.where(self.taj_mask[:WATER_ROW], RAMP_ARR[t_idx], codes[:WATER_ROW])

        # ── 3. Golden-White ASCII Fireworks (Launch + Brocade Crown + Falling Willow) ─
        gravity = 8.4
        sky_glow = np.zeros((WATER_ROW, COLS, 3), dtype=np.float32)

        for b in self.bursts:
            dt = (t - b["t_boom"]) % DURATION
            # Launch rocket ascending straight up from behind the Taj Mahal!
            launch_dt = (t - (b["t_boom"] - b["launch_dur"])) % DURATION
            if 0.0 <= launch_dt < b["launch_dur"]:
                u = launch_dt / b["launch_dur"]
                e = 1.0 - (1.0 - u) ** 2.2
                ry = (WATER_ROW - 24.0) + (b["by"] - (WATER_ROW - 24.0)) * e
                rx = b["bx"]
                for s in range(9):
                    sy = int(ry + s)
                    fade = (1.0 - s / 9.0)
                    ch = ord("|") if s < 4 else ord(":")
                    self._put(col, lum, codes, sy, int(rx), ch, b["flash_col"], strength=1.15 * fade)

            if dt > 8.2:
                continue

            # Expanding & falling multicolor willow spark streaks
            alive = dt < b["life"]
            if alive.any():
                vx = b["vx"][alive]
                vy = b["vy"][alive]
                drag = b["drag"][alive]
                life = b["life"][alive]
                twk = b["twk_ph"][alive]
                c0_a = b["c0"][alive]
                c1_a = b["c1"][alive]
                c2_a = b["c2"][alive]
                # Soft air-drag expansion + gravity droop
                tau = (1.0 - np.exp(-drag * dt)) / drag
                fade_all = np.clip(1.0 - dt / life, 0.0, 1.0) ** 0.95

                # Draw falling spark head + luminous multicolor trailing tail
                tail_steps = 11 if dt > 1.2 else 7
                for step in range(tail_steps):
                    dt_s = max(0.0, dt - step * 0.13)
                    tau_s = (1.0 - np.exp(-drag * dt_s)) / drag
                    sx = b["bx"] + vx * tau_s
                    sy = b["by"] + vy * tau_s + 0.5 * gravity * (dt_s ** 1.62)
                    sfade = fade_all * ((1.0 - step / tail_steps) ** 1.10)
                    if step == 0:
                        ch_s = ord("*")
                        tint_arr = c0_a
                    elif step <= 3:
                        ch_s = ord("!") if dt > 2.2 else ord("+")
                        tint_arr = c1_a
                    else:
                        ch_s = ord("|") if dt > 2.6 else ord(":")
                        tint_arr = c2_a

                    ir = np.rint(sy).astype(int)
                    ic = np.rint(sx).astype(int)
                    valid = (ir >= 0) & (ir < WATER_ROW) & (ic >= 0) & (ic < COLS) & (sfade > 0.07)
                    for rr, cc, ff, tp, tint in zip(ir[valid], ic[valid], sfade[valid], twk[valid], tint_arr[valid]):
                        boost = 1.38 if step == 0 else 1.15
                        if step == 0 and math.sin(phase * 14.0 + tp) > 0.45:
                            boost = 1.65
                            ch_use = ord("@")
                        else:
                            ch_use = ch_s
                        self._put(col, lum, codes, int(rr), int(cc), ch_use, tint, strength=float(ff) * boost)

            # Nested bright sparkling color + white star crackle flashes!
            c_white = np.array([255, 255, 255], np.float32)
            for sbx, sby, sbt, sbp, sbc in zip(b["sb_x"], b["sb_y"], b["sb_t"], b["sb_ph"], b["sb_col"]):
                sdt = (t - sbt) % DURATION
                if 0.0 <= sdt < 1.85:
                    sf = (1.0 - sdt / 1.85) ** 1.15
                    ir, ic = int(round(sby)), int(round(sbx))
                    self._put(col, lum, codes, ir, ic, ord("@"), c_white, strength=1.55 * sf)
                    for dr, dc, ch_r in ((-1, 0, ord("|")), (1, 0, ord("|")), (0, -1, ord("-")), (0, 1, ord("-")),
                                         (-2, 0, ord(":")), (2, 0, ord(":")), (0, -2, ord(".")), (0, 2, ord("."))):
                        self._put(col, lum, codes, ir + dr, ic + dc, ch_r, sbc, strength=1.22 * sf)

            # Soft atmospheric color sky flash right at detonation
            if dt < 1.4:
                flash = (1.0 - dt / 1.4) ** 2.2 * 0.28
                by_i, bx_i = int(b["by"]), int(b["bx"])
                r0, r1 = max(0, by_i - 22), min(WATER_ROW, by_i + 22)
                c0, c1 = max(0, bx_i - 38), min(COLS, bx_i + 38)
                sky_glow[r0:r1, c0:c1] += b["flash_col"] * flash

        # Apply subtle golden flash onto Taj Mahal marble so fireworks light up the monument!
        taj_lit = sky_glow.mean(axis=(0, 1))
        col[:WATER_ROW] = np.where(
            self.taj_mask[:WATER_ROW, :, None],
            np.clip(col[:WATER_ROW] + taj_lit * 1.45, 0.0, 255.0),
            col[:WATER_ROW],
        )

        # ── 4. Dark shimmering water pool reflecting Taj Mahal + Fireworks ──
        water_rows = ROWS - WATER_ROW
        for wr in range(water_rows):
            dst_r = WATER_ROW + wr
            # Mirror sky & Taj Mahal vertically (compressed slightly for perspective)
            src_r = int(np.clip(WATER_ROW - 1 - wr * 3.2, 0, WATER_ROW - 1))
            # Gentle horizontal water ripple shift
            sh = int(round(math.sin(wr * 0.85 + phase * 6.0) * (1.0 if wr > 4 else 0.0)))
            wave_k = 0.62 + 0.38 * math.sin(wr * 1.35 + phase * 5.0)
            fade = (1.0 - 0.55 * (wr / max(water_rows - 1, 1))) * wave_k
            src_slice = np.roll(col[src_r], sh, axis=0)
            src_lum = np.roll(lum[src_r], sh, axis=0)
            col[dst_r] = np.clip(src_slice * fade * 0.98, 0.0, 255.0)
            lum[dst_r] = src_lum * fade * 0.88
            # Water reflection characters (=, -, :, .)
            for cc in range(COLS):
                lv = lum[dst_r, cc]
                if lv > 0.58:
                    codes[dst_r, cc] = ord("=")
                elif lv > 0.30:
                    codes[dst_r, cc] = ord("-")
                elif lv > 0.14:
                    codes[dst_r, cc] = ord(":")
                elif lv > 0.06:
                    codes[dst_r, cc] = ord(".")
                else:
                    codes[dst_r, cc] = ord(" ")

        # Subtle shoreline highlight line where Taj plinth meets the reflecting pool
        for cc in range(COLS):
            if self.taj_mask[WATER_ROW - 1, cc]:
                codes[WATER_ROW, cc] = ord("=")
                col[WATER_ROW, cc] = np.clip(col[WATER_ROW, cc] + np.array([110.0, 96.0, 74.0]), 0.0, 255.0)

        # ── 5. Bottom-right watermark "@ukk1019-yhat" ────────────────────────
        tag = b"@ukk1019-yhat"
        wr_i, wc0 = ROWS - 2, COLS - len(tag) - 3
        codes[wr_i, wc0:wc0 + len(tag)] = list(tag)
        col[wr_i, wc0:wc0 + len(tag)] = (255, 226, 172)

        ink_u8 = np.clip(col, 0.0, 255.0).astype(np.uint8)
        return draw_ascii_glow(codes, ink_u8, self.masks)


def run_live(show):
    import pygame

    pygame.init()
    win_h = min(960, max(720, pygame.display.Info().current_h - 110))
    win_w = int(round(win_h * (WIDTH / HEIGHT)))
    screen = pygame.display.set_mode((win_w, win_h))
    pygame.display.set_caption("Taj Mahal Fireworks — ASCII  |  Space: Restart · Esc: Quit")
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
        t = (t + dt) % DURATION
        frame = show.render_frame(t)
        surf = pygame.image.frombuffer(frame.tobytes(), (WIDTH, HEIGHT), "RGB")
        screen.blit(pygame.transform.smoothscale(surf, (win_w, win_h)), (0, 0))
        pygame.display.set_caption(f"Taj Mahal Fireworks — {clock.get_fps():.0f} FPS  |  Space: Restart · Esc: Quit")
        pygame.display.flip()
    pygame.quit()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", type=float, default=None, help="save a single preview PNG at this second (0..16)")
    ap.add_argument("--snap", type=str, default=None, help="comma-separated timestamps to save in --out dir")
    ap.add_argument("--out", type=Path, default=None, help="output path (.png with --at, dir with --snap, .mp4 otherwise)")
    ap.add_argument("--fps", type=int, default=FPS, help="frame rate for video export (default: 60)")
    args = ap.parse_args()

    show = FireworkShow()
    if args.snap is not None:
        out_dir = args.out or Path(".")
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in args.snap.split(","):
            t = float(s.strip()) % DURATION
            p = out_dir / f"taj_{t:05.2f}s.png"
            Image.fromarray(show.render_frame(t)).save(p)
            print(f"saved {p}")
        return
    if args.at is not None:
        out_path = args.out or Path("taj_preview.png")
        Image.fromarray(show.render_frame(args.at % DURATION)).save(out_path)
        print(f"saved {out_path}")
        return
    if args.out is None:
        run_live(show)
        return

    out_path = args.out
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
            frame = show.render_frame(i / args.fps)
            proc.stdin.write(frame.tobytes())
            if i % args.fps == 0:
                print(f"\r{i / args.fps:5.1f}/{DURATION:.1f} s", end="", flush=True)
    if proc.returncode:
        raise SystemExit("ffmpeg failed")
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
