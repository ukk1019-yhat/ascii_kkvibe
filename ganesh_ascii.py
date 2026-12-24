#!/usr/bin/env python3
# Copyright (c) 2026 ukk1019-yhat
# All rights reserved.
"""
LORD GANESH — Multilingual Word-Mosaic Zoom Reel
A 15-second vertical 9:16 (1080x1920, 60 fps) seamless kinetic typography video.

Starts zoomed deep into glowing "Ganesh" surrounded by 18+ languages and scripts,
slowly zooms out to reveal Lord Ganesha formed completely out of thousands of
sacred words bathed in white divine light, sweeps a glowing color spotlight over
the crown, eyes, trunk, and lotus seat, then zooms back in seamlessly.

Runs on Windows using built-in system fonts (no extra font downloads required).

Examples:
    python ganesh_ascii.py                        # interactive cursor zoom & pan window!
    python ganesh_ascii.py --at 8.5 --out preview.png
    python ganesh_ascii.py --out ganesh_reel.mp4
"""
import argparse
import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter

# Final vertical 9:16 reel dimensions
W, H = 1080, 1920
STAGE_H = 1310            # Top word-mosaic stage (1080x1310)
CAP_H = 92                # Middle hook caption strip
CODE_Y = STAGE_H + CAP_H  # Bottom live typing code editor panel
CODE_H = H - CODE_Y
DURATION = 15.0
FPS = 60

# Internal super-res mosaic texture (crisp even during deep zoom!)
MOS_W, MOS_H = 2160, 2620

FONTS_DIR = Path(r"C:\Windows\Fonts")


def find_font(*names):
    for n in names:
        p = FONTS_DIR / n
        if p.exists():
            return str(p)
    return str(FONTS_DIR / "arial.ttf")


def load_font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


# Multilingual "Ganesh" entries: (text, font_key)
# All fonts verified present on Windows (Nirmala.ttc covers all Indic scripts!)
WORDS_MULTI = [
    ("Ganesh", "latin"),
    ("गणेश", "indic"),        # Hindi / Sanskrit / Marathi
    ("గణేష్", "indic"),       # Telugu
    ("கணேஷ்", "indic"),       # Tamil
    ("ಗಣೇಶ", "indic"),        # Kannada
    ("ഗണേശ്", "indic"),       # Malayalam
    ("গণেশ", "indic"),        # Bengali
    ("ગણેશ", "indic"),        # Gujarati
    ("ਗਣੇਸ਼", "indic"),       # Punjabi (Gurmukhi)
    ("ଗଣେଶ", "indic"),        # Odia
    ("Ganesha", "latin"),
    ("ガネーシャ", "jp"),     # Japanese
    ("가네샤", "kr"),         # Korean
    ("象头神", "cn"),         # Chinese
    ("Ганеша", "latin"),      # Russian / Cyrillic
    ("Γκανέσα", "latin"),     # Greek
    ("Om", "latin"),
    ("Bappa", "latin"),
    ("Vinayaka", "latin"),
    ("Gajanana", "latin"),
    ("Ekadanta", "latin"),
    ("Lambodara", "latin"),
    ("Vighnaharta", "latin"),
]

# Lines typed in the bottom live code panel (text, token_color_rgb)
CODE_LINES = [
    ("# Ganesh in 18+ languages — formed with love & light", (126, 134, 158)),
    ("words = ganesh_in_all_languages()", (235, 224, 198)),
    ("camera.zoom_out(from_word='Ganesh', to='portrait')", (255, 196, 98)),
    ("mosaic.reveal(LordGanesh, light='white_aura')", (132, 224, 255)),
    ("spotlight.visit('CROWN', 'EYES', 'TRUNK', 'LOTUS')", (255, 134, 186)),
    ("banner.glow('Lord Ganesh', color='gold_white')", (255, 226, 138)),
    ("camera.zoom_in(to_word='Ganesh')  # seamless loop", (142, 232, 168)),
]


def ease_in_out(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3.0 - 2.0 * x)


