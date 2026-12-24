#!/usr/bin/env python3
# Copyright (c) 2026 ukk1019-yhat
# All rights reserved.
"""Crystal Castle: a golden seed awakens a glass castle and blooming garden over a reflective moat.

A 16.0 s seamless loop (9:16, 60 fps). Python, numpy, pygame-ce and GLSL through
moderngl (OpenGL 4.30), no 3D engine and no external assets.

  1. Awakening - A golden seed falls onto a dark stone courtyard; glowing vines branch
                 outward and raise a translucent glass castle spire.
  2. Bloom     - A pulse sweeps outward and glowing flowers bloom in concentric rings.
  3. Sky       - A second pulse lights warm amber windows in the castle towers, drifts
                 lanterns skyward, and wakes twinkling stars and moonlit clouds.
  4. Return    - The flowers and castle dissolve into golden pollen particles that swirl
                 back into the floating seed to loop seamlessly.

  python crystal_castle.py                              # smooth live preview (fast)
  python crystal_castle.py --quality high               # full 1080x1920 live preview
  python crystal_castle.py --snap 0,2.5,6.0,9.5,13.5    # save PNG snapshots
  python crystal_castle.py --video crystal_castle.mp4   # 60 fps MP4 (needs ffmpeg)
"""
import argparse
import math
import os
import subprocess
import time

import moderngl
import numpy as np
import pygame

# ── Config (adjusted by apply_quality) ────────────────────────────────────────
W, H, FPS = 540, 960, 60
FRAMES = 960                                    # 16.0 s seamless loop at 60 fps
T_END = FRAMES / FPS

# 4-beat timeline (seconds)
T_HIT = 0.65                                    # golden seed touches courtyard
T_RISE0, T_RISE1 = 0.90, 3.85                   # castle spire rises from the stone
T_PULSE1 = 4.00                                 # bloom wave sweeps outward
T_PULSE2 = 7.50                                 # sky/window pulse
T_FREE = 11.20                                  # flowers & castle start dissolving
T_GATHER = 12.15                                # golden pollen swirls back to seed
T_SEED_BACK = 14.60                             # seed solidifies
T_DROP = T_END - 0.50                           # seed drops again for seamless loop

TAN, SHIFT = 0.48, 0.08
SEED_HIGH = 1.65
SEED_LOW = 0.22

# Quality-scaled counts
VINE_PTS = 18000
CASTLE_POLLEN = 18000
FLOWER_COUNT = 240
GRAINS_PER_FLOWER = 55
LANTERN_COUNT = 26
FIREFLY_COUNT = 95
PETAL_COUNT = 120


def apply_quality(quality):
    """Configure resolution, MSAA, and particle density."""
    global W, H, VINE_PTS, CASTLE_POLLEN, FLOWER_COUNT, GRAINS_PER_FLOWER
    global LANTERN_COUNT, FIREFLY_COUNT, PETAL_COUNT
    if quality == "fast":
        W, H = 540, 960
        VINE_PTS = 16000
        CASTLE_POLLEN = 14000
        FLOWER_COUNT = 220
        GRAINS_PER_FLOWER = 50
        LANTERN_COUNT = 26
        FIREFLY_COUNT = 90
        PETAL_COUNT = 110
        return 2
    W, H = 1080, 1920
    VINE_PTS = 48000
    CASTLE_POLLEN = 50000
    FLOWER_COUNT = 460
    GRAINS_PER_FLOWER = 110
    LANTERN_COUNT = 42
    FIREFLY_COUNT = 180
    PETAL_COUNT = 240
    return 8


# ── Math & Timeline Helpers ───────────────────────────────────────────────────
def unit(v):
    n = np.linalg.norm(v)
    return v / (n if n > 1e-9 else 1.0)


def ease(a, b, x):
    k = np.clip((x - a) / max(b - a, 1e-6), 0.0, 1.0)
    return float(k * k * (3.0 - 2.0 * k))


def curve(t, *kv):
    """Smooth monotone Hermite interpolation through (time, value) keys."""
    x, y = np.array(kv, float).T
    if not x[0] < t < x[-1]:
        return float(y[0 if t <= x[0] else -1])
    h = np.diff(x)
    d = np.diff(y) / h
    p = np.maximum(d[:-1] * d[1:], 0.0)
    q = d[:-1] + d[1:] + (p == 0.0)
    m = np.zeros(len(x))
    m[1:-1] = 2.0 * p / q
    i = np.searchsorted(x, t, "right") - 1
    s = (t - x[i]) / h[i]
    u, v = m[i] * h[i], m[i + 1] * h[i]
    e = y[i + 1] - y[i]
    r = u + v - 2.0 * e
    return float(y[i] + s * (u + s * (e - u - r + s * r)))


def camera(t):
    """Smooth keyframed orbit using monotone Hermite curves."""
    # Seamless circular azimuth with gentle extra arc during Beat 2/3
    az = (
        0.55 * math.sin(2.0 * math.pi * t / T_END)
        + curve(t, (0.0, 0.0), (4.0, -0.35), (8.2, 0.25), (12.0, 0.05), (T_END, 0.0))
    )
    el = math.radians(curve(
        t,
        (0.0, 18.0), (2.2, 14.0), (5.5, 11.5), (8.8, 7.5), (12.6, 15.0), (T_END, 18.0)
    ))
    dist = curve(
        t,
        (0.0, 6.2), (2.6, 5.7), (5.6, 6.5), (9.0, 7.3), (12.8, 6.2), (T_END, 6.2)
    )
    target_y = curve(
        t,
        (0.0, 1.35), (3.0, 1.50), (6.0, 1.40), (9.2, 1.85), (12.6, 1.40), (T_END, 1.35)
    )
    # Subtle impact jolt when seed hits courtyard
    q = t - T_HIT
    jolt = 0.035 * math.exp(-q / 0.14) * math.cos(q * 32.0) if 0.0 < q < 1.2 else 0.0
    at = np.array([0.0, target_y + jolt, 0.0])
    eye = at + dist * np.array([
        math.sin(az) * math.cos(el),
        math.sin(el),
        math.cos(az) * math.cos(el),
    ])
    w = unit(at - eye)
    u = unit(np.cross(w, np.array([0.0, 1.0, 0.0])))
    v = np.cross(u, w)
    return eye, w, u, v


def view_proj(eye, w, u, v, mirror=False):
    """Build a 4x4 column-major clip-space matrix matching the GLSL shaders."""
    m = np.zeros((4, 4), dtype="f4")
    asp = W / H
    # When mirroring across y=0, flip Y before camera transform
    if mirror:
        u_m = np.array([u[0], -u[1], u[2]])
        v_m = np.array([v[0], -v[1], v[2]])
        w_m = np.array([w[0], -w[1], w[2]])
    else:
        u_m, v_m, w_m = u, v, w
    near, far = 0.2, 80.0
    sx = 1.0 / (asp * TAN)
    sy = 1.0 / TAN
    m[0, :3] = u_m * sx
    m[0, 3] = -np.dot(u_m, eye) * sx
    m[1, :3] = v_m * sy + w_m * SHIFT
    m[1, 3] = -np.dot(v_m, eye) * sy - np.dot(w_m, eye) * SHIFT
    m[2, :3] = w_m * (far + near) / (far - near)
    m[2, 3] = -np.dot(w_m, eye) * (far + near) / (far - near) - 2.0 * far * near / (far - near)
    m[3, :3] = w_m
    m[3, 3] = -np.dot(w_m, eye)
    return m.T.copy()  # OpenGL column-major


def seed_pos(t):
    """Seamless vertical motion of the golden seed."""
    if t < T_HIT:
        k = (t / T_HIT) ** 2
        return np.array([0.0, SEED_HIGH * (1.0 - k) + SEED_LOW * k, 0.0], dtype="f4")
    if t < T_DROP:
        # Rise gently while hovering at heart of castle, bob softly
        bob = 0.06 * math.sin(2.0 * math.pi * (t - T_HIT) / 4.0)
        y = curve(
            t,
            (T_HIT, SEED_LOW),
            (1.6, 0.72),
            (4.0, 0.90),
            (11.0, 0.95),
            (13.6, 1.38),
            (T_DROP, SEED_HIGH),
        ) + bob
        return np.array([0.0, y, 0.0], dtype="f4")
    # Hold at top seamlessly into t=0
    k = ease(T_DROP, T_END, t)
    y = SEED_HIGH + 0.03 * math.sin(k * math.pi)
    return np.array([0.0, y, 0.0], dtype="f4")


