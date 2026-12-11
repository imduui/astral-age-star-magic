#!/usr/bin/env python3
"""Astral Age Sprint: One Minute of Star Magic.
Procedurally renders a vertical 80s New Age space-magic fantasy video:
540x960, 12 fps, 40 s, 8 shots. Original art and audio, drawn with PIL/numpy.
Run: python3 gen_video.py  -> writes video.mp4 (H.264 + AAC) in this dir.
"""
import math, os, subprocess, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 540, 960
FPS = 12
DUR = 40
NFRAMES = FPS * DUR
SHOTS = 8
SHOT_LEN = NFRAMES // SHOTS  # 60 frames = 5 s each
rng = np.random.default_rng(1987)

# ---------- palette ----------
INK      = (8, 4, 26)
VIOLET   = (64, 16, 110)
MAGENTA  = (255, 46, 136)
CYAN     = (53, 224, 255)
GOLD     = (255, 215, 106)
PINK     = (255, 120, 200)
SILVER   = (210, 220, 235)
CHROME_D = (90, 100, 130)

def vgrad(w, h, top, mid, bot):
    """Vertical gradient as RGB array."""
    t = np.linspace(0, 1, h)[:, None, None]
    top = np.array(top, float); mid = np.array(mid, float); bot = np.array(bot, float)
    upper = top[None, None, :] * (1 - t * 2).clip(0, 1) + mid[None, None, :] * (t * 2).clip(0, 1)
    lower = mid[None, None, :] * (1 - (t - 0.5) * 2).clip(0, 1) + bot[None, None, :] * ((t - 0.5) * 2).clip(0, 1)
    arr = np.where(t < 0.5, upper, lower)
    return np.repeat(arr.astype(np.uint8), w, axis=1)

def nebula(w, h, blobs, seed):
    """Soft coloured blobs on black, blurred."""
    r = np.random.default_rng(seed)
    layer = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(blobs):
        x, y = r.integers(0, w), r.integers(0, h)
        rad = int(r.integers(90, 260))
        col = [(255, 46, 136), (120, 40, 220), (53, 224, 255), (255, 120, 60)][r.integers(0, 4)]
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
    layer = layer.filter(ImageFilter.GaussianBlur(90))
    return layer

def stars(w, h, n, seed, bright=255):
    r = np.random.default_rng(seed)
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    xs = r.integers(0, w, n); ys = r.integers(0, h, n)
    for x, y in zip(xs, ys):
        s = int(r.integers(1, 3))
        v = int(r.integers(120, bright))
        d.ellipse([x, y, x + s, y + s], fill=v)
    return img

def glow_layer(base, draw_fn, blur=14):
    """Draw on transparent layer, blur, return for screen-blend."""
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    draw_fn(d)
    return lay.filter(ImageFilter.GaussianBlur(blur))

def screen(base, lay):
    """Screen-blend an RGBA layer onto RGB base."""
    b = np.asarray(base).astype(np.float32)
    a = np.asarray(lay).astype(np.float32)
    alpha = a[..., 3:4] / 255.0
    col = a[..., :3]
    out = 255 - (255 - b) * (255 - col * alpha) / 255.0
    return Image.fromarray(out.astype(np.uint8))

