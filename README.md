# ascii_kkvibe

A collection of procedural glowing ASCII & kinetic word-mosaic animations in Python.

## Preview — `ganesh_ascii.py`

![Lord Ganesh Multilingual Word-Mosaic Preview](ganesh_ascii_preview.png)

## Included Scripts

| Script | Description |
| :--- | :--- |
| **`ganesh_ascii.py`** | Interactive multilingual **Lord Ganesha** word-mosaic (16+ languages & scripts) with a real flying-word opening animation, smooth cursor scroll-zoom (`1.0×` → `14.0×`), click-and-drag panning, spotlight tooltips, and optional PNG/MP4 export. |
| **`neon_rain_ascii.py`** | Seamless 15-second vertical 9:16 (60 fps) colored cyberpunk ASCII rain animation with `"UKK CITY"` neon sign, wet pavement reflections, and puddle ripples. |
| **`crystal_castle.py`** | Seamless 16-second vertical 9:16 ModernGL (OpenGL 4.30) procedural 3D glass castle & blooming flowers loop. |

## Requirements

```powershell
python -m pip install numpy pillow scipy pygame-ce moderngl
```

*(FFmpeg on `PATH` is required only for `--out *.mp4` / `--video *.mp4` export.)*

## Usage

```powershell
# Interactive Lord Ganesh word-mosaic window (Scroll: Zoom, Drag: Pan, A/R: Replay)
python ganesh_ascii.py

# Export preview or MP4 from ganesh_ascii.py
python ganesh_ascii.py --at 8.5 --out preview.png
python ganesh_ascii.py --out ganesh_reel.mp4

# Neon Rain ASCII preview or MP4
python neon_rain_ascii.py --at 3.0 --out neon_preview.png
python neon_rain_ascii.py --out neon_rain.mp4

# Crystal Castle live preview or MP4
python crystal_castle.py --quality fast
python crystal_castle.py --video crystal_castle.mp4 --quality high
```

---
Made by `@ukk1019-yhat`