# ── Procedural Geometry Builders ──────────────────────────────────────────────
def add_tri(out, a, b, c, mat_id, u=0.0, v=0.0):
    """Append a triangle with flat normal and material flag.
    mat_id: 0 = stone wall, 1 = glass spire/roof, 2 = warm window, 3 = trim/gate
    """
    n = np.cross(b - a, c - a)
    ln = np.linalg.norm(n)
    if ln < 1e-7:
        return
    n = n / ln
    for p in (a, b, c):
        out.append([p[0], p[1], p[2], n[0], n[1], n[2], mat_id, u])


def add_quad(out, a, b, c, d, mat_id, u=0.0):
    add_tri(out, a, b, c, mat_id, u)
    add_tri(out, a, c, d, mat_id, u)


def add_box(out, cx, y0, cz, sx, sy, sz, mat_id):
    x0, x1 = cx - sx * 0.5, cx + sx * 0.5
    z0, z1 = cz - sz * 0.5, cz + sz * 0.5
    y1 = y0 + sy
    p000 = np.array([x0, y0, z0])
    p100 = np.array([x1, y0, z0])
    p101 = np.array([x1, y0, z1])
    p001 = np.array([x0, y0, z1])
    p010 = np.array([x0, y1, z0])
    p110 = np.array([x1, y1, z0])
    p111 = np.array([x1, y1, z1])
    p011 = np.array([x0, y1, z1])
    add_quad(out, p001, p101, p111, p011, mat_id)  # front
    add_quad(out, p100, p000, p010, p110, mat_id)  # back
    add_quad(out, p000, p001, p011, p010, mat_id)  # left
    add_quad(out, p101, p100, p110, p111, mat_id)  # right
    add_quad(out, p011, p111, p110, p010, mat_id)  # top


def add_prism(out, cx, y0, cz, r0, r1, h, sides, mat_id, rot=0.0):
    """Add a polygonal tower shaft or tapered turret."""
    y1 = y0 + h
    pts0, pts1 = [], []
    for k in range(sides):
        a = rot + k * math.tau / sides
        pts0.append(np.array([cx + math.cos(a) * r0, y0, cz + math.sin(a) * r0]))
        pts1.append(np.array([cx + math.cos(a) * r1, y1, cz + math.sin(a) * r1]))
    for k in range(sides):
        n = (k + 1) % sides
        add_quad(out, pts0[k], pts0[n], pts1[n], pts1[k], mat_id, k / sides)
    if r1 > 1e-4:
        top = np.array([cx, y1, cz])
        for k in range(sides):
            n = (k + 1) % sides
            add_tri(out, pts1[k], pts1[n], top, mat_id, k / sides)


def add_spire(out, cx, y0, cz, r, h, sides, mat_id, rot=0.0):
    apex = np.array([cx, y0 + h, cz])
    pts = [np.array([cx + math.cos(rot + k * math.tau / sides) * r, y0,
                     cz + math.sin(rot + k * math.tau / sides) * r]) for k in range(sides)]
    for k in range(sides):
        n = (k + 1) % sides
        add_tri(out, pts[k], pts[n], apex, mat_id, k / sides)


def build_castle():
    """Build a faceted glass/stone castle with 4 corner towers, central keep, battlements & warm windows."""
    tris = []
    # Stone courtyard plinth / dais
    add_prism(tris, 0.0, 0.0, 0.0, 1.38, 1.28, 0.14, 16, 0)

    # Central keep (tall faceted glass-stone core)
    add_prism(tris, 0.0, 0.14, 0.0, 0.56, 0.50, 1.55, 8, 1, rot=math.pi / 8)
    # Keep upper collar & battlements
    add_prism(tris, 0.0, 1.66, 0.0, 0.55, 0.58, 0.10, 8, 0, rot=math.pi / 8)
    for k in range(8):
        a = k * math.tau / 8 + math.pi / 8
        add_box(tris, math.cos(a) * 0.52, 1.76, math.sin(a) * 0.52, 0.12, 0.12, 0.12, 0)
    # Tall central glass spire
    add_spire(tris, 0.0, 1.76, 0.0, 0.50, 1.42, 8, 1, rot=math.pi / 8)
    # Upper glowing crystal finial
    add_spire(tris, 0.0, 3.12, 0.0, 0.09, 0.24, 6, 2)
    add_prism(tris, 0.0, 3.00, 0.0, 0.05, 0.09, 0.12, 6, 2)

    # Keep warm windows (around all 4 faces, 2 tiers)
    for yw in (0.85, 1.28):
        for k in range(4):
            a = k * math.pi / 2 + math.pi / 4
            wx, wz = math.cos(a) * 0.50, math.sin(a) * 0.50
            add_box(tris, wx, yw, wz, 0.13, 0.24, 0.13, 2)

    # Grand arched front gatehouse (+Z facing)
    add_box(tris, 0.0, 0.14, 0.62, 0.54, 0.62, 0.30, 0)
    add_box(tris, 0.0, 0.14, 0.77, 0.26, 0.42, 0.06, 2)  # warm glowing doorway
    for gx in (-0.22, 0.0, 0.22):
        add_box(tris, gx, 0.76, 0.70, 0.10, 0.10, 0.12, 0)

    # 4 corner towers with glass roofs & warm windows
    tower_r = 0.92
    for idx in range(4):
        a = idx * math.pi / 2 + math.pi / 4
        tx, tz = math.cos(a) * tower_r, math.sin(a) * tower_r
        th = 1.22 if idx % 2 == 0 else 1.12
        # Tower stone/glass shaft
        add_prism(tris, tx, 0.14, tz, 0.24, 0.21, th, 8, 0)
        # Crown ring
        add_prism(tris, tx, 0.14 + th, tz, 0.25, 0.27, 0.08, 8, 0)
        # Translucent glass cone roof
        add_spire(tris, tx, 0.22 + th, tz, 0.27, 0.72, 8, 1)
        # Glowing turret window facing outward
        wx, wz = tx + math.cos(a) * 0.20, tz + math.sin(a) * 0.20
        add_box(tris, wx, 0.14 + th * 0.62, wz, 0.09, 0.19, 0.09, 2)
        add_box(tris, wx, 0.14 + th * 0.30, wz, 0.08, 0.14, 0.08, 2)

    # Curtain walls connecting the 4 corner towers
    for idx in range(4):
        a0 = idx * math.pi / 2 + math.pi / 4
        a1 = ((idx + 1) % 4) * math.pi / 2 + math.pi / 4
        p0 = np.array([math.cos(a0) * tower_r, 0.0, math.sin(a0) * tower_r])
        p1 = np.array([math.cos(a1) * tower_r, 0.0, math.sin(a1) * tower_r])
        for s in np.linspace(0.22, 0.78, 5):
            pm = p0 * (1.0 - s) + p1 * s
            add_box(tris, pm[0], 0.14, pm[2], 0.26, 0.64, 0.22, 0)
        # Battlements along wall top
        for s in np.linspace(0.26, 0.74, 4):
            pm = p0 * (1.0 - s) + p1 * s
            add_box(tris, pm[0], 0.78, pm[2], 0.10, 0.10, 0.10, 0)

    # Tiny flanking glass spirelets on keep shoulders
    for k in range(4):
        a = k * math.pi / 2
        sx, sz = math.cos(a) * 0.48, math.sin(a) * 0.48
        add_prism(tris, sx, 1.0, sz, 0.09, 0.08, 0.75, 6, 1)
        add_spire(tris, sx, 1.75, sz, 0.10, 0.46, 6, 1)

    return np.array(tris, dtype="f4")


def build_seed():
    """Faceted golden crystal octahedron for the seed."""
    tris = []
    add_spire(tris, 0.0, 0.0, 0.0, 0.16, 0.28, 6, 2)
    # Bottom half
    apex = np.array([0.0, -0.24, 0.0])
    pts = [np.array([math.cos(k * math.tau / 6) * 0.16, 0.0,
                     math.sin(k * math.tau / 6) * 0.16]) for k in range(6)]
    for k in range(6):
        n = (k + 1) % 6
        add_tri(tris, pts[n], pts[k], apex, 2, k / 6)
    return np.array(tris, dtype="f4")