def draw_traveller(d, cx, ground_y, s, rim=CYAN, cloak=(16, 10, 40)):
    """Hooded traveller silhouette, s = height in px. Feet at ground_y."""
    top = ground_y - s
    # cloak body: tapered robe
    d.polygon([(cx - 0.34 * s, ground_y), (cx - 0.16 * s, top + 0.28 * s),
               (cx + 0.16 * s, top + 0.28 * s), (cx + 0.34 * s, ground_y)], fill=cloak)
    # shoulders / hood
    d.ellipse([cx - 0.17 * s, top, cx + 0.17 * s, top + 0.34 * s], fill=cloak)
    d.polygon([(cx - 0.17 * s, top + 0.16 * s), (cx, top - 0.02 * s),
               (cx + 0.17 * s, top + 0.16 * s)], fill=cloak)
    # face shadow
    d.ellipse([cx - 0.075 * s, top + 0.10 * s, cx + 0.075 * s, top + 0.24 * s], fill=(2, 1, 8))
    # two glowing eyes
    ey = top + 0.17 * s
    d.ellipse([cx - 0.045 * s, ey, cx - 0.015 * s, ey + 0.012 * s], fill=rim)
    d.ellipse([cx + 0.015 * s, ey, cx + 0.045 * s, ey + 0.012 * s], fill=rim)
    # rim light on one side
    d.line([cx + 0.16 * s, top + 0.30 * s, cx + 0.30 * s, ground_y - 0.02 * s],
           fill=rim, width=max(2, int(0.012 * s)))
    d.arc([cx - 0.17 * s, top, cx + 0.17 * s, top + 0.34 * s], 300, 60, fill=rim, width=2)

def chrome_tetra(d, cx, cy, s, angle):
    """Chrome tetrahedron: three shaded facets + bright edges."""
    pts = []
    for k in range(3):
        a = angle + k * 2 * math.pi / 3
        pts.append((cx + s * math.cos(a), cy + s * 0.55 * math.sin(a)))
    apex = (cx, cy - s)
    base_c = (cx, cy + 0.35 * s)
    d.polygon([apex, pts[0], pts[1]], fill=(200, 212, 232))
    d.polygon([apex, pts[1], pts[2]], fill=(120, 132, 165))
    d.polygon([apex, pts[2], pts[0]], fill=(70, 82, 118))
    d.polygon([pts[0], pts[1], pts[2]], fill=(40, 48, 80))
    for p in (apex, pts[0], pts[1], pts[2]):
        d.line([apex, p], fill=(240, 248, 255), width=2)
    d.line([pts[0], pts[1]], fill=(180, 200, 230), width=2)
    d.line([pts[1], pts[2]], fill=(180, 200, 230), width=2)
    d.line([pts[2], pts[0]], fill=(180, 200, 230), width=2)