def ease_out_cubic(x):
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def paint_ganesha_target(tw=MOS_W, th=MOS_H):
    """Paint high-resolution devotional Lord Ganesha artwork with radiant white divine aura."""
    img = Image.new("RGB", (tw, th), (0, 0, 0))
    d = ImageDraw.Draw(img)

    cx = tw * 0.50
    head_cy = th * 0.375
    body_cy = th * 0.605

    def ell(x, y, rx, ry, fill, outline=None, ow=2):
        d.ellipse([x - rx, y - ry, x + rx, y + ry], fill=fill, outline=outline, width=ow)

    def poly(pts, fill, outline=None, ow=2):
        d.polygon(pts, fill=fill, outline=outline, width=ow)

    def line(pts, fill, width=6):
        d.line(pts, fill=fill, width=width, joint="curve")

    ivory = (255, 234, 206)
    ivory_hi = (255, 252, 244)
    ivory_sh = (218, 170, 128)
    ear_inner = (242, 162, 146)
    gold = (255, 212, 86)
    gold_hi = (255, 246, 188)
    gold_dp = (196, 124, 28)
    saffron = (255, 134, 30)
    saffron_hi = (255, 186, 78)
    saffron_dp = (178, 56, 16)
    vermilion = (255, 38, 38)
    lotus_pink = (255, 114, 174)
    lotus_hi = (255, 224, 240)
    lotus_dp = (176, 44, 108)
    white_glow = (255, 255, 255)
    ruby = (245, 48, 86)
    teal_gem = (102, 236, 255)

    # ── 1. LOTUS THRONE (Padma) ─────────────────────────────────────────────
    lotus_y = th * 0.772
    d.rounded_rectangle(
        [cx - tw * 0.27, lotus_y + th * 0.036, cx + tw * 0.27, lotus_y + th * 0.060],
        radius=16, fill=gold_dp, outline=gold_hi, width=6,
    )
    d.rounded_rectangle(
        [cx - tw * 0.31, lotus_y + th * 0.058, cx + tw * 0.31, lotus_y + th * 0.075],
        radius=16, fill=gold, outline=white_glow, width=4,
    )
    for i in range(-5, 6):
        t = i / 5.0
        px = cx + t * tw * 0.29
        py = lotus_y + abs(t) * th * 0.014
        ang = t * 0.76
        ca, sa = math.cos(ang), math.sin(ang)
        pw = tw * (0.044 - 0.008 * abs(t))
        ph = th * (0.052 - 0.006 * abs(t))
        pts = [
            (px, py + ph * 0.45),
            (px - ca * pw - sa * ph * 0.1, py + ph * 0.05 - sa * pw),
            (px + sa * ph * 0.75, py - ca * ph * 0.65),
            (px + ca * pw - sa * ph * 0.1, py + ph * 0.05 + sa * pw),
        ]
        poly(pts, fill=lotus_pink if i % 2 == 0 else lotus_dp, outline=lotus_hi, ow=4)
    for i in range(-3, 4):
        t = i / 3.0
        px = cx + t * tw * 0.18
        py = lotus_y + th * 0.008
        pw, ph = tw * 0.038, th * 0.040
        poly([
            (px, py + ph * 0.55),
            (px - pw * 0.85, py + ph * 0.05),
            (px, py - ph * 0.75),
            (px + pw * 0.85, py + ph * 0.05),
        ], fill=lotus_hi, outline=white_glow, ow=4)

    # ── 2. BACK ARMS ────────────────────────────────────────────────────────
    for side in (-1, 1):
        poly([
            (cx + side * tw * 0.145, body_cy - th * 0.095),
            (cx + side * tw * 0.275, body_cy - th * 0.125),
            (cx + side * tw * 0.315, body_cy - th * 0.205),
            (cx + side * tw * 0.258, body_cy - th * 0.228),
            (cx + side * tw * 0.222, body_cy - th * 0.158),
            (cx + side * tw * 0.122, body_cy - th * 0.132),
        ], fill=ivory, outline=gold, ow=5)
        ell(cx + side * tw * 0.232, body_cy - th * 0.132, tw * 0.025, th * 0.015, gold, gold_hi, 4)
        ell(cx + side * tw * 0.288, body_cy - th * 0.205, tw * 0.022, th * 0.012, gold, gold_hi, 4)
        hx, hy = cx + side * tw * 0.292, body_cy - th * 0.240
        ell(hx, hy, tw * 0.026, th * 0.022, ivory_hi, gold, 4)
        if side == -1:
            ell(hx, hy - th * 0.028, tw * 0.024, th * 0.026, lotus_pink, white_glow, 4)
            ell(hx, hy - th * 0.034, tw * 0.012, th * 0.014, white_glow)
        else:
            ell(hx, hy - th * 0.028, tw * 0.026, th * 0.022, gold, white_glow, 4)
            ell(hx, hy - th * 0.028, tw * 0.013, th * 0.011, white_glow)

    # ── 3. SAFFRON DHOTI & SEATED LEGS ──────────────────────────────────────
    ell(cx - tw * 0.145, body_cy + th * 0.112, tw * 0.126, th * 0.060, saffron, saffron_hi, 5)
    ell(cx + tw * 0.145, body_cy + th * 0.112, tw * 0.126, th * 0.060, saffron, saffron_hi, 5)
    ell(cx, body_cy + th * 0.116, tw * 0.168, th * 0.068, saffron_dp, gold, 6)
    ell(cx, body_cy + th * 0.112, tw * 0.138, th * 0.052, saffron, saffron_hi, 4)
    for k in (-3, -1.5, 0, 1.5, 3):
        line([(cx + k * tw * 0.026, body_cy + th * 0.062), (cx + k * tw * 0.042, body_cy + th * 0.160)],
             gold_hi if k == 0 else saffron_hi, width=10)
    ell(cx - tw * 0.080, body_cy + th * 0.155, tw * 0.030, th * 0.014, ivory_hi, gold, 4)
    ell(cx + tw * 0.080, body_cy + th * 0.155, tw * 0.030, th * 0.014, ivory_hi, gold, 4)

    # ── 4. TORSO & LAMBODARA BELLY ──────────────────────────────────────────
    ell(cx, body_cy + th * 0.020, tw * 0.152, th * 0.106, ivory_sh, gold, 5)
    ell(cx, body_cy + th * 0.014, tw * 0.140, th * 0.098, ivory)
    ell(cx, body_cy + th * 0.006, tw * 0.095, th * 0.068, ivory_hi)
    ell(cx, body_cy - th * 0.082, tw * 0.160, th * 0.060, ivory, gold, 5)
    ell(cx, body_cy + th * 0.080, tw * 0.148, th * 0.024, gold, gold_hi, 5)
    ell(cx, body_cy + th * 0.080, tw * 0.024, th * 0.015, ruby, white_glow, 4)
    line([
        (cx - tw * 0.095, body_cy - th * 0.122),
        (cx - tw * 0.026, body_cy - th * 0.034),
        (cx + tw * 0.072, body_cy + th * 0.048),
        (cx + tw * 0.118, body_cy + th * 0.076),
    ], white_glow, width=14)
    for ny, nrx, nry, col, gem in (
        (body_cy - th * 0.096, tw * 0.098, th * 0.030, gold_hi, white_glow),
        (body_cy - th * 0.066, tw * 0.120, th * 0.045, gold, ruby),
        (body_cy - th * 0.030, tw * 0.134, th * 0.062, saffron_hi, lotus_hi),
    ):
        d.arc([cx - nrx, ny - nry, cx + nrx, ny + nry], start=10, end=170, fill=col, width=14)
        ell(cx, ny + nry * 0.96, tw * 0.020, th * 0.012, gem, gold_hi, 4)

    # ── 5. FRONT ARMS ───────────────────────────────────────────────────────
    ell(cx - tw * 0.180, body_cy - th * 0.016, tw * 0.038, th * 0.078, ivory, ivory_sh, 4)
    ell(cx - tw * 0.150, body_cy + th * 0.042, tw * 0.060, th * 0.026, ivory, gold, 4)
    ell(cx - tw * 0.122, body_cy + th * 0.030, tw * 0.045, th * 0.018, gold, gold_hi, 4)
    for mx, my in ((-0.138, 0.018), (-0.108, 0.018), (-0.122, 0.008)):
        ell(cx + tw * mx, body_cy + th * my, tw * 0.016, th * 0.013, gold_hi, white_glow, 4)

    ell(cx + tw * 0.180, body_cy - th * 0.016, tw * 0.038, th * 0.078, ivory, ivory_sh, 4)
    ell(cx + tw * 0.166, body_cy + th * 0.028, tw * 0.036, th * 0.030, ivory_hi, gold, 4)
    ell(cx + tw * 0.166, body_cy + th * 0.026, tw * 0.018, th * 0.014, white_glow, gold_hi, 4)

    # ── 6. ELEPHANT EARS ────────────────────────────────────────────────────
    for side in (-1, 1):
        poly([
            (cx + side * tw * 0.080, head_cy - th * 0.048),
            (cx + side * tw * 0.212, head_cy - th * 0.094),
            (cx + side * tw * 0.280, head_cy - th * 0.022),
            (cx + side * tw * 0.262, head_cy + th * 0.074),
            (cx + side * tw * 0.182, head_cy + th * 0.102),
            (cx + side * tw * 0.076, head_cy + th * 0.046),
        ], fill=ivory, outline=gold_hi, ow=8)
        poly([
            (cx + side * tw * 0.112, head_cy - th * 0.028),
            (cx + side * tw * 0.206, head_cy - th * 0.060),
            (cx + side * tw * 0.246, head_cy - th * 0.008),
            (cx + side * tw * 0.228, head_cy + th * 0.054),
            (cx + side * tw * 0.168, head_cy + th * 0.074),
            (cx + side * tw * 0.106, head_cy + th * 0.028),
        ], fill=ear_inner)
        ell(cx + side * tw * 0.156, head_cy + th * 0.095, tw * 0.022, th * 0.018, gold, white_glow, 4)

    # ── 7. HEAD, TILAK, EYES ────────────────────────────────────────────────
    ell(cx, head_cy + th * 0.006, tw * 0.128, th * 0.096, ivory_sh, gold, 6)
    ell(cx, head_cy, tw * 0.120, th * 0.090, ivory)
    ell(cx, head_cy - th * 0.024, tw * 0.086, th * 0.048, ivory_hi)

    # Sacred Tripundra Tilak + glowing red bindu
    ty = head_cy - th * 0.040
    for dy, lw in ((-th * 0.016, tw * 0.054), (-th * 0.004, tw * 0.046), (th * 0.008, tw * 0.036)):
        line([(cx - lw, ty + dy), (cx + lw, ty + dy)], white_glow, width=10)
    ell(cx, ty - th * 0.003, tw * 0.016, th * 0.014, vermilion, (150, 12, 18), 4)

    # Expressive calm eyes & brows
    for side in (-1, 1):
        ex = cx + side * tw * 0.058
        ey = head_cy + th * 0.006
        d.arc([ex - tw * 0.036, ey - th * 0.028, ex + tw * 0.036, ey - th * 0.002], 195, 345, fill=(72, 24, 16), width=14)
        ell(ex, ey, tw * 0.028, th * 0.012, white_glow, (32, 12, 16), 6)
        ell(ex, ey, tw * 0.014, th * 0.010, (18, 6, 10))
        ell(ex + side * tw * 0.004, ey - th * 0.003, tw * 0.004, th * 0.003, white_glow)

    # ── 8. TUSKS ────────────────────────────────────────────────────────────
    poly([
        (cx - tw * 0.046, head_cy + th * 0.048),
        (cx - tw * 0.098, head_cy + th * 0.078),
        (cx - tw * 0.076, head_cy + th * 0.090),
        (cx - tw * 0.036, head_cy + th * 0.062),
    ], fill=white_glow, outline=gold_hi, ow=4)
    poly([
        (cx + tw * 0.046, head_cy + th * 0.048),
        (cx + tw * 0.076, head_cy + th * 0.066),
        (cx + tw * 0.060, head_cy + th * 0.076),
        (cx + tw * 0.036, head_cy + th * 0.062),
    ], fill=white_glow, outline=gold_hi, ow=4)

    # ── 9. GRACEFUL CURVED TRUNK (Sunda) ────────────────────────────────────
    trunk_pts = [
        (cx, head_cy + th * 0.020),
        (cx + tw * 0.004, head_cy + th * 0.066),
        (cx + tw * 0.015, head_cy + th * 0.120),
        (cx + tw * 0.005, head_cy + th * 0.168),
        (cx - tw * 0.034, head_cy + th * 0.194),
        (cx - tw * 0.076, head_cy + th * 0.186),
        (cx - tw * 0.088, head_cy + th * 0.156),
    ]
    for idx in range(len(trunk_pts) - 1):
        x0, y0 = trunk_pts[idx]
        x1, y1 = trunk_pts[idx + 1]
        for s in range(16):
            u = s / 15.0
            t_all = (idx + u) / (len(trunk_pts) - 1)
            tx = x0 + (x1 - x0) * u
            ty_p = y0 + (y1 - y0) * u
            rw = tw * (0.048 * (1.0 - 0.56 * t_all))
            rh = rw * 0.90
            ell(tx + rw * 0.10, ty_p + rh * 0.07, rw * 1.06, rh * 1.05, (118, 52, 34))
            ell(tx, ty_p, rw, rh, ivory_sh)
            ell(tx - rw * 0.10, ty_p - rh * 0.08, rw * 0.82, rh * 0.80, ivory)
            ell(tx - rw * 0.16, ty_p - rh * 0.18, rw * 0.48, rh * 0.44, ivory_hi)
    ell(cx + tw * 0.004, head_cy + th * 0.102, tw * 0.030, th * 0.007, gold_hi)
    ell(cx - tw * 0.088, head_cy + th * 0.148, tw * 0.020, th * 0.016, gold_hi, white_glow, 4)

    # ── 10. ROYAL TEMPLE CROWN (Mukut) ──────────────────────────────────────
    cb = head_cy - th * 0.062
    d.rounded_rectangle([cx - tw * 0.112, cb - th * 0.026, cx + tw * 0.112, cb + th * 0.008],
                        radius=14, fill=gold, outline=white_glow, width=6)
    poly([
        (cx - tw * 0.100, cb - th * 0.024),
        (cx - tw * 0.082, cb - th * 0.078),
        (cx + tw * 0.082, cb - th * 0.078),
        (cx + tw * 0.100, cb - th * 0.024),
    ], fill=gold_dp, outline=gold_hi, ow=6)
    poly([
        (cx - tw * 0.074, cb - th * 0.076),
        (cx - tw * 0.052, cb - th * 0.124),
        (cx + tw * 0.052, cb - th * 0.124),
        (cx + tw * 0.074, cb - th * 0.076),
    ], fill=gold, outline=white_glow, ow=6)
    poly([
        (cx - tw * 0.040, cb - th * 0.122),
        (cx, cb - th * 0.184),
        (cx + tw * 0.040, cb - th * 0.122),
    ], fill=gold_hi, outline=white_glow, ow=6)
    ell(cx, cb - th * 0.188, tw * 0.018, th * 0.014, white_glow)
    for jx, jy, jr, jc in (
        (cx, cb - th * 0.010, 0.020, ruby),
        (cx - tw * 0.058, cb - th * 0.010, 0.012, teal_gem),
        (cx + tw * 0.058, cb - th * 0.010, 0.012, teal_gem),
        (cx, cb - th * 0.056, 0.018, white_glow),
        (cx, cb - th * 0.100, 0.014, ruby),
    ):
        ell(jx, jy, tw * jr, th * jr * 0.65, jc, white_glow, 4)

    return np.asarray(img, dtype=np.float32)