def sample_castle_pollen(tris, count, seed=17):
    """Sample glowing pollen positions on the castle surface with seed target."""
    g = np.random.default_rng(seed)
    T = tris.reshape(-1, 3, 8)
    A, B, C = T[:, 0, :3], T[:, 1, :3], T[:, 2, :3]
    areas = np.linalg.norm(np.cross(B - A, C - A), axis=1)
    probs = areas / areas.sum()
    idx = g.choice(len(T), count, p=probs)
    w = g.dirichlet((1.0, 1.0, 1.0), count)
    pos = (T[idx, :, :3] * w[:, :, None]).sum(axis=1)
    mat = T[idx, 0, 6]
    # Target point on the seed sphere
    u = g.normal(0.0, 1.0, (count, 3))
    u = u / (np.linalg.norm(u, axis=1, keepdims=True) + 1e-6) * g.uniform(0.03, 0.16, (count, 1))
    # Dissolve time: top-down + noise
    free = T_FREE + 0.15 + np.clip(pos[:, 1] / 3.4, 0.0, 1.0) * 0.85 + g.uniform(0.0, 0.45, count)
    # Color hint (0 = gold, 1 = cyan-ice)
    tint = np.where(mat == 2, 0.1, np.where(mat == 1, 0.85, 0.55)) + g.uniform(-0.1, 0.1, count)
    rand = g.random((count, 2))
    return np.column_stack([pos, free, u, tint, rand[:, 0], rand[:, 1]]).astype("f4")


def build_vines(count, seed=9):
    """Glowing emerald-and-gold vines branching outward across the courtyard."""
    g = np.random.default_rng(seed)
    pts = []
    segs = []

    def grow(p, angle, length, depth, t0):
        steps = 6 if depth == 0 else 4
        q = p.copy()
        for i in range(steps):
            a2 = angle + g.uniform(-0.22, 0.22)
            step_len = length / steps
            e = q + np.array([math.cos(a2), math.sin(a2)]) * step_len
            segs.append((q, e, t0 + i * step_len * 0.45, t0 + (i + 1) * step_len * 0.45, depth))
            if depth < 2 and i >= 1 and g.random() < 0.72:
                side = -1.0 if g.random() < 0.5 else 1.0
                grow(e, a2 + side * g.uniform(0.65, 1.15), length * 0.52, depth + 1, t0 + (i + 1) * step_len * 0.45)
            q = e

    base_a = g.uniform(0.0, math.tau)
    for k in range(12):
        a = base_a + k * math.tau / 12.0 + g.uniform(-0.15, 0.15)
        start = np.array([math.cos(a) * 1.12, math.sin(a) * 1.12])
        grow(start, a, g.uniform(0.95, 1.45), 0, 0.0)

    lengths = np.array([np.linalg.norm(s[1] - s[0]) for s in segs])
    per_seg = np.maximum(8, (lengths / lengths.sum() * count).astype(int))
    for (p0, p1, t0, t1, depth), n in zip(segs, per_seg):
        f = g.random(n)
        spread = g.normal(0.0, 0.008 if depth == 0 else 0.012, (n, 2))
        xy = p0[None] + (p1 - p0)[None] * f[:, None] + spread
        arr = t0 + (t1 - t0) * f
        y = np.full(n, 0.015) + g.uniform(0.0, 0.018, n)
        hue = np.full(n, 0.15 if depth == 0 else 0.55) + g.uniform(-0.08, 0.08, n)
        pts.append(np.column_stack([xy[:, 0], y, xy[:, 1], arr, np.full(n, depth), hue]))
    return np.concatenate(pts).astype("f4")


def build_garden_flowers(flower_count, grains_per, seed=31):
    """Concentric blooming flowers on the outer courtyard garden ring."""
    g = np.random.default_rng(seed)
    flowers = []
    tries = 0
    while len(flowers) < flower_count and tries < flower_count * 120:
        tries += 1
        # Courtyard garden ring (outside castle walls r>1.42, inside stone island r<2.62)
        # plus floating lily-blossoms just across the moat edge (r 2.75..3.9)
        if g.random() < 0.72:
            r = 1.44 + 1.15 * (g.random() ** 0.75)
            y_base = 0.02
        else:
            r = 2.75 + 1.35 * (g.random() ** 0.85)
            y_base = 0.005
        a = g.uniform(0.0, math.tau)
        # Keep small walkway clear in front of front gate (+Z)
        x, z = r * math.sin(a), r * math.cos(a)
        if z > 1.0 and abs(x) < 0.28 and r < 2.6:
            continue
        size = g.uniform(0.075, 0.145) * (1.0 if r < 2.6 else 1.2)
        flowers.append((x, y_base, z, r, size, g.integers(0, 6)))

    # Sort by radius so concentric wave feels crisp
    flowers.sort(key=lambda f: f[3])

    # Build particle buffer for all flowers
    palette = np.array([
        [1.00, 0.42, 0.62],  # rose pink
        [1.00, 0.82, 0.30],  # marigold gold
        [0.72, 0.48, 1.00],  # lavender
        [0.36, 0.88, 1.00],  # sky cyan
        [1.00, 0.56, 0.28],  # coral
        [1.00, 0.96, 0.88],  # moonlight white
    ], dtype="f4")

    rows = []
    for x, yb, z, r, size, cidx in flowers:
        born = T_PULSE1 + (r - 1.1) * 0.62 + g.uniform(0.0, 0.22)
        free = T_FREE + (1.0 - min(r / 4.2, 1.0)) * 0.65 + g.uniform(0.0, 0.35)
        col = palette[cidx]
        # 5-6 petals per blossom + warm core
        petals = int(g.integers(5, 7))
        rot0 = g.uniform(0.0, math.tau)
        for i in range(grains_per):
            if i < grains_per * 0.20:
                # Golden glowing core
                rr = g.uniform(0.0, size * 0.24)
                aa = g.uniform(0.0, math.tau)
                px = x + math.cos(aa) * rr
                pz = z + math.sin(aa) * rr
                py = yb + size * 0.42 + g.uniform(-0.01, 0.025)
                c = np.array([1.35, 0.90, 0.32], dtype="f4")
            else:
                # Petal arc
                pk = i % petals
                pa = rot0 + pk * math.tau / petals + g.uniform(-0.24, 0.24)
                pr = size * (0.28 + 0.72 * (g.random() ** 0.7))
                px = x + math.cos(pa) * pr
                pz = z + math.sin(pa) * pr
                py = yb + size * (0.34 + 0.38 * (pr / size)) + g.uniform(-0.01, 0.02)
                c = col * (0.75 + 0.45 * (pr / size))
            # Seed vortex target
            u = g.normal(0.0, 1.0, 3)
            u = u / (np.linalg.norm(u) + 1e-6) * g.uniform(0.04, 0.17)
            rows.append([px, py, pz, born, c[0], c[1], c[2], free, u[0], u[1], u[2], g.random()])

    return np.array(rows, dtype="f4")


# ── Shaders (all SSBOs use std430) ────────────────────────────────────────────
QUAD_VS = '''#version 430
out vec2 uv;
void main() {
    vec2 p = vec2(gl_VertexID & 1, gl_VertexID >> 1) * 2.0;
    uv = p;
    gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
'''