def sigil(d, cx, cy, r, rot, col, width=3):
    """Glowing sigil ring: circles + radial rune ticks + inner star."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=col, width=width)
    d.ellipse([cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72], outline=col, width=2)
    for k in range(12):
        a = rot + k * math.pi / 6
        x0 = cx + (r * 0.72) * math.cos(a); y0 = cy + (r * 0.72) * math.sin(a)
        x1 = cx + r * math.cos(a); y1 = cy + r * math.sin(a)
        d.line([x0, y0, x1, y1], fill=col, width=2)
    # inner 5-point star
    pts = []
    for k in range(10):
        rr = r * 0.5 if k % 2 == 0 else r * 0.2
        a = rot + k * math.pi / 5 - math.pi / 2
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.polygon(pts, outline=col, width=2)

def spires(d, base_y, col_top, col_bot, seed):
    r = np.random.default_rng(seed)
    xs = sorted(r.integers(0, W, 7))
    for i in range(len(xs) - 1):
        x0, x1 = xs[i], xs[i + 1]
        peak = base_y - int(r.integers(120, 420))
        xm = (x0 + x1) // 2
        d.polygon([(x0, base_y), (xm, peak), (x1, base_y)], fill=col_bot)
        d.line([xm, peak, x1, base_y], fill=col_top, width=2)

# ---------- per-shot static backgrounds ----------
def shot_bg(i):
    if i == 0:   # nebula sunrise horizon
        arr = vgrad(W, H, (10, 4, 40), (90, 20, 120), (8, 4, 26))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 7, 11), 0.55)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([70, 300, 470, 700], fill=(255, 150, 60, 60))  # sun glow
        d.ellipse([170, 400, 370, 600], fill=(255, 220, 150, 220))
        img = screen(img, glow_layer(img, lambda dd: dd.ellipse([170, 400, 370, 600], fill=(255, 200, 120, 90)), 30))
        # ground ridge
        d = ImageDraw.Draw(img)
        d.polygon([(0, 960), (0, 780), (180, 720), (360, 790), (540, 740), (540, 960)], fill=(10, 5, 30))
    elif i == 1:  # starfield + chrome tetra
        arr = vgrad(W, H, (4, 2, 20), (20, 8, 60), (6, 3, 24))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 5, 22), 0.45)
        st = stars(W, H, 260, 33)
        img = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), img, st)
    elif i == 2:  # sigil ring igniting, dark void
        arr = vgrad(W, H, (16, 4, 44), (40, 8, 80), (6, 2, 18))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 4, 44), 0.4)
        st = stars(W, H, 180, 55)
        img = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), img, st)
    elif i == 3:  # chrome causeway
        arr = vgrad(W, H, (30, 8, 70), (90, 20, 120), (10, 4, 28))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 6, 66), 0.5)
        d = ImageDraw.Draw(img)
        # causeway perspective (dark sides first, then the chrome road)
        d.polygon([(0, 960), (250, 520), (290, 520), (540, 960)], fill=(24, 12, 52))
        d.polygon([(200, 960), (250, 520), (290, 520), (340, 960)], fill=(150, 160, 200))
        for k in range(1, 7):
            y = 520 + int((960 - 520) * (k / 7) ** 1.6)
            wdt = int(20 + 130 * (k / 7) ** 1.6)
            d.line([270 - wdt // 2, y, 270 + wdt // 2, y], fill=(200, 210, 240), width=2)
        d.line([250, 520, 200, 960], fill=CYAN, width=3)
        d.line([290, 520, 340, 960], fill=CYAN, width=3)
    elif i == 4:  # nebula cathedral / crystal spires
        arr = vgrad(W, H, (8, 4, 34), (70, 16, 110), (6, 3, 20))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 8, 77), 0.55)
        d = ImageDraw.Draw(img, "RGBA")
        spires(d, 960, (200, 220, 255), (30, 16, 70), 88)
        d.ellipse([190, 180, 350, 340], fill=(255, 215, 106, 70))
    elif i == 5:  # sigil constellation aligning
        arr = vgrad(W, H, (4, 2, 22), (24, 8, 66), (6, 3, 22))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 5, 99), 0.45)
        st = stars(W, H, 300, 111)
        img = Image.composite(Image.new("RGB", (W, H), (255, 255, 255)), img, st)
    elif i == 6:  # glowing portal
        arr = vgrad(W, H, (12, 4, 40), (70, 14, 100), (8, 3, 22))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 6, 122), 0.5)
        d = ImageDraw.Draw(img)
        d.polygon([(0, 960), (0, 800), (540, 800), (540, 960)], fill=(12, 6, 34))
    else:        # bookend: same nebula sunrise as shot 0, closer
        arr = vgrad(W, H, (10, 4, 40), (90, 20, 120), (8, 4, 26))
        img = Image.fromarray(arr)
        img = Image.blend(img, nebula(W, H, 7, 11), 0.55)
        d = ImageDraw.Draw(img, "RGBA")
        d.ellipse([70, 300, 470, 700], fill=(255, 150, 60, 60))
        d.ellipse([170, 400, 370, 600], fill=(255, 220, 150, 220))
        d.polygon([(0, 960), (0, 800), (180, 750), (360, 810), (540, 770), (540, 960)], fill=(10, 5, 30))
    return img

BGS = [shot_bg(i) for i in range(SHOTS)]

# vignette + scanlines overlay (precomputed once)
_vig = Image.new("L", (W, H), 0)
_vd = ImageDraw.Draw(_vig)
_vd.ellipse([-140, -180, W + 140, H + 180], fill=255)
_vig = _vig.filter(ImageFilter.GaussianBlur(120))
VIGNETTE = Image.merge("RGBA", (Image.new("L", (W, H), 0),) * 3 + (_vig.point(lambda p: 255 - p),))
_scan = Image.new("RGBA", (W, H), (0, 0, 0, 0))
_sd = ImageDraw.Draw(_scan)
for y in range(0, H, 4):
    _sd.line([0, y, W, y], fill=(0, 0, 0, 18))

def render_frame(f):
    shot = f // SHOT_LEN
    local = (f % SHOT_LEN) / SHOT_LEN  # 0..1 within shot
    img = BGS[shot].copy()
    d = ImageDraw.Draw(img, "RGBA")
    cx = W // 2
    if shot == 0:
        # traveller silhouetted on ridge, slow rise of sun glow
        s = 300 + int(20 * local)
        draw_traveller(d, cx, 800, s, rim=GOLD)
        glow = glow_layer(img, lambda dd: dd.ellipse([cx - 90, 700 - s, cx + 90, 800], fill=(255, 200, 120, 70)), 24)
        img = screen(img, glow)
    elif shot == 1:
        # chrome tetrahedron drifting + rotating
        ang = local * 1.2
        tx = cx + int(60 * math.sin(local * math.pi))
        ty = 430 + int(40 * math.sin(local * math.pi * 2))
        chrome_tetra(d, tx, ty, 150, ang)
        glow = glow_layer(img, lambda dd: dd.ellipse([tx - 150, ty - 150, tx + 150, ty + 150], fill=(53, 224, 255, 40)), 40)
        img = screen(img, glow)
        d.text((cx - 150, 880), "A S T R A L   A G E", fill=(200, 220, 255))
    elif shot == 2:
        # sigil ring igniting: grows + brightens
        r = int(60 + 140 * local)
        alpha = int(120 + 135 * local)
        col = (255, 215, 106)
        glow = glow_layer(img, lambda dd: sigil(dd, cx, 450, r, local * 0.8, col + (alpha,), 4), 18)
        img = screen(img, glow)
        d2 = ImageDraw.Draw(img)
        sigil(d2, cx, 450, r, local * 0.8, col, 3)
    elif shot == 3:
        # traveller walking the causeway toward viewer (grows)
        s = int(150 + 160 * local)
        gy = int(620 + 300 * local)
        draw_traveller(d, cx + int(10 * math.sin(local * 6)), gy, s, rim=CYAN)
        glow = glow_layer(img, lambda dd: dd.ellipse([cx - 60, gy - s, cx + 60, gy], fill=(53, 224, 255, 50)), 24)
        img = screen(img, glow)
    elif shot == 4:
        # crystal spires + floating sigil shards
        for k in range(5):
            x = 90 + k * 90 + int(12 * math.sin(local * 3 + k))
            y = 300 + int(50 * math.sin(local * 2 + k * 1.3))
            d.polygon([(x, y - 40), (x + 18, y), (x, y + 40), (x - 18, y)], outline=GOLD, width=2)
        glow = glow_layer(img, lambda dd: dd.ellipse([190, 180, 350, 340], fill=(255, 215, 106, 60)), 30)
        img = screen(img, glow)
    elif shot == 5:
        # constellation sigils aligning: three rings converge
        for k, off in enumerate((-140, 0, 140)):
            rr = 70
            ccx = cx + off
            ccy = 420 + int((1 - local) * 40 * (1 if k != 1 else -1))
            glow = glow_layer(img, lambda dd, c=(ccx, ccy): sigil(dd, c[0], c[1], rr, local * 0.5 + k, MAGENTA + (110,), 3), 14)
            img = screen(img, glow)
            d2 = ImageDraw.Draw(img)
            sigil(d2, ccx, ccy, rr, local * 0.5 + k, PINK, 2)
        # connecting lines fade in
        if local > 0.4:
            d2 = ImageDraw.Draw(img, "RGBA")
            a = int(255 * (local - 0.4) / 0.6)
            d2.line([cx - 140, 420, cx + 140, 420], fill=CYAN + (a,), width=2)
    elif shot == 6:
        # traveller reaching a glowing portal
        px, py, pr = cx, 430, 170
        glow = glow_layer(img, lambda dd: dd.ellipse([px - pr, py - pr, px + pr, py + pr], fill=(53, 224, 255, 90)), 26)
        img = screen(img, glow)
        d2 = ImageDraw.Draw(img)
        d2.ellipse([px - pr, py - pr, px + pr, py + pr], outline=CYAN, width=4)
        d2.ellipse([px - pr * 0.7, py - pr * 0.7, px + pr * 0.7, py + pr * 0.7], outline=(255, 255, 255), width=2)
        draw_traveller(d2, cx - 130, 800, 240, rim=CYAN)
        # reaching arm toward portal
        d2.line([cx - 95, 640, cx - 40, 560], fill=(16, 10, 40), width=10)
    else:
        # bookend: traveller turns back toward camera under same nebula
        s = 330
        draw_traveller(d, cx, 830, s, rim=GOLD)
        glow = glow_layer(img, lambda dd: dd.ellipse([cx - 100, 700 - s, cx + 100, 830], fill=(255, 200, 120, 70)), 24)
        img = screen(img, glow)
        d2 = ImageDraw.Draw(img)
        d2.text((cx - 130, 880), "THE JOURNEY REMEMBERS YOU", fill=(255, 230, 170))
    # 80s finish: vignette + scanlines
    img = Image.alpha_composite(img.convert("RGBA"), VIGNETTE)
    img = Image.alpha_composite(img, _scan)
    return img.convert("RGB")

def make_audio(path, dur=DUR, sr=44100):
    chords = [  # Cmaj7 Am7 Fmaj7 G  (Hz)
        [261.63, 329.63, 392.00, 493.88],
        [220.00, 261.63, 329.63, 392.00],
        [174.61, 220.00, 261.63, 329.63],
        [196.00, 246.94, 293.66, 392.00],
    ]
    n = int(sr * dur)
    t = np.arange(n) / sr
    out = np.zeros(n)
    seg = dur / len(chords)
    for ci, chord in enumerate(chords):
        s0 = int(ci * seg * sr); s1 = int(min(n, (ci + 1) * seg * sr))
        tt = t[s0:s1]
        env = np.minimum(1.0, np.arange(s1 - s0) / (sr * 1.5))
        env *= np.minimum(1.0, (s1 - s0 - np.arange(s1 - s0)) / (sr * 1.5))
        sig = np.zeros(s1 - s0)
        for f0 in chord:
            sig += np.sin(2 * np.pi * f0 * tt) * 0.22
            sig += np.sin(2 * np.pi * f0 * 2 * tt) * 0.07
        trem = 0.75 + 0.25 * np.sin(2 * np.pi * 0.25 * tt + ci)
        sig *= env * trem
        out[s0:s1] += sig
    # soft noise shimmer
    shimmer = rng.normal(0, 0.012, n) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.1 * t))
    out += shimmer
    out = np.clip(out / max(1.0, np.abs(out).max()), -0.9, 0.9)
    pcm = (out * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return path

def main():
    here = os.path.dirname(os.path.abspath(__file__))
    wav = os.path.join(here, "_audio.wav")
    make_audio(wav)
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-",
           "-i", wav,
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "fast",
           "-c:a", "aac", "-b:a", "128k", "-shortest",
           os.path.join(here, "video.mp4")]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in range(NFRAMES):
        frame = render_frame(f)
        try:
            proc.stdin.write(frame.tobytes())
        except BrokenPipeError:
            break
        if f % 60 == 0:
            print(f"frame {f}/{NFRAMES}", flush=True)
    proc.stdin.close()
    proc.wait()
    os.remove(wav)
    if proc.returncode != 0:
        sys.exit(f"ffmpeg failed rc={proc.returncode}")
    print("wrote video.mp4")

if __name__ == "__main__":
    main()