def build_word_mask(tw=MOS_W, th=MOS_H):
    """Build a crisp high-res tiled canvas of 'Ganesh' in 18+ languages and return (mask, anchor_xy)."""
    rng = np.random.default_rng(108)
    mask_img = Image.new("L", (tw, th), 0)
    draw = ImageDraw.Draw(mask_img)

    font_paths = {
        "latin": find_font("georgiab.ttf", "arialbd.ttf", "segoeuib.ttf"),
        "indic": find_font("Nirmala.ttc", "segoeuib.ttf"),
        "jp": find_font("YuGothB.ttc", "arialbd.ttf"),
        "kr": find_font("malgunbd.ttf", "arialbd.ttf"),
        "cn": find_font("simsun.ttc", "arialbd.ttf"),
    }
    row_h = 20
    font_size = 21
    fonts = {k: load_font(p, font_size) for k, p in font_paths.items()}

    # Hero zoom target placed right near center of forehead/eyes so zoom feels magical!
    anchor_x = tw * 0.50
    anchor_y = th * 0.445
    hero_word = "Ganesh"
    hero_font = fonts["latin"]
    hb = draw.textbbox((0, 0), hero_word, font=hero_font)
    hw, hh = hb[2] - hb[0], hb[3] - hb[1]
    hero_row = int(round((anchor_y - hh * 0.5) / row_h)) * row_h

    # Precompute word advances once for ultra-fast packing
    word_entries = []
    for txt, fk in WORDS_MULTI:
        fnt = fonts[fk]
        adv = max(18, int(fnt.getlength(txt)) + 5)
        word_entries.append((txt, fnt, adv))
    n_entries = len(word_entries)

    # Pack words row by row with tight spacing (viral reel wall-of-words texture)
    word_count = 0
    for y in range(-4, th + row_h, row_h):
        x = -int(rng.integers(0, 60))
        is_hero_row = abs(y - hero_row) < row_h // 2
        while x < tw + 40:
            if is_hero_row and (anchor_x - hw * 0.65) < x < (anchor_x + hw * 0.65):
                x += 20
                continue
            txt, fnt, adv = word_entries[int(rng.integers(0, n_entries))]
            draw.text((x, y), txt, font=fnt, fill=255)
            x += adv
            word_count += 1

    # Cleanly clear a neat margin around the hero "Ganesh" so no neighbor word overlaps it
    hx = int(anchor_x - hw * 0.5)
    pad_x, pad_y = 14, 3
    draw.rectangle([hx - pad_x, hero_row - pad_y, hx + hw + pad_x, hero_row + row_h + pad_y], fill=0)
    draw.text((hx, hero_row), hero_word, font=hero_font, fill=255)
    word_count += 1

    mask_arr = np.asarray(mask_img, dtype=np.float32) / 255.0
    hero_box = (
        max(0, hx - 8),
        max(0, hero_row - 2),
        min(tw, hx + hw + 8),
        min(th, hero_row + hh + 6),
    )
    return mask_arr, (anchor_x, anchor_y), hero_box, word_count