WORLD_FS = '''#version 430
in vec2 uv;
out vec4 o;
uniform vec3 EYE, CW_, CU, CV;
uniform float ASP, TF, SHY, T, SKY_WAKE, WIN_GLOW, PULSE1_R, PULSE1_A, PULSE2_R, PULSE2_A;

float h2(vec2 p) {
    vec3 q = fract(vec3(p.xyx) * 0.1031);
    q += dot(q, q.yzx + 33.33);
    return fract((q.x + q.y) * q.z);
}
float vn(vec2 p) {
    vec2 i = floor(p), f = fract(p);
    f = f * f * (3.0 - 2.0 * f);
    return mix(mix(h2(i), h2(i + vec2(1, 0)), f.x),
               mix(h2(i + vec2(0, 1)), h2(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {
    float s = 0.0, a = 0.5;
    mat2 m = mat2(0.8, 0.6, -0.6, 0.8);
    for (int i = 0; i < 4; i++) {
        s += a * vn(p);
        p = m * p * 2.03 + 1.7;
        a *= 0.5;
    }
    return s;
}

vec3 sky_col(vec3 d, float with_stars) {
    float h = clamp(d.y, 0.0, 1.0);
    // Deep linear twilight gradient (rich midnight blue -> subtle indigo horizon)
    vec3 zenith = vec3(0.0008, 0.0020, 0.0095);
    vec3 mid = vec3(0.0032, 0.0075, 0.0260);
    vec3 horizon = mix(vec3(0.009, 0.015, 0.042), vec3(0.024, 0.014, 0.038), SKY_WAKE * 0.65);
    vec3 c = mix(horizon, mid, smoothstep(0.0, 0.25, h));
    c = mix(c, zenith, smoothstep(0.20, 0.78, h));

    // Moonlit clouds (seamless drift using cos/sin loop angle)
    float ang = T * 6.2831853 / 16.0;
    if (d.y > 0.01) {
        vec2 cuv = d.xz / (d.y + 0.22) * 1.5 + vec2(cos(ang) * 0.28, sin(ang) * 0.18);
        float cl = smoothstep(0.48, 0.80, fbm(cuv));
        float cloud_fade = smoothstep(0.02, 0.16, d.y) * smoothstep(0.95, 0.35, d.y);
        vec3 cl_col = mix(vec3(0.006, 0.012, 0.028), vec3(0.042, 0.062, 0.115), SKY_WAKE * 0.75 + 0.25);
        c = mix(c, cl_col, cl * cloud_fade * (0.35 + 0.55 * SKY_WAKE));
    }

    // Moon & soft halo
    vec3 moon_dir = normalize(vec3(-0.32, 0.20, -0.92));
    float md = dot(d, moon_dir);
    c += vec3(0.85, 0.96, 1.35) * smoothstep(0.9988, 0.9994, md) * 2.2;
    c += vec3(0.055, 0.085, 0.165) * pow(max(md, 0.0), 22.0) * (0.55 + 0.45 * SKY_WAKE);

    // Twinkling stars
    if (with_stars > 0.5 && d.y > 0.04) {
        float az = atan(d.x, -d.z);
        for (int k = 0; k < 2; k++) {
            float sc = k == 0 ? 58.0 : 120.0;
            vec2 g = vec2(az, d.y) * sc;
            vec2 i = floor(g), f = fract(g) - 0.5;
            float r = h2(i + float(k) * 29.0);
            float thresh = k == 0 ? 0.965 : 0.930;
            if (r > thresh) {
                vec2 off = (vec2(h2(i + 3.0), h2(i + 7.0)) - 0.5) * 0.5;
                float twinkle = 0.5 + 0.5 * sin(ang * (2.0 + floor(r * 5.0)) + r * 40.0);
                float sp = exp(-dot(f - off, f - off) / 0.008) * twinkle;
                vec3 sc_col = mix(vec3(0.65, 0.85, 1.25), vec3(1.25, 0.94, 0.65), h2(i + 13.0));
                c += sc_col * sp * (0.28 + 0.95 * SKY_WAKE) * smoothstep(0.04, 0.16, d.y) * (k == 0 ? 0.95 : 0.45);
            }
        }
    }

    // Distant hills & dense silhouetted pines along horizon
    float az = atan(d.x, -d.z);
    float hill = 0.022 + 0.048 * fbm(vec2(az * 3.0 + 1.4, 2.0));
    if (d.y < hill) {
        c = mix(vec3(0.0020, 0.0042, 0.011), vec3(0.0048, 0.0095, 0.022), smoothstep(0.0, hill, d.y));
    }
    // Layered pine tree silhouettes
    for (int k = 0; k < 2; k++) {
        float fr = k == 0 ? 95.0 : 140.0;
        float tree_id = floor(az * fr);
        float tx = fract(az * fr) - 0.5;
        float r = h2(vec2(tree_id, 9.0 + float(k) * 7.0));
        if (r > 0.25) {
            float th = (k == 0 ? 0.022 : 0.015) * (0.5 + 0.9 * r);
            float base = 0.014 + 0.022 * fbm(vec2(tree_id / fr * 4.5, 3.0));
            float ty = (d.y - base) / max(th, 1e-4);
            if (ty >= 0.0 && ty <= 1.0 && abs(tx) < (1.0 - ty) * 0.42) {
                c = k == 0 ? vec3(0.0010, 0.0022, 0.0062) : vec3(0.0006, 0.0012, 0.0038);
            }
        }
    }
    return c;
}

void main() {
    vec2 p = uv * 2.0 - 1.0;
    vec3 d = normalize(CW_ + CU * p.x * ASP * TF + CV * (p.y - SHY) * TF);
    if (d.y >= 0.0) {
        o = vec4(sky_col(d, 1.0), 1.0);
        return;
    }
    float t = -EYE.y / min(d.y, -1e-4);
    vec3 hit = EYE + d * t;
    float r = length(hit.xz);

    // Dark stone courtyard island (r < 2.65)
    if (r < 2.65) {
        float tiles = vn(hit.xz * 4.5) * 0.55 + vn(hit.xz * 12.0) * 0.45;
        float edge = smoothstep(2.65, 2.38, r);
        vec3 stone = vec3(0.0045, 0.0065, 0.0135) * (0.55 + 0.85 * tiles);
        // Subtle radial paving rings
        float ring_line = smoothstep(0.025, 0.0, abs(fract(r * 1.25) - 0.5) - 0.47);
        stone += vec3(0.007, 0.010, 0.018) * ring_line;
        // Castle warm glow spilling onto courtyard
        stone += vec3(0.18, 0.08, 0.025) * WIN_GLOW * exp(-r * r * 0.55);
        // Pulse rings sweeping outward
        float p1 = exp(-pow((r - PULSE1_R) / 0.18, 2.0)) * PULSE1_A;
        float p2 = exp(-pow((r - PULSE2_R) / 0.24, 2.0)) * PULSE2_A;
        stone += vec3(0.16, 0.82, 0.78) * p1 * 0.90;
        stone += vec3(1.05, 0.58, 0.18) * p2 * 0.80;
        // Soft stone rim border
        stone = mix(vec3(0.012, 0.018, 0.032), stone, edge);
        o = vec4(stone, 1.0);
        return;
    }

    // Reflective moat water with subtle concentric ripples
    float rip = sin(r * 14.0 - T * 2.5) * 0.008 * exp(-(r - 2.65) * 0.35);
    vec2 wn = vec2(vn(hit.xz * 1.8 + T * 0.08) - 0.5, vn(hit.xz * 1.8 - T * 0.06 + 5.0) - 0.5) * 0.030;
    vec3 rd = normalize(vec3(d.x + wn.x + rip, -d.y, d.z + wn.y));
    float fres = 0.16 + 0.68 * pow(1.0 - abs(d.y), 3.0);
    vec3 refl = sky_col(rd, 0.4) * fres;
    vec3 water = vec3(0.0014, 0.0040, 0.0115) + refl * 0.92;
    // Pulse rings traveling across the moat
    float p1 = exp(-pow((r - PULSE1_R) / 0.22, 2.0)) * PULSE1_A;
    float p2 = exp(-pow((r - PULSE2_R) / 0.32, 2.0)) * PULSE2_A;
    water += vec3(0.14, 0.78, 0.85) * p1 * 0.80;
    water += vec3(1.05, 0.60, 0.20) * p2 * 0.72;
    // Shore edge glow
    float bank = exp(-(r - 2.65) * 0.35);
    water += vec3(0.008, 0.018, 0.038) * bank * 0.35;
    o = vec4(water, 1.0);
}
'''

CASTLE_VS = '''#version 430
in vec3 pos;
in vec3 nrm;
in float mat;
in float uvx;
uniform mat4 VP;
uniform float RISE, MIRROR;
out vec3 v_pos;
out vec3 v_nrm;
out float v_mat;
void main() {
    vec3 p = pos;
    // Rise smoothly from beneath the courtyard stone
    p.y = p.y * RISE - (1.0 - RISE) * 0.15;
    v_pos = p;
    v_nrm = nrm;
    v_mat = mat;
    if (MIRROR > 0.5) p.y = -p.y;
    gl_Position = VP * vec4(p, 1.0);
}
'''

CASTLE_FS = '''#version 430
in vec3 v_pos;
in vec3 v_nrm;
in float v_mat;
out vec4 o;
uniform vec3 EYE;
uniform float ALPHA, WIN_GLOW, MIRROR, SKY_WAKE, T;

const vec3 KEY = normalize(vec3(-0.45, 0.72, 0.52));

void main() {
    if (v_pos.y < 0.005) discard;
    vec3 N = normalize(v_nrm);
    vec3 V = normalize(EYE - v_pos);
    float ndv = abs(dot(N, V));
    float fres = pow(1.0 - ndv, 3.2);
    float diff = max(dot(N, KEY) * 0.5 + 0.5, 0.0);
    float spec = pow(max(dot(reflect(-KEY, N), V), 0.0), 48.0);

    vec3 c;
    float a;
    if (v_mat > 1.5 && v_mat < 2.5) {
        // Warm amber glowing windows / doorway / finial
        float flick = 0.88 + 0.12 * sin(T * 5.2 + v_pos.x * 7.0 + v_pos.y * 4.0);
        c = mix(vec3(0.08, 0.12, 0.24), vec3(1.85, 0.92, 0.30) * flick, WIN_GLOW);
        a = mix(0.65, 0.98, WIN_GLOW);
    } else if (v_mat > 0.5 && v_mat < 1.5) {
        // Translucent faceted glass spire/walls
        vec3 base = mix(vec3(0.10, 0.30, 0.58), vec3(0.24, 0.62, 0.88), diff);
        vec3 warm_bounce = vec3(1.0, 0.58, 0.24) * WIN_GLOW * 0.28 * exp(-abs(v_pos.y - 1.1) * 0.9);
        c = base + warm_bounce + vec3(0.65, 0.92, 1.25) * fres * 0.95 + vec3(0.85, 0.95, 1.1) * spec * 0.85;
        a = clamp(0.42 + 0.48 * fres + 0.18 * spec, 0.0, 0.94);
    } else {
        // Dark twilight carved stone
        vec3 stone = vec3(0.075, 0.095, 0.145) * (0.45 + 0.85 * diff);
        stone += vec3(0.42, 0.24, 0.10) * WIN_GLOW * 0.35 * exp(-length(v_pos.xz) * 0.8);
        c = stone + vec3(0.32, 0.50, 0.78) * fres * 0.45 + vec3(0.55, 0.70, 0.95) * spec * 0.25;
        a = 0.92;
    }

    if (MIRROR > 0.5) {
        float fade = exp(-v_pos.y * 0.48) * 0.40;
        c *= fade;
        a *= fade;
    }
    a *= ALPHA;
    if (a < 0.01) discard;
    o = vec4(c * a, a);
}
'''

SEED_VS = '''#version 430
in vec3 pos;
in vec3 nrm;
uniform mat4 VP;
uniform vec3 SEED_POS;
uniform float SPIN, SCALE;
out vec3 v_nrm;
out vec3 v_pos;
void main() {
    float c = cos(SPIN), s = sin(SPIN);
    mat3 R = mat3(c, 0, -s, 0, 1, 0, s, 0, c);
    vec3 p = R * (pos * SCALE) + SEED_POS;
    v_nrm = R * nrm;
    v_pos = p;
    gl_Position = VP * vec4(p, 1.0);
}
'''

SEED_FS = '''#version 430
in vec3 v_nrm;
in vec3 v_pos;
out vec4 o;
uniform vec3 EYE;
uniform float GLOW;
void main() {
    vec3 N = normalize(v_nrm);
    vec3 V = normalize(EYE - v_pos);
    float fres = pow(1.0 - abs(dot(N, V)), 2.2);
    vec3 c = mix(vec3(1.15, 0.55, 0.14), vec3(1.85, 1.38, 0.62), fres) * GLOW;
    o = vec4(c, 0.96);
}
'''

VINE_VS = '''#version 430
in vec3 pos;
in float arr;
in float depth;
in float hue;
uniform mat4 VP;
uniform float GROW, FADE;
out vec3 col;
void main() {
    float dt = GROW - arr;
    if (dt < 0.0 || FADE <= 0.01) {
        gl_Position = vec4(9.0);
        gl_PointSize = 0.0;
        return;
    }
    float tip = exp(-dt * 4.5);
    vec3 c_emerald = vec3(0.14, 0.85, 0.56);
    vec3 c_gold = vec3(1.35, 0.96, 0.34);
    col = mix(c_emerald, c_gold, clamp(hue + tip * 0.85, 0.0, 1.0)) * (0.45 + 1.45 * tip) * FADE;
    gl_Position = VP * vec4(pos, 1.0);
    gl_PointSize = depth < 0.5 ? 4.2 : 3.2;
}
'''

POINT_FS = '''#version 430
in vec3 col;
out vec4 o;
void main() {
    vec2 p = (gl_PointCoord - 0.5) * 2.0;
    float d = dot(p, p);
    if (d > 1.0) discard;
    o = vec4(col * exp(-d * 3.0), 1.0);
}
'''

POLLEN_VS = '''#version 430
in vec3 pos;
in float free_t;
in vec3 goal;
in float tint;
in vec2 rnd;
uniform mat4 VP;
uniform vec3 SEED_POS;
uniform float T, ALPHA, MIRROR;
out vec3 col;
const float PI = 3.14159265;
void main() {
    // Only appear once the castle begins dissolving (or during gathering swirl)
    float age = T - free_t;
    if (age < 0.0 || ALPHA <= 0.01) {
        gl_Position = vec4(9.0);
        gl_PointSize = 0.0;
        return;
    }
    vec3 p = pos;
    float drift = 1.0 - exp(-age * 1.6);
    p += vec3(sin(T * 2.0 + rnd.x * 20.0) * 0.14, 0.25 + rnd.y * 0.35, cos(T * 1.8 + rnd.y * 20.0) * 0.14) * drift;

    // Swirl back to floating seed
    float t1 = mix(14.0, 15.15, rnd.x);
    float t0 = max(12.15, t1 - 1.7);
    float x = clamp((T - t0) / (t1 - t0), 0.0, 1.0);
    float e = x * x * x * (x * (6.0 * x - 15.0) + 10.0);
    if (x > 0.0) {
        vec3 target = SEED_POS + goal;
        vec3 a = p - SEED_POS;
        vec3 b = target - SEED_POS;
        float ra = length(a.xz), rb = length(b.xz);
        float fa = atan(a.z, a.x), fb = atan(b.z, b.x);
        float f = fa + (mod(fb - fa + PI, 2.0 * PI) - PI) * e + 2.2 * sin(PI * e);
        float r = mix(ra, rb, e);
        p = vec3(SEED_POS.x + r * cos(f), mix(p.y, target.y, e), SEED_POS.z + r * sin(f));
    }

    if (MIRROR > 0.5) p.y = -p.y;
    vec3 c_ice = vec3(0.35, 0.78, 1.25);
    vec3 c_gold = vec3(1.35, 0.78, 0.22);
    float k_gold = clamp(e * 0.9 + (1.0 - tint) * 0.65, 0.0, 1.0);
    float sparkle = 0.45 + 0.85 * pow(fract(rnd.x * 31.7 + T * 0.8), 6.0);
    col = mix(c_ice, c_gold, k_gold) * (0.14 + 0.20 * sparkle) * ALPHA * (MIRROR > 0.5 ? 0.30 : 1.0);
    gl_Position = VP * vec4(p, 1.0);
    gl_PointSize = mix(3.4, 5.2, e * (1.0 - e) * 4.0);
}
'''