class GaneshWordReel:
    def __init__(self):
        # Load UI fonts
        self.font_hud = load_font(find_font("consolab.ttf", "arial.ttf"), 19)
        self.font_cap = load_font(find_font("segoeuib.ttf", "arialbd.ttf"), 30)
        self.font_code = load_font(find_font("consolab.ttf", "consola.ttf"), 21)
        self.font_code_hdr = load_font(find_font("consola.ttf", "arial.ttf"), 17)
        self.font_title = load_font(find_font("georgiai.ttf", "georgiab.ttf", "timesbi.ttf"), 78)
        self.font_tag = load_font(find_font("consolab.ttf", "arial.ttf"), 17)
        self.font_lbl = load_font(find_font("consolab.ttf", "arial.ttf"), 16)

        # Build super-res Lord Ganesha artwork + radiant white halo
        art = paint_ganesha_target(MOS_W, MOS_H)
        art_lum = (0.299 * art[:, :, 0] + 0.587 * art[:, :, 1] + 0.114 * art[:, :, 2]) / 255.0
        art_mask = np.clip((art_lum - 0.04) / 0.16, 0.0, 1.0)

        # Radiant white divine aura behind Ganesha
        yy, xx = np.indices((MOS_H, MOS_W), dtype=np.float32)
        dx = xx - MOS_W * 0.50
        dy = yy - MOS_H * 0.375
        dist = np.sqrt(dx * dx + dy * dy)
        ang = np.arctan2(dy, dx)
        rays = (0.55 + 0.45 * np.cos(ang * 16.0)) ** 2.4
        halo_core = np.exp(-(dist / 520.0) ** 2) * 0.92
        halo_mid = np.exp(-(dist / 880.0) ** 2) * (0.28 + 0.24 * rays)
        halo_ring = np.exp(-((dist - 580.0) / 18.0) ** 2) * 0.48
        halo_total = np.clip(halo_core + halo_mid + halo_ring, 0.0, 1.0)

        # Build super-res multilingual word mask
        word_mask, self.anchor, self.hero_box, self.word_count = build_word_mask(MOS_W, MOS_H)

        # Color mosaic: white-gold luminous halo words + vivid devotional Lord Ganesha words!
        halo_rgb = (
            np.clip(halo_core + halo_mid, 0.0, 1.0)[..., None] * np.array([255.0, 248.0, 232.0], np.float32)
            + halo_ring[..., None] * np.array([255.0, 214, 118.0], np.float32)
        )
        # Keep non-Ganesha words softly visible (like the viral reel!)
        bg_words = np.array([32.0, 26.0, 44.0], np.float32) + halo_rgb * 0.72
        fg_words = art * 1.15
        # Soft luminous rim right around silhouette (fast downsampled blur)
        am_small = Image.fromarray((art_mask * 255.0).astype(np.uint8)).resize((MOS_W // 4, MOS_H // 4), Image.Resampling.BILINEAR)
        am_blur = gaussian_filter(np.asarray(am_small, dtype=np.float32) / 255.0, sigma=4.5)
        sil_blur = np.asarray(Image.fromarray((np.clip(am_blur, 0.0, 1.0) * 255.0).astype(np.uint8)).resize((MOS_W, MOS_H), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0
        rim = np.clip(sil_blur - art_mask * 0.78, 0.0, 1.0)
        mosaic_color = bg_words * (1.0 - art_mask[..., None] * 0.92) + fg_words * art_mask[..., None]
        mosaic_color += rim[..., None] * np.array([255.0, 250.0, 240.0], np.float32) * 0.55

        # Monochrome silver-white version for dramatic contrast before spotlight sweeps!
        m_luma = (0.299 * mosaic_color[:, :, 0] + 0.587 * mosaic_color[:, :, 1] + 0.114 * mosaic_color[:, :, 2])
        mono_rgb = np.stack([m_luma * 0.96, m_luma * 0.95, m_luma * 1.02], axis=-1)

        # Apply crisp word mask onto deep temple dark background + subtle luminous under-glow so Lord Ganesha reads clearly
        bg_base = np.array([8.0, 6.0, 14.0], np.float32)
        under_glow = bg_base + mosaic_color * 0.24 * (art_mask[..., None] * 0.85 + 0.15)
        self.tex_color = np.clip(under_glow * (1.0 - word_mask[..., None]) + mosaic_color * 1.18 * word_mask[..., None], 0.0, 255.0).astype(np.uint8)
        mono_under = np.array([8.0, 6.0, 14.0], np.float32) + mono_rgb * 0.20 * (art_mask[..., None] * 0.85 + 0.15)
        self.tex_mono = np.clip(mono_under * (1.0 - word_mask[..., None]) + mono_rgb * 1.15 * word_mask[..., None], 0.0, 255.0).astype(np.uint8)
        # Slightly brighten the hero "Ganesh" anchor so zoomed-in frame glows clearly
        x0, y0, x1, y1 = self.hero_box
        hero_slice = word_mask[max(0, y0):y1, max(0, x0):x1]
        self.tex_color[max(0, y0):y1, max(0, x0):x1] = np.clip(
            self.tex_color[max(0, y0):y1, max(0, x0):x1].astype(np.float32) * 0.35
            + hero_slice[..., None] * np.array([255.0, 246.0, 210.0], np.float32),
            0.0, 255.0,
        ).astype(np.uint8)
        self.tex_mono[max(0, y0):y1, max(0, x0):x1] = np.clip(
            self.tex_mono[max(0, y0):y1, max(0, x0):x1].astype(np.float32) * 0.35
            + hero_slice[..., None] * np.array([255.0, 215.0, 128.0], np.float32),
            0.0, 255.0,
        ).astype(np.uint8)

        self.img_color = Image.fromarray(self.tex_color)
        self.img_mono = Image.fromarray(self.tex_mono)

        # Spotlight key targets (normalized mosaic coordinates + labels)
        self.spots = [
            (0.50, 0.24, "CROWN"),
            (0.50, 0.375, "EYES & TILAK"),
            (0.49, 0.49, "TRUNK"),
            (0.50, 0.77, "LOTUS SEAT"),
        ]

        # Precompute total characters in code editor for smooth typing animation
        self.total_code_chars = sum(len(s) for s, _ in CODE_LINES)

    def _camera_zoom(self, t):
        """Seamless 15s zoom curve: starts deep on 'Ganesh' (10.5x), slowly zooms out (1.0x), holds, zooms back in."""
        if t < 1.3:
            return 10.5
        elif t < 6.5:
            u = ease_in_out((t - 1.3) / 5.2)
            # Exponential interpolation feels optically buttery-smooth!
            return 10.5 * ((1.0 / 10.5) ** u)
        elif t < 12.2:
            return 1.0
        else:
            u = ease_in_out((t - 12.2) / (DURATION - 12.2))
            return 1.0 * (10.5 ** u)

    def _crop_stage(self, src_img, zoom):
        cw = MOS_W / zoom
        ch = MOS_H / zoom
        # Lerp center from hero "Ganesh" anchor (deep zoom) to full portrait center (1.0x)
        u = min(1.0, max(0.0, math.log(max(zoom, 1.0)) / math.log(10.5)))
        cx = MOS_W * 0.50 * (1.0 - u) + self.anchor[0] * u
        cy = MOS_H * 0.50 * (1.0 - u) + self.anchor[1] * u
        x0 = max(0.0, min(MOS_W - cw, cx - cw * 0.5))
        y0 = max(0.0, min(MOS_H - ch, cy - ch * 0.5))
        return src_img.resize((W, STAGE_H), Image.Resampling.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)), (x0, y0, cw, ch)

    def render_frame(self, t):
        zoom = self._crop_stage_zoom = self._camera_zoom(t)
        # Progressive color reveal as camera zooms out & full color during darshan
        if t < 2.2:
            color_mix = 0.25 + 0.35 * (t / 2.2)
        elif t < 6.8:
            color_mix = 0.60 + 0.40 * ease_in_out((t - 2.2) / 4.6)
        elif t < 12.8:
            color_mix = 1.0
        else:
            color_mix = 1.0 - 0.75 * ease_in_out((t - 12.8) / (DURATION - 12.8))

        crop_col, (bx0, by0, bcw, bch) = self._crop_stage(self.img_color, zoom)
        crop_mono, _ = self._crop_stage(self.img_mono, zoom)

        # Blend monochrome word-mosaic + full devotional color
        stage_np = (
            np.asarray(crop_mono, dtype=np.float32) * (1.0 - color_mix)
            + np.asarray(crop_col, dtype=np.float32) * color_mix
        )

        # Spotlight sweep visiting CROWN -> EYES -> TRUNK -> LOTUS during darshan (6.5 -> 12.2s)
        spot_label = None
        spot_xy = None
        if 6.5 <= t <= 12.2:
            seg = (t - 6.5) / 5.7 * len(self.spots)
            idx = min(len(self.spots) - 1, int(seg))
            frac = seg - idx
            sx0, sy0, spot_label = self.spots[idx]
            # Smoothly interpolate cursor between spots
            if idx + 1 < len(self.spots) and frac > 0.72:
                k = ease_in_out((frac - 0.72) / 0.28)
                sx = sx0 + (self.spots[idx + 1][0] - sx0) * k
                sy = sy0 + (self.spots[idx + 1][1] - sy0) * k
            else:
                sx, sy = sx0, sy0
            # Map mosaic coords -> stage pixels
            px = (sx * MOS_W - bx0) / bcw * W
            py = (sy * MOS_H - by0) / bch * STAGE_H
            spot_xy = (px, py)
            yy, xx = np.ogrid[:STAGE_H, :W]
            r2 = (xx - px) ** 2 + (yy - py) ** 2
            glow = np.exp(-r2 / (2.0 * 145.0 ** 2))
            stage_np += glow[..., None] * np.array([255.0, 240.0, 195.0], np.float32) * 0.28

        # Subtle glowing white/gold bloom pass on top stage
        stage_u8 = np.clip(stage_np, 0.0, 255.0).astype(np.uint8)
        stage_img = Image.fromarray(stage_u8)
        small = np.asarray(stage_img.resize((W // 4, STAGE_H // 4), Image.Resampling.BILINEAR), dtype=np.float32)
        bloom_s = gaussian_filter((small / 255.0) ** 1.7, (3.2, 3.2, 0.0)) * 165.0
        bloom = Image.fromarray(np.clip(bloom_s, 0.0, 255.0).astype(np.uint8)).resize((W, STAGE_H), Image.Resampling.BILINEAR)
        stage_img = ImageChops.screen(stage_img, bloom)

        # Compose full 1080x1920 vertical frame
        canvas = Image.new("RGB", (W, H), (8, 8, 14))
        canvas.paste(stage_img, (0, 0))
        d = ImageDraw.Draw(canvas)

        # ── Top minimal monospace HUD (subtle dark scrim for legibility during zoom) ──
        scrim = Image.new("RGBA", (W, 86), (6, 6, 12, 168))
        canvas_rgba = canvas.convert("RGBA")
        canvas_rgba.alpha_composite(scrim, (0, 0))
        canvas = canvas_rgba.convert("RGB")
        d = ImageDraw.Draw(canvas)
        d.text((28, 22), "ganesh_reel.py", font=self.font_hud, fill=(235, 232, 248))
        d.text((28, 46), f"words {self.word_count:,}  ·  langs 16+", font=self.font_hud, fill=(195, 192, 214))
        z_txt = f"zoom {zoom:.1f}x"
        zb = d.textbbox((0, 0), z_txt, font=self.font_hud)
        d.text((W - (zb[2] - zb[0]) - 28, 22), z_txt, font=self.font_hud, fill=(255, 224, 138))
        mode = "ZOOM OUT" if 1.3 <= t < 6.5 else ("SPOTLIGHT" if 6.5 <= t <= 12.2 else "ZOOM IN" if t > 12.2 else "GANESH")
        mb = d.textbbox((0, 0), mode, font=self.font_hud)
        d.text((W - (mb[2] - mb[0]) - 28, 46), mode, font=self.font_hud, fill=(255, 165, 204))

        # ── Spotlight cursor dot + tooltip label ────────────────────────────
        if spot_xy is not None:
            px, py = int(spot_xy[0]), int(spot_xy[1])
            d.ellipse([px - 10, py - 10, px + 10, py + 10], outline=(255, 250, 230), width=2)
            d.ellipse([px - 3, py - 3, px + 3, py + 3], fill=(255, 212, 92))
            lb = d.textbbox((0, 0), spot_label, font=self.font_lbl)
            lw = lb[2] - lb[0]
            tx = max(16, min(W - lw - 32, px + 18))
            ty = max(84, min(STAGE_H - 140, py - 12))
            d.rounded_rectangle([tx - 8, ty - 4, tx + lw + 8, ty + 20], radius=5, fill=(18, 14, 28), outline=(255, 214, 118), width=1)
            d.text((tx, ty), spot_label, font=self.font_lbl, fill=(255, 238, 185))

        # ── Glowing "Lord Ganesh" title over lower stage (fades in as portrait reveals) ──
        title_alpha = ease_in_out((t - 3.6) / 2.2) if t < 12.2 else 1.0 - ease_in_out((t - 12.2) / 1.8)
        if title_alpha > 0.04:
            title_txt = "Lord Ganesh"
            tb = d.textbbox((0, 0), title_txt, font=self.font_title)
            tw_t = tb[2] - tb[0]
            tx = (W - tw_t) // 2
            ty = STAGE_H - 150
            # Soft gold-white glow layer
            glow_layer = Image.new("RGB", (W, 180), (0, 0, 0))
            gd = ImageDraw.Draw(glow_layer)
            gd.text((tx, 20), title_txt, font=self.font_title, fill=(int(255 * title_alpha), int(196 * title_alpha), int(76 * title_alpha)))
            glow_arr = gaussian_filter(np.asarray(glow_layer, dtype=np.float32), (8.0, 12.0, 0.0))
            sub = np.asarray(canvas.crop((0, ty - 20, W, ty + 160)), dtype=np.float32)
            canvas.paste(Image.fromarray(np.clip(sub + glow_arr * 1.1, 0, 255).astype(np.uint8)), (0, ty - 20))
            d = ImageDraw.Draw(canvas)
            d.text((tx, ty), title_txt, font=self.font_title,
                   fill=(int(255 * title_alpha + 40 * (1 - title_alpha)), int(246 * title_alpha), int(218 * title_alpha)))

        # Subtle glowing gold progress bar at bottom of stage
        prog = t / DURATION
        d.rectangle([0, STAGE_H - 5, W, STAGE_H], fill=(28, 22, 40))
        d.rectangle([0, STAGE_H - 5, int(W * prog), STAGE_H], fill=(255, 208, 92))

        # ── Middle Hook Caption Strip ───────────────────────────────────────
        d.rectangle([0, STAGE_H, W, CODE_Y], fill=(6, 6, 10))
        cap = "POV: I wrote Lord Ganesh in every language…" if t < 7.5 else "…and every single word forms Him."
        cb = d.textbbox((0, 0), cap, font=self.font_cap)
        d.text(((W - (cb[2] - cb[0])) // 2, STAGE_H + (CAP_H - 36) // 2), cap, font=self.font_cap, fill=(255, 252, 244))

        # ── Bottom Live Typing Code Editor Panel ────────────────────────────
        d.rectangle([0, CODE_Y, W, H], fill=(12, 13, 20))
        # Title bar with macOS traffic-light dots
        d.rectangle([0, CODE_Y, W, CODE_Y + 46], fill=(20, 22, 32))
        for i, dc in enumerate(((255, 95, 86), (255, 189, 46), (39, 201, 63))):
            cx_d = 30 + i * 24
            d.ellipse([cx_d - 7, CODE_Y + 16, cx_d + 7, CODE_Y + 30], fill=dc)
        hdr = "ganesh_reel.py — @ukk1019-yhat"
        hb = d.textbbox((0, 0), hdr, font=self.font_code_hdr)
        d.text((W - (hb[2] - hb[0]) - 24, CODE_Y + 13), hdr, font=self.font_code_hdr, fill=(142, 148, 172))

        # Typewriter progress synced cleanly over 13.0s
        shown_chars = int(min(1.0, t / 12.6) * self.total_code_chars)
        rem = shown_chars
        y_line = CODE_Y + 78
        for idx, (text_line, lcol) in enumerate(CODE_LINES):
            # Subtle line number
            d.text((24, y_line), f"{idx + 1}", font=self.font_code, fill=(72, 78, 98))
            if rem <= 0:
                y_line += 54
                continue
            part = text_line[:rem]
            d.text((62, y_line), part, font=self.font_code, fill=lcol)
            # Blinking caret at end of active line
            if len(part) < len(text_line) or (idx == len(CODE_LINES) - 1 and rem >= len(text_line)):
                if int(t * 4) % 2 == 0:
                    pb = d.textbbox((62, y_line), part, font=self.font_code)
                    d.rectangle([pb[2] + 2, y_line + 2, pb[2] + 10, y_line + 24], fill=(255, 214, 108))
            rem -= len(text_line)
            y_line += 54

        # Subtle bottom-right watermark
        wm = "@ukk1019-yhat"
        wb = d.textbbox((0, 0), wm, font=self.font_tag)
        d.text((W - (wb[2] - wb[0]) - 24, H - 34), wm, font=self.font_tag, fill=(255, 224, 168))

        return np.asarray(canvas, dtype=np.uint8)


def run_interactive(reel):
    """Open an interactive pygame-ce window: mouse wheel zooms toward cursor, drag pans, hover lights up colors."""
    import pygame

    pygame.init()
    # Comfortable 9:16 portrait window filling 100% with the animated word mosaic
    win_h = min(960, max(720, pygame.display.Info().current_h - 110))
    win_w = int(round(win_h * (MOS_W / MOS_H)))
    stage_h = win_h
    screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
    pygame.display.set_caption("Lord Ganesh — Interactive Word Mosaic")

    # Convert super-res textures to pygame surfaces once for silky-smooth 60 FPS zoom & pan
    surf_color = pygame.image.frombuffer(reel.tex_color.tobytes(), (MOS_W, MOS_H), "RGB").convert()
    surf_mono = pygame.image.frombuffer(reel.tex_mono.tobytes(), (MOS_W, MOS_H), "RGB").convert()

    # Soft radial spotlight alpha mask (precomputed once)
    spot_r = 165
    sy, sx = np.ogrid[-spot_r:spot_r, -spot_r:spot_r]
    dist2 = sx * sx + sy * sy
    alpha = (np.exp(-dist2 / (2.0 * (spot_r * 0.44) ** 2)) * 255.0).astype(np.uint8)
    spot_rgba = np.zeros((spot_r * 2, spot_r * 2, 4), dtype=np.uint8)
    spot_rgba[:, :, 0] = 255
    spot_rgba[:, :, 1] = 242
    spot_rgba[:, :, 2] = 200
    spot_rgba[:, :, 3] = (alpha * 0.28).astype(np.uint8)
    spot_glow_surf = pygame.image.frombuffer(spot_rgba.tobytes(), (spot_r * 2, spot_r * 2), "RGBA").convert_alpha()

    # Interactive fonts scaled nicely to window
    f_hud = pygame.font.SysFont("consolas", 15, bold=True)
    f_title = pygame.font.SysFont("georgia", 48, bold=True, italic=True)
    f_wm = pygame.font.SysFont("consolas", 14, bold=True)

    # Build REAL individual floating word particles (no image tiles!)
    # Each particle is an actual rendered multilingual "Ganesh" word colored to its destination on Lord Ganesha.
    f_paths = {
        "latin": find_font("georgiab.ttf", "arialbd.ttf", "segoeuib.ttf"),
        "indic": find_font("Nirmala.ttc", "segoeuib.ttf"),
        "jp": find_font("YuGothB.ttc", "arialbd.ttf"),
        "kr": find_font("malgunbd.ttf", "arialbd.ttf"),
        "cn": find_font("simsun.ttc", "arialbd.ttf"),
    }
    w_fonts = {k: pygame.font.Font(p, 13) for k, p in f_paths.items()}
    rng_f = np.random.default_rng(108)
    word_particles = []
    # Sample a clean staggered grid across the canvas so words fly in & form the entire Lord Ganesha portrait
    step_y, step_x = 16, 38
    n_words = len(WORDS_MULTI)
    # Pre-cache small white rendered text surfaces (tinted at creation using BLEND_RGBA_MULT)
    base_word_surfs = [(txt, w_fonts[fk].render(txt, True, (255, 255, 255)).convert_alpha()) for txt, fk in WORDS_MULTI]
    for gy in range(8, win_h - 8, step_y):
        row_off = (step_x // 2) if (gy // step_y) % 2 else 0
        for gx in range(row_off, win_w, step_x):
            # Sample destination color from the full mosaic artwork
            mx_i = min(MOS_W - 1, int(gx / max(1, win_w) * MOS_W))
            my_i = min(MOS_H - 1, int(gy / max(1, stage_h) * MOS_H))
            rgb = reel.tex_color[max(0, my_i - 8):min(MOS_H, my_i + 8), max(0, mx_i - 12):min(MOS_W, mx_i + 12)]
            col_max = rgb.max(axis=(0, 1))
            if float(col_max.mean()) < 48.0:
                continue
            r_c = int(min(255, col_max[0]))
            g_c = int(min(255, col_max[1]))
            b_c = int(min(255, col_max[2]))
            _, bw_surf = base_word_surfs[int(rng_f.integers(0, n_words))]
            ws = bw_surf.copy()
            ws.fill((r_c, g_c, b_c, 255), special_flags=pygame.BLEND_RGBA_MULT)
            nx = gx / max(1, win_w)
            ny = gy / max(1, stage_h)
            dist = math.hypot(nx - 0.50, ny - 0.42)
            ang = math.atan2(ny - 0.42, nx - 0.50) + float(rng_f.uniform(-1.5, 1.5))
            spread = float(rng_f.uniform(0.45, 1.05))
            snx = 0.50 + math.cos(ang) * spread
            sny = 0.42 + math.sin(ang) * spread
            delay = min(1.0, dist * 1.15) + float(rng_f.uniform(0.0, 0.35))
            dur = float(rng_f.uniform(1.35, 1.95))
            word_particles.append((ws, nx, ny, snx, sny, delay, dur))

    # Camera state (smooth exponential interpolation)
    zoom = 1.0
    target_zoom = 1.0
    cx, cy = MOS_W * 0.50, MOS_H * 0.50
    target_cx, target_cy = cx, cy
    dragging = False
    last_mouse = (0, 0)
    last_click_ms = 0
    color_mode = 1.0
    auto_demo = False
    demo_t = 0.0
    form_t = 0.0          # elapsed seconds of opening word-forming animation
    form_done_t = 3.25    # cross-fades cleanly into full crisp zoomable mosaic

    clock = pygame.time.Clock()
    running = True

    def clamp_center(zx, x, y):
        cw = MOS_W / zx
        ch = MOS_H / zx
        x = max(cw * 0.5, min(MOS_W - cw * 0.5, x))
        y = max(ch * 0.5, min(MOS_H - ch * 0.5, y))
        return x, y

    while running:
        dt = min(0.05, clock.tick(60) / 1000.0)
        form_t += dt
        mx, my = pygame.mouse.get_pos()

        for ev in pygame.event.get():
            if ev.type == pygame.QUIT:
                running = False
            elif ev.type == pygame.VIDEORESIZE:
                win_w, win_h = max(360, ev.w), max(540, ev.h)
                stage_h = win_h
                screen = pygame.display.set_mode((win_w, win_h), pygame.RESIZABLE)
            elif ev.type == pygame.KEYDOWN:
                if ev.key == pygame.K_ESCAPE:
                    running = False
                elif ev.key == pygame.K_r:
                    auto_demo = False
                    target_zoom = 1.0
                    target_cx, target_cy = MOS_W * 0.50, MOS_H * 0.50
                    form_t = 0.0
                elif ev.key == pygame.K_a:
                    form_t = 0.0
                elif ev.key == pygame.K_SPACE:
                    auto_demo = not auto_demo
                elif ev.key == pygame.K_c:
                    color_mode = 0.0 if color_mode > 0.5 else 1.0
            elif ev.type == pygame.MOUSEWHEEL:
                form_t = max(form_t, form_done_t)
                auto_demo = False
                old_tz = target_zoom
                factor = 1.28 ** ev.y
                target_zoom = max(1.0, min(14.0, target_zoom * factor))
                if old_tz != target_zoom:
                    u = mx / max(1, win_w)
                    v = my / max(1, stage_h)
                    old_cw, old_ch = MOS_W / old_tz, MOS_H / old_tz
                    world_x = target_cx + (u - 0.5) * old_cw
                    world_y = target_cy + (v - 0.5) * old_ch
                    new_cw, new_ch = MOS_W / target_zoom, MOS_H / target_zoom
                    target_cx = world_x - (u - 0.5) * new_cw
                    target_cy = world_y - (v - 0.5) * new_ch
                    target_cx, target_cy = clamp_center(target_zoom, target_cx, target_cy)
            elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                now_ms = pygame.time.get_ticks()
                if now_ms - last_click_ms < 280:
                    auto_demo = False
                    target_zoom = 1.0 if target_zoom > 1.8 else 7.5
                    if target_zoom > 1.8:
                        target_cx, target_cy = reel.anchor
                    else:
                        target_cx, target_cy = MOS_W * 0.50, MOS_H * 0.50
                last_click_ms = now_ms
                dragging = True
                last_mouse = ev.pos
            elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                dragging = False
            elif ev.type == pygame.MOUSEMOTION and dragging:
                auto_demo = False
                dx_px = ev.pos[0] - last_mouse[0]
                dy_px = ev.pos[1] - last_mouse[1]
                last_mouse = ev.pos
                cw = MOS_W / zoom
                ch = MOS_H / zoom
                target_cx -= dx_px / max(1, win_w) * cw
                target_cy -= dy_px / max(1, stage_h) * ch
                target_cx, target_cy = clamp_center(target_zoom, target_cx, target_cy)

        if auto_demo:
            demo_t = (demo_t + dt) % DURATION
            target_zoom = reel._camera_zoom(demo_t)
            u_z = min(1.0, max(0.0, math.log(max(target_zoom, 1.0)) / math.log(10.5)))
            target_cx = MOS_W * 0.50 * (1.0 - u_z) + reel.anchor[0] * u_z
            target_cy = MOS_H * 0.50 * (1.0 - u_z) + reel.anchor[1] * u_z

        # Smooth damped camera interpolation
        k = 1.0 - math.exp(-10.0 * dt)
        zoom += (target_zoom - zoom) * k
        cx += (target_cx - cx) * k
        cy += (target_cy - cy) * k
        cx, cy = clamp_center(zoom, cx, cy)

        # Compute crop rectangle in mosaic coords
        cw = MOS_W / zoom
        ch = MOS_H / zoom
        x0 = max(0, min(MOS_W - 2, int(round(cx - cw * 0.5))))
        y0 = max(0, min(MOS_H - 2, int(round(cy - ch * 0.5))))
        rw = max(2, min(MOS_W - x0, int(round(cw))))
        rh = max(2, min(MOS_H - y0, int(round(ch))))

        src_surf = surf_color if color_mode > 0.5 else surf_mono
        if form_t < form_done_t and zoom < 1.05:
            # REAL word-by-word animation: individual multilingual words fly in and form Lord Ganesha!
            screen.fill((8, 6, 14))
            # Softly fade in the crisp full mosaic during the final 0.55s so the handoff is invisible
            if form_t > form_done_t - 0.55:
                blend = min(1.0, (form_t - (form_done_t - 0.55)) / 0.55)
                stage_view = pygame.transform.smoothscale(src_surf.subsurface((x0, y0, rw, rh)), (win_w, stage_h))
                stage_view.set_alpha(int(255 * blend))
                screen.blit(stage_view, (0, 0))
            for ws, nx, ny, snx, sny, delay, dur in word_particles:
                p = (form_t - delay) / dur
                if p <= 0.0:
                    continue
                if p >= 1.0:
                    px_w = int(nx * win_w) - ws.get_width() // 2
                    py_w = int(ny * stage_h) - ws.get_height() // 2
                    screen.blit(ws, (px_w, py_w))
                else:
                    e = 1.0 - (1.0 - p) ** 3
                    arc = math.sin(p * math.pi) * 0.055
                    cur_x = snx + (nx - snx) * e + arc * math.cos(delay * 7.0)
                    cur_y = sny + (ny - sny) * e + arc * math.sin(delay * 7.0)
                    px_w = int(cur_x * win_w) - ws.get_width() // 2
                    py_w = int(cur_y * stage_h) - ws.get_height() // 2
                    screen.blit(ws, (px_w, py_w))
        else:
            stage_view = pygame.transform.smoothscale(src_surf.subsurface((x0, y0, rw, rh)), (win_w, stage_h))
            screen.blit(stage_view, (0, 0))

        # Hover spotlight glow + nearest sacred label tooltip
        screen.blit(spot_glow_surf, (mx - spot_r, my - spot_r))
        pygame.draw.circle(screen, (255, 248, 224), (mx, my), 7, 1)
        pygame.draw.circle(screen, (255, 212, 92), (mx, my), 2)
        wx = (x0 + (mx / max(1, win_w)) * rw) / MOS_W
        wy = (y0 + (my / max(1, stage_h)) * rh) / MOS_H
        for sx_n, sy_n, lbl in reel.spots:
            if math.hypot(wx - sx_n, wy - sy_n) < 0.085:
                ls = f_hud.render(lbl, True, (255, 238, 185))
                pad_r = pygame.Rect(mx + 14, max(44, my - 10), ls.get_width() + 14, ls.get_height() + 8)
                pygame.draw.rect(screen, (18, 14, 28), pad_r, border_radius=4)
                pygame.draw.rect(screen, (255, 214, 118), pad_r, 1, border_radius=4)
                screen.blit(ls, (pad_r.x + 7, pad_r.y + 4))
                break

        # Clean "Lord Ganesh" title near bottom
        t_surf = f_title.render("Lord Ganesh", True, (255, 240, 200))
        t_sh = f_title.render("Lord Ganesh", True, (18, 12, 24))
        tx = (win_w - t_surf.get_width()) // 2
        ty = stage_h - 86
        screen.blit(t_sh, (tx + 2, ty + 2))
        screen.blit(t_surf, (tx, ty))

        # Top minimal translucent HUD scrim
        hud_bar = pygame.Surface((win_w, 46), pygame.SRCALPHA)
        hud_bar.fill((6, 6, 12, 150))
        screen.blit(hud_bar, (0, 0))
        screen.blit(f_hud.render(f"words {reel.word_count:,} · langs 16+", True, (225, 222, 240)), (14, 8))
        zt = f_hud.render(f"zoom {zoom:.1f}x", True, (255, 224, 138))
        screen.blit(zt, (win_w - zt.get_width() - 14, 8))
        st_lbl = "AUTO ZOOM" if auto_demo else ("COLOR" if color_mode > 0.5 else "MONO")
        st_s = f_hud.render(st_lbl, True, (255, 165, 204))
        screen.blit(st_s, (win_w - st_s.get_width() - 14, 26))

        # Clean bottom-right watermark
        wm_s = f_wm.render("@ukk1019-yhat", True, (255, 228, 178))
        screen.blit(wm_s, (win_w - wm_s.get_width() - 16, win_h - 26))

        # Live FPS in title bar
        pygame.display.set_caption(f"Lord Ganesh ({zoom:.1f}x) — {clock.get_fps():.0f} FPS")
        pygame.display.flip()

    pygame.quit()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", type=float, default=None, help="save a single preview PNG at this second (0..15)")
    ap.add_argument("--snap", type=str, default=None, help="comma-separated timestamps to save as PNGs in --out dir")
    ap.add_argument("--out", type=Path, default=None, help="output file path (.png with --at, dir with --snap, .mp4 otherwise)")
    ap.add_argument("--fps", type=int, default=FPS, help="frame rate for video export (default: 60)")
    args = ap.parse_args()

    reel = GaneshWordReel()
    if args.snap is not None:
        out_dir = args.out or Path(".")
        out_dir.mkdir(parents=True, exist_ok=True)
        for s in args.snap.split(","):
            t = float(s.strip()) % DURATION
            p = out_dir / f"reel_{t:05.2f}s.png"
            Image.fromarray(reel.render_frame(t)).save(p)
            print(f"saved {p}")
        return
    if args.at is not None:
        out_path = args.out or Path("preview.png")
        frame = reel.render_frame(args.at % DURATION)
        Image.fromarray(frame).save(out_path)
        print(f"saved {out_path}")
        return

    # If no --out was passed, open the live interactive cursor zoom & pan window!
    if args.out is None:
        run_interactive(reel)
        return

    out_path = args.out
    total_frames = int(round(DURATION * args.fps))
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(args.fps), "-i", "-",
        "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-crf", "16", "-preset", "veryfast", "-movflags", "+faststart",
        str(out_path),
    ]
    with subprocess.Popen(cmd, stdin=subprocess.PIPE) as proc:
        for i in range(total_frames):
            frame = reel.render_frame(i / args.fps)
            proc.stdin.write(frame.tobytes())
            if i % args.fps == 0:
                print(f"\r{i / args.fps:5.1f}/{DURATION:.1f} s", end="", flush=True)
    if proc.returncode:
        raise SystemExit("ffmpeg failed")
    print(f"\nwrote {out_path}")


if __name__ == "__main__":
    main()