FLOWER_VS = '''#version 430
struct FPart {
    vec4 pos_born;   // xyz, born
    vec4 col_free;   // rgb, free
    vec4 goal_rnd;   // xyz target on seed, rnd
};
layout(std430, binding = 0) buffer FBUF {
    FPart FP[];
};
uniform mat4 VP;
uniform vec3 SEED_POS;
uniform float T, MIRROR;
out vec3 col;
const float PI = 3.14159265;
void main() {
    FPart d = FP[gl_VertexID];
    float born = d.pos_born.w;
    float free_t = d.col_free.w;
    float grow = clamp((T - born) / 0.55, 0.0, 1.0);
    if (grow <= 0.0) {
        gl_Position = vec4(9.0);
        gl_PointSize = 0.0;
        return;
    }
    vec3 p = d.pos_born.xyz;
    float sway = sin(T * 1.9 + p.x * 3.1 + p.z * 2.7) * 0.018 * grow;
    p.x += sway;
    p.y *= 0.25 + 0.75 * grow;

    // Dissolve into golden pollen & swirl to seed
    float age = T - free_t;
    float k_gold = 0.0;
    float alpha = smoothstep(0.0, 0.25, grow);
    if (age > 0.0) {
        float drift = 1.0 - exp(-age * 1.8);
        p += vec3(sin(T * 2.2 + d.goal_rnd.w * 25.0) * 0.10, 0.22 * drift + 0.28 * age, cos(T * 1.9 + d.goal_rnd.w * 19.0) * 0.10) * drift;
        k_gold = clamp(age * 0.85, 0.0, 1.0);
    }
    float t1 = mix(13.8, 15.1, d.goal_rnd.w);
    float t0 = max(12.0, t1 - 1.75);
    float x = clamp((T - t0) / (t1 - t0), 0.0, 1.0);
    float e = x * x * x * (x * (6.0 * x - 15.0) + 10.0);
    if (x > 0.0) {
        vec3 target = SEED_POS + d.goal_rnd.xyz;
        vec3 a = p - SEED_POS;
        vec3 b = target - SEED_POS;
        float ra = length(a.xz), rb = length(b.xz);
        float fa = atan(a.z, a.x), fb = atan(b.z, b.x);
        float f = fa + (mod(fb - fa + PI, 2.0 * PI) - PI) * e + 1.8 * sin(PI * e);
        float r = mix(ra, rb, e);
        p = vec3(SEED_POS.x + r * cos(f), mix(p.y, target.y, e), SEED_POS.z + r * sin(f));
        k_gold = max(k_gold, e);
        alpha *= 1.0 - smoothstep(0.88, 1.0, x);
    }
    if (MIRROR > 0.5) {
        p.y = -p.y;
        alpha *= 0.36;
    }
    vec3 gold = vec3(1.25, 0.74, 0.20);
    col = mix(d.col_free.rgb, gold, k_gold) * (0.28 + 0.45 * exp(-max(grow - 0.1, 0.0) * 4.0)) * alpha;
    gl_Position = VP * vec4(p, 1.0);
    gl_PointSize = mix(3.4, 4.8, grow * (1.0 - e * 0.4));
}
'''

SPRITE_VS = '''#version 430
in vec4 pos_sz;   // xyz, size
in vec4 col_a;    // rgb, alpha
uniform mat4 VP;
out vec3 col;
void main() {
    if (col_a.a <= 0.01) {
        gl_Position = vec4(9.0);
        gl_PointSize = 0.0;
        return;
    }
    col = col_a.rgb * col_a.a;
    gl_Position = VP * vec4(pos_sz.xyz, 1.0);
    gl_PointSize = pos_sz.w;
}
'''

SPRITE_FS = '''#version 430
in vec3 col;
out vec4 o;
void main() {
    vec2 p = (gl_PointCoord - 0.5) * 2.0;
    float r2 = dot(p, p);
    if (r2 > 1.0) discard;
    float g = exp(-r2 * 3.8) + 0.30 * exp(-r2 * 1.2);
    o = vec4(col * g, 1.0);
}
'''

COPY_FS = '''#version 430
in vec2 uv;
uniform sampler2D S;
out vec4 o;
void main() { o = texture(S, uv); }
'''

DOWN_FS = '''#version 430
in vec2 uv;
uniform sampler2D S;
out vec4 o;
void main() {
    vec2 t = 1.0 / vec2(textureSize(S, 0));
    vec4 c = texture(S, uv) * 4.0;
    for (int i = 0; i < 4; i++) c += texture(S, uv + t * vec2(i & 1, i >> 1) * 2.0 - t);
    for (int i = 0; i < 4; i++) c += texture(S, uv + t * (vec2(i & 1, i >> 1) * 4.0 - 2.0)) * 0.5;
    o = c / 10.0;
}
'''

UP_FS = '''#version 430
in vec2 uv;
uniform sampler2D S, B;
uniform float K;
out vec4 o;
void main() {
    vec2 t = 1.0 / vec2(textureSize(S, 0));
    vec4 c = vec4(0.0);
    for (int y = -1; y < 2; y++)
        for (int x = -1; x < 2; x++)
            c += texture(S, uv + t * vec2(x, y)) * float((2 - abs(x)) * (2 - abs(y)));
    o = texture(B, uv) + c / 16.0 * K;
}
'''

FINAL_FS = '''#version 430
in vec2 uv;
uniform sampler2D S, B;
out vec4 o;
void main() {
    vec3 c = texture(S, uv).rgb * 1.22 + texture(B, uv).rgb * vec3(0.95, 0.92, 1.08) * 0.34;
    float m = max(c.r, max(c.g, c.b));
    vec2 v = uv - 0.5;
    // Filmic tone mapping preserving hue
    vec3 x = 1.0 - exp(-1.42 * c);
    vec3 h = c / max(m, 1e-4) * (1.0 - exp(-1.42 * m));
    c = mix(x, h, 0.45);
    c += vec3(0.0012, 0.0020, 0.0065) * (1.0 - 0.7 * dot(v, v));
    c *= 1.0 - 0.50 * dot(v, v);
    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    // Subtle anti-banding dither
    float d = (fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453) - 0.5) * 1.5 / 255.0;
    o = vec4(c + d, 1.0);
}
'''


# ── Scene Renderer ────────────────────────────────────────────────────────────
class Scene:
    def __init__(self, samples=2):
        c = self.ctx = moderngl.create_standalone_context(require=430)
        self.gpu = c.info["GL_RENDERER"]

        def prog(vs, fs):
            return c.program(vertex_shader=vs, fragment_shader=fs)

        self.p_world = prog(QUAD_VS, WORLD_FS)
        self.p_castle = prog(CASTLE_VS, CASTLE_FS)
        self.p_seed = prog(SEED_VS, SEED_FS)
        self.p_vine = prog(VINE_VS, POINT_FS)
        self.p_pollen = prog(POLLEN_VS, POINT_FS)
        self.p_flower = prog(FLOWER_VS, POINT_FS)
        self.p_sprite = prog(SPRITE_VS, SPRITE_FS)
        self.p_copy = prog(QUAD_VS, COPY_FS)
        self.p_down = prog(QUAD_VS, DOWN_FS)
        self.p_up = prog(QUAD_VS, UP_FS)
        self.p_final = prog(QUAD_VS, FINAL_FS)

        self.full = {p: c.vertex_array(p, []) for p in (self.p_world, self.p_copy, self.p_down, self.p_up, self.p_final)}

        # Build procedural geometry
        castle_tris = build_castle()
        self.v_castle = c.vertex_array(
            self.p_castle, [(c.buffer(castle_tris.tobytes()), "3f 3f 1f 4x", "pos", "nrm", "mat")]
        )
        seed_tris = build_seed()
        seed_v = np.ascontiguousarray(seed_tris[:, :6])
        self.v_seed = c.vertex_array(self.p_seed, [(c.buffer(seed_v.tobytes()), "3f 3f", "pos", "nrm")])

        # Vines
        vines = build_vines(VINE_PTS)
        self.v_vines = c.vertex_array(
            self.p_vine, [(c.buffer(vines.tobytes()), "3f 1f 1f 1f", "pos", "arr", "depth", "hue")]
        )

        # Castle dissolving pollen
        pollen = sample_castle_pollen(castle_tris, CASTLE_POLLEN)
        self.v_pollen = c.vertex_array(
            self.p_pollen, [(c.buffer(pollen.tobytes()), "3f 1f 3f 1f 2f", "pos", "free_t", "goal", "tint", "rnd")]
        )

        # Flowers in std430 SSBO (binding = 0)
        flowers = build_garden_flowers(FLOWER_COUNT, GRAINS_PER_FLOWER)
        self.flower_grains = len(flowers)
        self.ssbo_flowers = c.buffer(flowers.tobytes())
        self.ssbo_flowers.bind_to_storage_buffer(0)
        self.v_flowers = c.vertex_array(self.p_flower, [])

        # Dynamic sprites (lanterns + fireflies + drifting petals)
        self.max_sprites = LANTERN_COUNT + FIREFLY_COUNT + PETAL_COUNT
        self.sprite_buf = c.buffer(reserve=self.max_sprites * 32)
        self.v_sprites = c.vertex_array(self.p_sprite, [(self.sprite_buf, "4f 4f", "pos_sz", "col_a")])

        g = np.random.default_rng(77)
        self.lantern_r = g.uniform(1.6, 4.2, LANTERN_COUNT)
        self.lantern_a = g.uniform(0.0, math.tau, LANTERN_COUNT)
        self.lantern_delay = g.uniform(0.0, 2.2, LANTERN_COUNT)
        self.lantern_spd = g.uniform(0.55, 1.05, LANTERN_COUNT)

        self.ff_pos = np.column_stack([
            g.uniform(-3.2, 3.2, FIREFLY_COUNT),
            g.uniform(0.18, 2.2, FIREFLY_COUNT),
            g.uniform(-3.2, 3.2, FIREFLY_COUNT),
        ])
        self.ff_ph = g.uniform(0.0, math.tau, (FIREFLY_COUNT, 3))

        self.pet_pos = np.column_stack([
            g.uniform(-3.6, 3.6, PETAL_COUNT),
            g.uniform(0.2, 4.2, PETAL_COUNT),
            g.uniform(-3.6, 3.6, PETAL_COUNT),
        ])
        self.pet_ph = g.uniform(0.0, math.tau, PETAL_COUNT)

        # Framebuffers & mipmap bloom pyramid
        def tex(w, h):
            t = c.texture((w, h), 4, dtype="f2")
            t.filter = (moderngl.LINEAR, moderngl.LINEAR)
            t.repeat_x = t.repeat_y = False
            return t

        self.hdr = tex(W, H)
        self.flat = tex(W, H)
        self.mip = [tex(max(1, W >> i), max(1, H >> i)) for i in range(1, 7)]
        self.blur = [tex(max(1, W >> i), max(1, H >> i)) for i in range(1, 6)]
        self.f_hdr = c.framebuffer([self.hdr])
        self.f_flat = c.framebuffer([self.flat])
        self.f_mip = [c.framebuffer([t]) for t in self.mip]
        self.f_blur = [c.framebuffer([t]) for t in self.blur]
        self.f_ms = c.framebuffer(
            [c.renderbuffer((W, H), 4, samples=samples, dtype="f2")],
            depth_attachment=c.depth_renderbuffer((W, H), samples=samples),
        )
        self.f_out = c.framebuffer([c.texture((W, H), 4, dtype="f1")])

    @staticmethod
    def put(p, **kw):
        for k, v in kw.items():
            if k in p:
                if isinstance(v, (bytes, bytearray)):
                    p[k].write(v)
                else:
                    p[k].value = v

    def update_sprites(self, t):
        rows = []
        ang = 2.0 * math.pi * t / T_END

        # Rising sky lanterns (Beat 3)
        l_vis = ease(T_PULSE2 - 0.1, T_PULSE2 + 0.9, t) * (1.0 - ease(12.2, 13.8, t))
        if l_vis > 0.01:
            for r, a, dl, spd in zip(self.lantern_r, self.lantern_a, self.lantern_delay, self.lantern_spd):
                lt = max(0.0, t - T_PULSE2 - dl)
                if lt <= 0.0:
                    continue
                y = 0.25 + lt * spd * 0.72
                drift_a = a + lt * 0.14
                x = math.cos(drift_a) * (r + lt * 0.12)
                z = math.sin(drift_a) * (r + lt * 0.12)
                flick = 0.86 + 0.14 * math.sin(t * 7.0 + a * 5.0)
                fade = min(1.0, lt * 1.4) * l_vis
                rows.append([x, y, z, 11.5 * (W / 540.0), 1.65 * flick, 0.88 * flick, 0.30, fade])

        # Fluttering fireflies over garden
        ff_vis = ease(2.0, 4.2, t) * (1.0 - ease(13.2, 15.0, t))
        for i in range(FIREFLY_COUNT):
            p = self.ff_pos[i]
            ph = self.ff_ph[i]
            x = p[0] + math.sin(ang * 2.0 + ph[0]) * 0.28
            y = p[1] + math.cos(ang * 3.0 + ph[1]) * 0.18
            z = p[2] + math.sin(ang * 2.0 + ph[2]) * 0.28
            tw = 0.25 + 0.75 * max(0.0, math.sin(t * 3.5 + ph[0] * 4.0))
            rows.append([x, y, z, (5.5 + 3.0 * tw) * (W / 540.0), 1.15, 0.96, 0.42, ff_vis * tw * 0.85])

        # Drifting blossom petals
        pet_vis = ease(4.2, 5.8, t) * (1.0 - ease(13.5, 15.4, t))
        if pet_vis > 0.01:
            for i in range(PETAL_COUNT):
                p = self.pet_pos[i]
                ph = self.pet_ph[i]
                y = (p[1] - t * 0.28) % 4.2 + 0.08
                x = p[0] + math.sin(ang * 2.0 + ph) * 0.42
                z = p[2] + math.cos(ang * 2.0 + ph) * 0.42
                tint = (1.0, 0.62, 0.82) if i % 2 == 0 else (0.72, 0.90, 1.15)
                rows.append([x, y, z, 4.8 * (W / 540.0), tint[0], tint[1], tint[2], pet_vis * 0.62])

        if not rows:
            return 0
        arr = np.array(rows[:self.max_sprites], dtype="f4")
        self.sprite_buf.write(arr.tobytes())
        return len(arr)

    def render(self, t):
        c = self.ctx
        eye, w, u, v = camera(t)
        vp = view_proj(eye, w, u, v, mirror=False)
        vp_m = view_proj(eye, w, u, v, mirror=True)
        spos = seed_pos(t)

        # Beat parameters
        rise = ease(T_RISE0, T_RISE1, t)
        castle_alpha = ease(T_RISE0, T_RISE0 + 0.7, t) * (1.0 - ease(T_FREE, T_FREE + 1.45, t))
        vine_grow = curve(t, (T_HIT, 0.0), (T_HIT + 0.9, 0.9), (3.4, 2.5), (T_FREE + 1.8, 2.5))
        vine_fade = ease(T_HIT, T_HIT + 0.25, t) * (1.0 - ease(T_FREE + 0.4, T_FREE + 2.0, t))
        sky_wake = curve(t, (0.0, 0.15), (T_PULSE2, 0.20), (T_PULSE2 + 1.4, 1.0), (11.5, 1.0), (14.4, 0.15))
        win_glow = curve(t, (0.0, 0.0), (T_PULSE2 - 0.1, 0.05), (T_PULSE2 + 0.85, 1.0), (T_FREE + 0.3, 1.0), (T_FREE + 1.5, 0.0))

        # Pulse rings
        p1_r, p1_a = -5.0, 0.0
        if T_PULSE1 <= t < T_PULSE1 + 3.4:
            dt = t - T_PULSE1
            p1_r = 0.6 + dt * 1.45
            p1_a = math.exp(-dt * 0.75) * ease(0.0, 0.2, dt)
        p2_r, p2_a = -5.0, 0.0
        if T_PULSE2 <= t < T_PULSE2 + 3.4:
            dt = t - T_PULSE2
            p2_r = 0.5 + dt * 2.2
            p2_a = math.exp(-dt * 0.70) * ease(0.0, 0.2, dt)

        # Seed visibility: visible on fall/landing, fades as castle rises, rebuilds on Return
        seed_alpha = 1.0 - ease(T_RISE0 + 0.2, T_RISE0 + 1.2, t) if t < 6.0 else ease(T_SEED_BACK - 0.9, T_SEED_BACK + 0.4, t)
        seed_scale = 0.55 + 0.45 * max(seed_alpha, 0.0)
        seed_glow = 1.0 + 0.75 * math.exp(-((t - T_HIT) / 0.22) ** 2) + 0.45 * math.sin(t * 4.0) * 0.2

        # 1. Background world (twilight sky, moon, clouds, hills, pines, courtyard, reflective moat)
        self.f_hdr.use()
        c.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.put(
            self.p_world,
            EYE=tuple(eye), CW_=tuple(w), CU=tuple(u), CV=tuple(v),
            ASP=W / H, TF=TAN, SHY=SHIFT, T=t,
            SKY_WAKE=sky_wake, WIN_GLOW=win_glow,
            PULSE1_R=p1_r, PULSE1_A=p1_a, PULSE2_R=p2_r, PULSE2_A=p2_a,
        )
        self.full[self.p_world].render(moderngl.TRIANGLES, 3)

        # 2. Faceted Glass/Stone Castle + Seed into MSAA framebuffer
        self.f_ms.use()
        c.clear(0.0, 0.0, 0.0, 0.0)
        c.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
        c.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA

        if castle_alpha > 0.01:
            # Reflected castle first
            self.put(self.p_castle, VP=vp_m.tobytes(), EYE=tuple(eye), RISE=rise, ALPHA=castle_alpha,
                     WIN_GLOW=win_glow, MIRROR=1.0, SKY_WAKE=sky_wake, T=t)
            self.v_castle.render(moderngl.TRIANGLES)
            c.clear(depth=1.0)
            # Main castle
            self.put(self.p_castle, VP=vp.tobytes(), EYE=tuple(eye), RISE=rise, ALPHA=castle_alpha,
                     WIN_GLOW=win_glow, MIRROR=0.0, SKY_WAKE=sky_wake, T=t)
            self.v_castle.render(moderngl.TRIANGLES)

        if seed_alpha > 0.02:
            self.put(self.p_seed, VP=vp.tobytes(), EYE=tuple(eye), SEED_POS=tuple(spos),
                     SPIN=t * 1.4, SCALE=seed_scale, GLOW=seed_glow * seed_alpha)
            self.v_seed.render(moderngl.TRIANGLES)

        c.copy_framebuffer(self.f_flat, self.f_ms)

        # Composite MSAA castle onto HDR buffer
        self.f_hdr.use()
        c.disable(moderngl.DEPTH_TEST)
        c.blend_func = moderngl.ONE, moderngl.ONE_MINUS_SRC_ALPHA
        self.flat.use(0)
        self.put(self.p_copy, S=0)
        self.full[self.p_copy].render(moderngl.TRIANGLES, 3)

        # 3. Additive Glowing Particles (vines, flowers + mirror, castle pollen vortex, lanterns, fireflies)
        c.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
        c.blend_func = moderngl.ONE, moderngl.ONE

        if vine_fade > 0.01:
            self.put(self.p_vine, VP=vp.tobytes(), GROW=vine_grow, FADE=vine_fade)
            self.v_vines.render(moderngl.POINTS)

        if t > T_PULSE1 - 0.1 and t < T_END - 0.2:
            for mir, mat in ((1.0, vp_m), (0.0, vp)):
                self.put(self.p_flower, VP=mat.tobytes(), SEED_POS=tuple(spos), T=t, MIRROR=mir)
                self.v_flowers.render(moderngl.POINTS, vertices=self.flower_grains)

        pollen_alpha = ease(T_FREE - 0.1, T_FREE + 0.6, t) * (1.0 - ease(T_SEED_BACK + 0.2, T_SEED_BACK + 0.9, t))
        if pollen_alpha > 0.01:
            for mir, mat in ((1.0, vp_m), (0.0, vp)):
                self.put(self.p_pollen, VP=mat.tobytes(), SEED_POS=tuple(spos), T=t, ALPHA=pollen_alpha, MIRROR=mir)
                self.v_pollen.render(moderngl.POINTS)

        n_spr = self.update_sprites(t)
        if n_spr > 0:
            self.put(self.p_sprite, VP=vp.tobytes())
            self.v_sprites.render(moderngl.POINTS, vertices=n_spr)

        # 4. Multi-pass mipmap bloom + filmic tone mapping
        c.disable(moderngl.BLEND)
        src = self.hdr
        for tex, fb in zip(self.mip, self.f_mip):
            fb.use()
            src.use(0)
            self.put(self.p_down, S=0)
            self.full[self.p_down].render(moderngl.TRIANGLES, 3)
            src = tex
        for i in range(len(self.blur) - 1, -1, -1):
            self.f_blur[i].use()
            src.use(0)
            self.mip[i].use(1)
            self.put(self.p_up, S=0, B=1, K=0.60)
            self.full[self.p_up].render(moderngl.TRIANGLES, 3)
            src = self.blur[i]
        self.f_out.use()
        self.hdr.use(0)
        src.use(1)
        self.put(self.p_final, S=0, B=1)
        self.full[self.p_final].render(moderngl.TRIANGLES, 3)
        return np.frombuffer(self.f_out.read(components=3), "u1").reshape(H, W, 3)[::-1].copy()


# ── CLI & Main Loop ───────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scale", type=float, default=None, help="live window scale")
    ap.add_argument("--quality", choices=("fast", "high"), default=None,
                    help="fast (540x960, 2x MSAA; default for live) or high (1080x1920, 8x MSAA; default for --snap/--video)")
    ap.add_argument("--snap", help="save PNGs at these seconds and exit, e.g. 0,2.5,6.0,9.5,13.5")
    ap.add_argument("--out", default="snaps_castle", help="output folder for --snap")
    ap.add_argument("--video", help="save as 60 fps MP4 (needs ffmpeg)")
    args = ap.parse_args()

    quality = args.quality or ("high" if (args.snap or args.video) else "fast")
    samples = apply_quality(quality)

    t0 = time.perf_counter()
    sc = Scene(samples=samples)
    print(f"ready in {time.perf_counter() - t0:.1f}s ({quality}: {W}x{H}, {samples}x MSAA), {sc.gpu}")

    if args.snap:
        os.makedirs(args.out, exist_ok=True)
        for s in sorted(float(v) for v in args.snap.split(",")):
            p = os.path.join(args.out, f"crystal_castle_{s:05.2f}.png")
            pygame.image.save(pygame.image.frombuffer(sc.render(s % T_END).tobytes(), (W, H), "RGB"), p)
            print(f"saved {p}")
        return

    if args.video:
        cmd = [
            "ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
            "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709",
            "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", args.video,
        ]
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        t1 = time.perf_counter()
        for i in range(FRAMES):
            proc.stdin.write(sc.render(i / FPS).tobytes())
            if i % 60 == 0:
                print(f"\r{i / FPS:5.1f}/{T_END:.1f} s", end="", flush=True)
        proc.stdin.close()
        if proc.wait():
            raise SystemExit("ffmpeg failed")
        print(f"\nwrote {args.video} ({time.perf_counter() - t1:.1f}s)")
        return

    pygame.init()
    scale = args.scale or min(1.0, (pygame.display.Info().current_h - 120) / H)
    win = pygame.display.set_mode((int(W * scale), int(H * scale)))
    pygame.display.set_caption(f"crystal castle [{quality}]")
    clock = pygame.time.Clock()
    start = time.perf_counter()
    fps_timer = start
    while True:
        for e in pygame.event.get():
            if e.type == pygame.QUIT or (e.type == pygame.KEYDOWN and e.key == pygame.K_ESCAPE):
                return
            if e.type == pygame.KEYDOWN and e.key == pygame.K_SPACE:
                start = time.perf_counter()
        now = time.perf_counter()
        im = sc.render((now - start) % T_END)
        surf = pygame.image.frombuffer(im.tobytes(), (W, H), "RGB")
        if win.get_size() == (W, H):
            win.blit(surf, (0, 0))
        else:
            win.blit(pygame.transform.scale(surf, win.get_size()), (0, 0))
        pygame.display.flip()
        clock.tick(FPS)
        if now - fps_timer >= 0.5:
            pygame.display.set_caption(f"crystal castle [{quality}] - {clock.get_fps():.1f} fps")
            fps_timer = now


if __name__ == "__main__":
    main()
