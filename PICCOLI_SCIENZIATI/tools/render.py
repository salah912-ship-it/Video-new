#!/usr/bin/env python3
"""PICCOLI SCIENZIATI: montaggio della puntata (immagine).

Uso:  python3 render.py ORIGINALE.mov USCITA_SENZA_AUDIO.mp4 [--workers 4] [--only t0:t1] [--still t]

Impaginazione 16:9 (1920x1080) per il proiettore di classe:
  * centro: il video ORIGINALE del bambino, intero, mai coperto (solo ridimensionato e incorniciato);
  * sinistra: logo, avanzamento della puntata, frasi del programma, parole scientifiche;
  * destra: strumenti che compaiono quando il bambino li nomina e animazioni del fenomeno;
  * in basso: sottotitoli con le sue parole esatte (parole scientifiche colorate).
Tutta la grafica è disegnata qui (nessun materiale di terzi).
"""
import argparse, math, os, subprocess, sys, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import *  # noqa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONT = {
    'title': os.path.join(ROOT, 'fonts', 'Baloo-2-700.ttf'),
    'bold': os.path.join(ROOT, 'fonts', 'Fredoka-700.ttf'),
    'semi': os.path.join(ROOT, 'fonts', 'Fredoka-600.ttf'),
}
SS = 2  # supersampling per le forme disegnate

# Impaginazione
VH = 1040
VW = 586
VX, VY = (W - VW) // 2, 20
LP = (30, 30, 640, 950)        # pannello sinistro
RP = (1280, 30, 1890, 950)     # pannello destro
RPW, RPH = RP[2] - RP[0], RP[3] - RP[1]

NAVY = (27, 43, 72)
WHITE = (255, 255, 255)
YELLOW = (255, 210, 63)
PINK = (255, 93, 143)
CYAN = (58, 190, 255)
GREEN = (47, 196, 138)
ORANGE = (255, 140, 66)
PURPLE = (155, 93, 229)
RED = (240, 70, 80)


def hexc(h, a=None):
    h = h.lstrip('#')
    c = tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    return c if a is None else c + (a,)


# ------------------------------------------------------------------ easing
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def lin(t, t0, t1): return clamp((t - t0) / (t1 - t0)) if t1 > t0 else float(t >= t0)
def smooth(x): x = clamp(x); return x * x * (3 - 2 * x)
def out_cubic(x): x = clamp(x); return 1 - (1 - x) ** 3
def out_back(x, s=1.70158):
    x = clamp(x); x -= 1
    return x * x * ((s + 1) * x + s) + 1
def pop(t, t0, d=0.45): return out_back(lin(t, t0, t0 + d))
def window(t, t0, t1, fi=0.3, fo=0.3):
    if t < t0 or t > t1: return 0.0
    return min(smooth(lin(t, t0, t0 + fi)), 1 - smooth(lin(t, t1 - fo, t1)) if fo > 0 else 1.0)


@functools.lru_cache(maxsize=256)
def font(kind, size): return ImageFont.truetype(FONT[kind], max(1, int(size)))


# ------------------------------------------------------------------ disegno con supersampling
class D:
    """Tela RGB supersampled: tutte le coordinate sono in pixel finali, moltiplicate per SS."""

    def __init__(self, base):  # base: immagine RGB già a risoluzione SS
        self.im = base.copy()
        self.dr = ImageDraw.Draw(self.im, 'RGBA')

    @staticmethod
    def s(v): return v * SS

    def ellipse(self, cx, cy, rx, ry, fill=None, outline=None, width=0):
        self.dr.ellipse([self.s(cx - rx), self.s(cy - ry), self.s(cx + rx), self.s(cy + ry)],
                        fill=fill, outline=outline, width=int(round(width * SS)))

    def rrect(self, x0, y0, x1, y1, r, fill=None, outline=None, width=0):
        self.dr.rounded_rectangle([self.s(x0), self.s(y0), self.s(x1), self.s(y1)], radius=self.s(r),
                                  fill=fill, outline=outline, width=int(round(width * SS)))

    def poly(self, pts, fill=None, outline=None, width=0):
        p = [(self.s(x), self.s(y)) for x, y in pts]
        self.dr.polygon(p, fill=fill)
        if outline and width:
            self.dr.line(p + [p[0]], fill=outline, width=int(round(width * SS)), joint='curve')

    def line(self, pts, fill, width, joint='curve'):
        self.dr.line([(self.s(x), self.s(y)) for x, y in pts], fill=fill, width=max(1, int(round(width * SS))), joint=joint)

    def text(self, x, y, s, size, fill, kind='bold', anchor='mm', stroke=0, stroke_fill=None):
        a = fill[3] / 255 if len(fill) == 4 else 1.0
        if a >= 0.999 or self.im.mode == 'RGBA':
            self.dr.text((self.s(x), self.s(y)), s, font=font(kind, size * SS), fill=fill, anchor=anchor,
                         stroke_width=int(stroke * SS), stroke_fill=stroke_fill)
            return
        if a <= 0.004: return
        # su tela RGB l'alfa del testo viene ignorato: si usa una maschera
        f, sw = font(kind, size * SS), int(stroke * SS)
        x0, y0, x1, y1 = self.dr.textbbox((self.s(x), self.s(y)), s, font=f, anchor=anchor, stroke_width=sw)
        x0, y0 = int(x0) - 2, int(y0) - 2
        sz = (int(x1) - x0 + 4, int(y1) - y0 + 4)
        layers = []
        if sw and stroke_fill:
            m = Image.new('L', sz, 0)
            ImageDraw.Draw(m).text((self.s(x) - x0, self.s(y) - y0), s, font=f, fill=255, anchor=anchor, stroke_width=sw, stroke_fill=255)
            layers.append((stroke_fill[:3], m, (stroke_fill[3] / 255 if len(stroke_fill) == 4 else 1.0)))
        m = Image.new('L', sz, 0)
        ImageDraw.Draw(m).text((self.s(x) - x0, self.s(y) - y0), s, font=f, fill=255, anchor=anchor)
        layers.append((fill[:3], m, a))
        for col, m, aa in layers:
            self.im.paste(col, (x0, y0, x0 + sz[0], y0 + sz[1]), m.point(lambda v: int(v * aa)))

    def sprite(self, spr, cx, cy, scale=1.0, alpha=1.0, rot=0.0):
        """spr: RGBA già a risoluzione SS."""
        if scale <= 0.01 or alpha <= 0.01: return
        if abs(scale - 1) > 1e-3:
            spr = spr.resize((max(1, int(spr.width * scale)), max(1, int(spr.height * scale))), Image.BILINEAR)
        if rot:
            spr = spr.rotate(rot, resample=Image.BILINEAR, expand=True)
        if alpha < 0.999:
            a = spr.getchannel('A').point(lambda v: int(v * alpha))
            spr = spr.copy(); spr.putalpha(a)
        self.im.paste(spr, (int(self.s(cx) - spr.width / 2), int(self.s(cy) - spr.height / 2)), spr)

    def done(self): return self.im.reduce(SS)


def rgba_canvas(w, h):
    im = Image.new('RGBA', (int(w * SS), int(h * SS)), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


# ------------------------------------------------------------------ sprite: sfere 3D
@functools.lru_cache(maxsize=128)
def sphere(rgb, r):
    """Sfera ombreggiata (pseudo-3D) di raggio r pixel finali, restituita a risoluzione SS."""
    R = int(r * SS) + 1
    y, x = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32) / R
    d2 = x * x + y * y
    z = np.sqrt(np.clip(1 - d2, 0, 1))
    L = np.array([-0.45, -0.55, 0.70]); L /= np.linalg.norm(L)
    diff = np.clip(x * L[0] + y * L[1] + z * L[2], 0, 1)
    hx, hy, hz = L[0], L[1], L[2] + 1
    hn = math.sqrt(hx * hx + hy * hy + hz * hz)
    spec = np.clip((x * hx + y * hy + z * hz) / hn, 0, 1) ** 40
    col = np.array(rgb, np.float32)[None, None, :]
    shade = (0.35 + 0.75 * diff)[..., None]
    img = np.clip(col * shade + 255 * 0.75 * spec[..., None], 0, 255)
    alpha = np.clip((1 - np.sqrt(d2)) * R * 1.2, 0, 1) * 255
    arr = np.dstack([img, alpha]).astype(np.uint8)
    return Image.fromarray(arr, 'RGBA')


# ------------------------------------------------------------------ icone (disegnate su D o su RGBA)
def draw_bowl(d, cx, cy, s, inner=(240, 244, 255)):
    # ciotola bianca con bordo azzurro
    pts = [(cx - 70 * s + 140 * s * i / 20, cy + 55 * s * math.sin(math.pi * i / 20)) for i in range(21)]
    d.poly([(cx - 72 * s, cy)] + pts + [(cx + 72 * s, cy)], fill=(255, 255, 255, 255))
    d.ellipse(cx, cy, 72 * s, 14 * s, fill=inner + (255,), outline=(150, 200, 240, 255), width=3 * s)
    d.line([(cx - 52 * s, cy + 30 * s), (cx + 52 * s, cy + 30 * s)], fill=(120, 190, 250, 255), width=5 * s)


def draw_sugar_icon(d, cx, cy, s):
    draw_bowl(d, cx, cy + 10 * s, s)
    rng = np.random.default_rng(3)
    for i in range(26):
        u = rng.uniform(-1, 1); hgt = (1 - u * u) * 32 * s
        x = cx + u * 58 * s; y = cy + 8 * s - rng.uniform(0, hgt)
        k = rng.uniform(6, 10) * s
        d.rrect(x - k / 2, y - k / 2, x + k / 2, y + k / 2, 2 * s, fill=(255, 255, 255, 255), outline=(170, 205, 235, 255), width=1.4 * s)


def rice_pts(x, y, L, Wd, ang, n=12):
    ca, sa = math.cos(ang), math.sin(ang)
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        px, py = L / 2 * math.cos(a), Wd / 2 * math.sin(a)
        out.append((x + px * ca - py * sa, y + px * sa + py * ca))
    return out


def draw_rice_icon(d, cx, cy, s):
    draw_bowl(d, cx, cy + 10 * s, s, inner=(250, 246, 232))
    rng = np.random.default_rng(5)
    for i in range(34):
        u = rng.uniform(-1, 1); hgt = (1 - u * u) * 30 * s
        x = cx + u * 58 * s; y = cy + 8 * s - rng.uniform(0, hgt)
        d.poly(rice_pts(x, y, 15 * s, 6 * s, rng.uniform(0, math.pi)), fill=(255, 249, 228, 255),
               outline=(205, 185, 140, 255), width=1.2 * s)


def draw_drop_icon(d, cx, cy, s):
    pts = []
    for i in range(41):
        a = math.pi * 2 * i / 40
        r = 1.0
        x = math.sin(a); y = -math.cos(a)
        # goccia: punta in alto
        yy = y if y > -0.2 else y * (1 + 0.9 * (-y - 0.2))
        pts.append((cx + 52 * s * x * (1 - 0.55 * max(0, -y) ** 1.6), cy + 10 * s + 52 * s * yy))
    d.poly(pts, fill=(64, 170, 255, 255), outline=(255, 255, 255, 255), width=4 * s)
    d.ellipse(cx - 18 * s, cy + 18 * s, 9 * s, 16 * s, fill=(200, 235, 255, 200))
    d.ellipse(cx + 22 * s, cy + 36 * s, 10 * s, 5 * s, fill=(30, 120, 220, 255))


def draw_glass(d, cx, by, w, h, level, contents=None, rim=(255, 255, 255, 235), lw=5, water=(110, 195, 255, 115)):
    """Bicchiere trasparente. level 0..1. contents(d, geom) disegna il contenuto prima del vetro frontale."""
    tw, bw = w / 2, w * 0.40

    def hw(y):  # mezza larghezza all'altezza y
        return bw + (tw - bw) * clamp((by - y) / h)
    d.poly([(cx - bw, by), (cx + bw, by), (cx + tw, by - h), (cx - tw, by - h)], fill=(255, 255, 255, 28))
    geom = dict(cx=cx, by=by, h=h, hw=hw, wy=by - h * 0.9 * level)
    if level > 0.01:
        wy = geom['wy']
        d.poly([(cx - bw, by), (cx + bw, by), (cx + hw(wy), wy), (cx - hw(wy), wy)], fill=water)
        d.ellipse(cx, wy, hw(wy), 9, fill=(185, 228, 255, 150), outline=(230, 245, 255, 180), width=2)
    if contents: contents(d, geom)
    d.line([(cx - tw, by - h), (cx - bw, by), (cx + bw, by), (cx + tw, by - h)], fill=rim, width=lw)
    d.ellipse(cx, by - h, tw, 10, outline=rim, width=lw * 0.8)
    d.ellipse(cx, by, bw, 7, fill=(255, 255, 255, 60))
    d.line([(cx - tw * 0.72, by - h * 0.88), (cx - bw * 0.78, by - h * 0.12)], fill=(255, 255, 255, 110), width=7)
    return geom


def draw_glasses_icon(d, cx, cy, s, level):
    for i, dx in enumerate((-62, 0, 62)):
        lv = 0.85 if i == 0 else level
        draw_glass(d, cx + dx * s, cy + 52 * s, 52 * s, 100 * s, lv, lw=3.2 * s, water=(110, 195, 255, 200))


def draw_spoon(d, x0, y0, x1, y1, s=1.0, bowl=True):
    d.line([(x0, y0), (x1, y1)], fill=(205, 212, 225, 255), width=9 * s)
    d.line([(x0, y0), (x1, y1)], fill=(245, 248, 255, 255), width=3.5 * s)
    if bowl:
        ang = math.atan2(y1 - y0, x1 - x0)
        bx, by_ = x1 + math.cos(ang) * 16 * s, y1 + math.sin(ang) * 16 * s
        d.poly(rice_pts(bx, by_, 44 * s, 26 * s, ang, 20), fill=(215, 222, 235, 255), outline=(250, 252, 255, 255), width=2.5 * s)


def draw_spoon_icon(d, cx, cy, s):
    draw_spoon(d, cx - 60 * s, cy + 50 * s, cx + 30 * s, cy - 30 * s, s)


def draw_flask(d, cx, cy, s, liquid=(255, 93, 143, 255)):
    neck = [(cx - 16 * s, cy - 70 * s), (cx + 16 * s, cy - 70 * s), (cx + 16 * s, cy - 25 * s), (cx + 60 * s, cy + 55 * s),
            (cx - 60 * s, cy + 55 * s), (cx - 16 * s, cy - 25 * s)]
    d.poly(neck, fill=(255, 255, 255, 70))
    d.poly([(cx - 37 * s, cy + 14 * s), (cx + 37 * s, cy + 14 * s), (cx + 60 * s, cy + 55 * s), (cx - 60 * s, cy + 55 * s)], fill=liquid)
    d.poly(neck, outline=(255, 255, 255, 255), width=5 * s)
    d.rrect(cx - 22 * s, cy - 80 * s, cx + 22 * s, cy - 68 * s, 4 * s, fill=(255, 255, 255, 255))
    for bx, byy, r in ((-14, 34, 6), (10, 26, 4), (22, 42, 5)):
        d.ellipse(cx + bx * s, cy + byy * s, r * s, r * s, fill=(255, 255, 255, 200))


def draw_tube(d, cx, cy, s, liquid=(61, 220, 151, 255)):
    d.rrect(cx - 18 * s, cy - 70 * s, cx + 18 * s, cy + 70 * s, 18 * s, fill=(255, 255, 255, 60), outline=(255, 255, 255, 255), width=5 * s)
    d.rrect(cx - 13 * s, cy, cx + 13 * s, cy + 65 * s, 13 * s, fill=liquid)
    d.rrect(cx - 24 * s, cy - 76 * s, cx + 24 * s, cy - 64 * s, 5 * s, fill=(255, 255, 255, 255))


def draw_magnifier(d, cx, cy, s):
    d.line([(cx + 28 * s, cy + 28 * s), (cx + 70 * s, cy + 70 * s)], fill=(255, 179, 71, 255), width=18 * s)
    d.ellipse(cx - 8 * s, cy - 8 * s, 48 * s, 48 * s, fill=(180, 230, 255, 120), outline=(255, 255, 255, 255), width=9 * s)
    d.ellipse(cx - 24 * s, cy - 24 * s, 12 * s, 8 * s, fill=(255, 255, 255, 170))


def draw_bulb(d, cx, cy, s):
    d.ellipse(cx, cy - 12 * s, 48 * s, 48 * s, fill=(255, 221, 87, 255), outline=(255, 255, 255, 255), width=5 * s)
    d.rrect(cx - 22 * s, cy + 30 * s, cx + 22 * s, cy + 62 * s, 6 * s, fill=(190, 200, 220, 255), outline=(255, 255, 255, 255), width=4 * s)
    d.line([(cx - 14 * s, cy - 8 * s), (cx - 4 * s, cy + 6 * s), (cx + 6 * s, cy - 8 * s), (cx + 14 * s, cy + 6 * s)], fill=(255, 150, 40, 255), width=4 * s)


def draw_microscope(d, cx, cy, s):
    col = (155, 93, 229, 255)
    d.rrect(cx - 60 * s, cy + 55 * s, cx + 60 * s, cy + 72 * s, 8 * s, fill=col)
    d.line([(cx + 20 * s, cy + 58 * s), (cx + 34 * s, cy - 10 * s), (cx + 10 * s, cy - 40 * s)], fill=col, width=14 * s)
    d.poly([(cx - 30 * s, cy - 75 * s), (cx - 10 * s, cy - 85 * s), (cx + 22 * s, cy - 10 * s), (cx + 2 * s, cy)], fill=(255, 255, 255, 255))
    d.rrect(cx - 40 * s, cy + 12 * s, cx + 30 * s, cy + 22 * s, 4 * s, fill=(255, 255, 255, 255))


def draw_star(d, cx, cy, r, fill, rot=0.0):
    pts = []
    for i in range(10):
        a = rot + math.pi * i / 5 - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    d.poly(pts, fill=fill)


def draw_check(d, cx, cy, r, a=1.0):
    d.ellipse(cx, cy, r, r, fill=(47, 196, 138, int(255 * a)), outline=(255, 255, 255, int(255 * a)), width=r * 0.12)
    d.line([(cx - r * 0.45, cy + r * 0.02), (cx - r * 0.12, cy + r * 0.35), (cx + r * 0.48, cy - r * 0.35)],
           fill=(255, 255, 255, int(255 * a)), width=r * 0.2)


def draw_cross(d, cx, cy, r, a=1.0):
    d.ellipse(cx, cy, r, r, fill=(240, 80, 90, int(255 * a)), outline=(255, 255, 255, int(255 * a)), width=r * 0.12)
    k = r * 0.38
    d.line([(cx - k, cy - k), (cx + k, cy + k)], fill=(255, 255, 255, int(255 * a)), width=r * 0.2)
    d.line([(cx - k, cy + k), (cx + k, cy - k)], fill=(255, 255, 255, int(255 * a)), width=r * 0.2)


class RD:
    """Come D, ma su tela RGBA trasparente (per sprite statici)."""

    def __init__(self, w, h):
        self.im, self.dr = rgba_canvas(w, h)
    s = staticmethod(D.s)
    ellipse = D.ellipse; rrect = D.rrect; poly = D.poly; line = D.line; text = D.text
    sprite = D.sprite


@functools.lru_cache(maxsize=64)
def icon(name, size=200, extra=0.0):
    rd = RD(size, size)
    c, s = size / 2, size / 200
    {'zucchero': draw_sugar_icon, 'riso': draw_rice_icon, 'acqua': draw_drop_icon, 'cucchiaino': draw_spoon_icon,
     'flask': draw_flask, 'tube': draw_tube, 'magnifier': draw_magnifier, 'bulb': draw_bulb,
     'microscope': draw_microscope}.get(name, lambda *a: None)(rd, c, c, s)
    if name == 'bicchieri':
        draw_glasses_icon(rd, c, c, s, extra)
    return rd.im  # resta a risoluzione SS


# ------------------------------------------------------------------ atomo 3D
def draw_atom(d, cx, cy, R, t, alpha=1.0):
    rot = t * 0.9
    tilts = [(0.0, 1.15), (math.pi / 3, 1.15), (2 * math.pi / 3, 1.15)]
    cols = [(255, 93, 143), (58, 190, 255), (255, 210, 63)]
    items = []  # (depth, kind, data)
    for k, (phi, tilt) in enumerate(tilts):
        # anello: cerchio nel piano ruotato di tilt attorno a X, poi phi attorno a Z, poi rot attorno a Y
        pts = []
        for i in range(73):
            a = 2 * math.pi * i / 72
            x, y, z = math.cos(a), math.sin(a), 0.0
            y, z = y * math.cos(tilt), y * math.sin(tilt)
            x, y = x * math.cos(phi) - y * math.sin(phi), x * math.sin(phi) + y * math.cos(phi)
            x, z = x * math.cos(rot) + z * math.sin(rot), -x * math.sin(rot) + z * math.cos(rot)
            pts.append((x, y, z))
        for i in range(72):
            p, q = pts[i], pts[i + 1]
            zz = (p[2] + q[2]) / 2
            items.append((zz, 'seg', (p, q, k)))
        a = t * (2.2 + 0.4 * k) + k * 2.1
        x, y, z = math.cos(a), math.sin(a), 0.0
        y, z = y * math.cos(tilt), y * math.sin(tilt)
        x, y = x * math.cos(phi) - y * math.sin(phi), x * math.sin(phi) + y * math.cos(phi)
        x, z = x * math.cos(rot) + z * math.sin(rot), -x * math.sin(rot) + z * math.cos(rot)
        items.append((z, 'e', ((x, y, z), k)))
    items.append((0.0, 'n', None))
    items.sort(key=lambda it: it[0])
    for z, kind, data in items:
        persp = 1 + 0.18 * z
        if kind == 'seg':
            p, q, k = data
            br = int(150 + 90 * (z + 1) / 2)
            d.line([(cx + p[0] * R * (1 + .18 * p[2]), cy + p[1] * R * (1 + .18 * p[2])),
                    (cx + q[0] * R * (1 + .18 * q[2]), cy + q[1] * R * (1 + .18 * q[2]))],
                   fill=cols[k] + (int(br * alpha),), width=R * 0.035)
        elif kind == 'e':
            (x, y, zz), k = data
            d.sprite(sphere(cols[k], int(R * 0.09)), cx + x * R * persp, cy + y * R * persp, persp, alpha)
        else:
            for j, (ox, oy, c) in enumerate([(-.06, -.05, (240, 80, 90)), (.07, -.04, (90, 150, 255)), (0, .07, (240, 80, 90)),
                                             (-.07, .06, (90, 150, 255)), (.06, .07, (240, 80, 90)), (0, -.08, (90, 150, 255))]):
                d.sprite(sphere(c, int(R * 0.085)), cx + ox * R, cy + oy * R, 1.0, alpha)


# ------------------------------------------------------------------ sfondo
def make_background(intro=False):
    y = np.linspace(0, 1, H)[:, None, None]
    x = np.linspace(0, 1, W)[None, :, None]
    top = np.array([22, 38, 92], np.float32); bot = np.array([18, 96, 140], np.float32)
    img = top * (1 - y) + bot * y + np.zeros((1, W, 1))
    # bagliore
    cx, cy = (0.5, 0.42) if intro else (0.5, 0.5)
    g = np.exp(-(((x - cx) * 1.6) ** 2 + ((y - cy) * 1.3) ** 2) * 3)
    img += g * np.array([70, 50, 120]) * (1.0 if intro else 0.6)
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGB')
    dr = ImageDraw.Draw(im, 'RGBA')
    for gx in range(0, W, 60):
        dr.line([(gx, 0), (gx, H)], fill=(255, 255, 255, 10))
    for gy in range(0, H, 60):
        dr.line([(0, gy), (W, gy)], fill=(255, 255, 255, 10))
    # scarabocchi scientifici tenui
    rng = np.random.default_rng(11)
    names = ['flask', 'tube', 'magnifier', 'bulb', 'microscope']
    for i in range(26):
        n = names[i % len(names)]
        spr = icon(n, 200).reduce(SS)
        sc = rng.uniform(0.35, 0.6)
        spr = spr.resize((int(spr.width * sc), int(spr.height * sc)), Image.BILINEAR).rotate(rng.uniform(-30, 30), expand=True)
        a = spr.getchannel('A').point(lambda v: int(v * 0.10)); spr.putalpha(a)
        im.paste(spr, (int(rng.uniform(-40, W - 40)), int(rng.uniform(-40, H - 40))), spr)
    if not intro:
        for (x0, y0, x1, y1) in (LP, RP):
            dr.rounded_rectangle([x0, y0, x1, y1], 34, fill=(255, 255, 255, 22), outline=(255, 255, 255, 60), width=3)
    return im


# ------------------------------------------------------------------ elementi statici (cache)
@functools.lru_cache(maxsize=None)
def bg_main(): return make_background(False)


@functools.lru_cache(maxsize=None)
def bg_intro(): return make_background(True)


@functools.lru_cache(maxsize=None)
def rp_base():
    return bg_main().crop(RP).resize((RPW * SS, RPH * SS), Image.BILINEAR)


@functools.lru_cache(maxsize=None)
def video_mask():
    m = Image.new('L', (VW, VH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, VW - 1, VH - 1], 30, fill=255)
    return m


@functools.lru_cache(maxsize=16)
def video_frame_deco(color):
    pad = 40
    im = Image.new('RGBA', (VW + 2 * pad, VH + 2 * pad), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([pad - 14, pad - 14, pad + VW + 13, pad + VH + 13], 40, fill=hexc(color, 200))
    im = im.filter(ImageFilter.GaussianBlur(14))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([pad - 8, pad - 8, pad + VW + 7, pad + VH + 7], 36, fill=(255, 255, 255, 255))
    return im


@functools.lru_cache(maxsize=None)
def logo_block():
    w, h = 570, 190
    rd = RD(w, h)
    rd.rrect(4, 4, w - 4, h - 4, 30, fill=(255, 255, 255, 235))
    rd.rrect(4, 4, w - 4, 26, 12, fill=YELLOW + (255,))
    draw_flask(rd, 82, 108, 0.82)
    rd.text(160, 78, "PICCOLI", 64, hexc('#FF5D8F'), 'title', 'lm', 0)
    rd.text(160, 134, "SCIENZIATI", 64, hexc('#1E88E5'), 'title', 'lm', 0)
    rd.text(160, 172, "SCOPRIAMO LA SCIENZA!", 22, NAVY, 'bold', 'lm')
    return rd.im.reduce(SS)


@functools.lru_cache(maxsize=None)
def tracker_row(i, state):
    """state: 0 = da fare, 1 = in corso, 2 = fatto."""
    name, _, col = SECTIONS[i]
    w, h = 570, 58
    rd = RD(w, h)
    c = hexc(col)
    if state == 1:
        rd.rrect(2, 2, w - 2, h - 2, 29, fill=c + (255,), outline=(255, 255, 255, 255), width=3)
        rd.ellipse(32, h / 2, 21, 21, fill=(255, 255, 255, 255))
        rd.text(32, h / 2 + 1, str(i + 1), 26, c, 'bold')
        rd.text(66, h / 2 + 1, name, 32, WHITE, 'bold', 'lm')
    elif state == 2:
        rd.ellipse(32, h / 2, 19, 19, fill=c + (255,))
        rd.line([(23, h / 2), (30, h / 2 + 7), (42, h / 2 - 7)], fill=(255, 255, 255, 255), width=4.5)
        rd.text(66, h / 2 + 1, name, 28, (255, 255, 255, 200), 'semi', 'lm')
    else:
        rd.ellipse(32, h / 2, 19, 19, outline=(255, 255, 255, 120), width=3)
        rd.text(32, h / 2 + 1, str(i + 1), 22, (255, 255, 255, 150), 'bold')
        rd.text(66, h / 2 + 1, name, 28, (255, 255, 255, 140), 'semi', 'lm')
    return rd.im.reduce(SS)


def wrap(text, f, maxw):
    words, lines, cur = text.split(), [], ''
    for wd in words:
        t = (cur + ' ' + wd).strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = wd
    lines.append(cur)
    return lines


@functools.lru_cache(maxsize=None)
def phrase_card(text, color):
    w, h = 570, 250
    rd = RD(w, h)
    rd.rrect(8, 14, w - 2, h - 2, 34, fill=(0, 0, 0, 70))
    rd.rrect(2, 2, w - 8, h - 12, 34, fill=(255, 255, 255, 255))
    rd.rrect(2, 2, w - 8, 30, 16, fill=hexc(color, 255))
    rd.rrect(2, 16, w - 8, 30, 0, fill=hexc(color, 255))
    f = font('bold', 52)
    lines = wrap(text, f, w - 70)
    size = 52 if len(lines) <= 2 else 44
    f = font('bold', size)
    lines = wrap(text, f, w - 70)
    lh = size * 1.12
    y0 = 30 + (h - 42 - lh * len(lines)) / 2 + lh / 2
    for k, ln in enumerate(lines):
        rd.text((w - 6) / 2, y0 + k * lh, ln, size, NAVY, 'bold')
    draw_star(rd, w - 40, 18, 15, (255, 255, 255, 255))
    return rd.im.reduce(SS)


@functools.lru_cache(maxsize=None)
def keyword_card(stage):
    """Parole scientifiche: stage 1 = SOLUZIONE, 2 = SOLUZIONE + MISCUGLIO."""
    w, h = 570, 250
    rd = RD(w, h)
    rd.rrect(8, 14, w - 2, h - 2, 34, fill=(0, 0, 0, 70))
    rd.rrect(2, 2, w - 8, h - 12, 34, fill=(255, 255, 255, 255))
    rd.text((w - 6) / 2, 34, "PAROLE DELLA SCIENZA", 26, (120, 130, 160), 'bold')
    rd.rrect(30, 64, w - 36, 136, 36, fill=GREEN + (255,))
    rd.text((w - 6) / 2, 101, "SOLUZIONE", 50, WHITE, 'title')
    if stage >= 2:
        rd.rrect(30, 152, w - 36, 224, 36, fill=ORANGE + (255,))
        rd.text((w - 6) / 2, 189, "MISCUGLIO", 50, WHITE, 'title')
    else:
        rd.rrect(30, 152, w - 36, 224, 36, outline=(200, 205, 220, 255), width=3)
        rd.text((w - 6) / 2, 189, "?", 46, (190, 195, 210), 'title')
    return rd.im.reduce(SS)


def sub_tokens(text):
    out = []
    for wd in text.split(' '):
        key = ''.join(ch for ch in wd.lower() if ch.isalpha() or ch == "'")
        key = key.split("'")[-1]
        out.append((wd, KEYWORDS.get(key)))
    return out


@functools.lru_cache(maxsize=None)
def subtitle_img(text):
    f = font('semi', 50)
    toks = sub_tokens(text)
    space = f.getlength(' ')
    tw = sum(f.getlength(w) for w, _ in toks) + space * (len(toks) - 1)
    pw, ph = int(tw + 80), 80
    im = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([0, 0, pw - 1, ph - 1], 40, fill=(12, 22, 48, 225), outline=(255, 255, 255, 90), width=2)
    x = 40
    for w, col in toks:
        fill = hexc(col) if col else (255, 255, 255)
        dr.text((x, ph / 2 + 2), w, font=f, fill=fill, anchor='lm', stroke_width=2 if col else 0, stroke_fill=(12, 22, 48))
        x += f.getlength(w) + space
    return im


@functools.lru_cache(maxsize=None)
def ribbon_img(name, color):
    f = font('title', 58)
    tw = f.getlength(name)
    w, h = int(tw + 150), 96
    rd = RD(w, h)
    c = hexc(color)
    rd.poly([(0, 8), (w - 30, 8), (w, h / 2), (w - 30, h - 8), (0, h - 8), (24, h / 2)], fill=c + (255,), outline=(255, 255, 255, 255), width=4)
    draw_star(rd, 58, h / 2, 20, (255, 255, 255, 255))
    rd.text(92, h / 2 + 4, name, 58, WHITE, 'title', 'lm')
    return rd.im.reduce(SS)


@functools.lru_cache(maxsize=None)
def header_img(text, color):
    f = font('title', 44)
    w, h = int(f.getlength(text) + 70), 70
    rd = RD(w, h)
    rd.rrect(2, 2, w - 2, h - 2, 35, fill=hexc(color, 255), outline=(255, 255, 255, 255), width=3)
    rd.text(w / 2, h / 2 + 3, text, 44, WHITE, 'title')
    return rd.im


@functools.lru_cache(maxsize=None)
def chip_img(text, color, size=30, txt=WHITE):
    f = font('bold', size)
    w, h = int(f.getlength(text) + size * 1.3), int(size * 1.75)
    rd = RD(w, h)
    rd.rrect(2, 2, w - 2, h - 2, h / 2 - 2, fill=hexc(color, 255) if isinstance(color, str) else color, outline=(255, 255, 255, 255), width=3)
    rd.text(w / 2, h / 2 + 1, text, size, txt, 'bold')
    return rd.im


@functools.lru_cache(maxsize=None)
def tool_card(key, label, revealed, glasses_full=0.0):
    w, h = 270, 230
    rd = RD(w, h)
    if revealed:
        rd.rrect(6, 10, w, h, 28, fill=(0, 0, 0, 60))
        rd.rrect(0, 0, w - 6, h - 10, 28, fill=(255, 255, 255, 255))
        spr = icon(key, 200, glasses_full)
        rd.ellipse((w - 6) / 2, 86, 74, 70, fill=(222, 238, 255, 255))
        rd.sprite(spr, (w - 6) / 2, 88, 0.86)
        rd.rrect(16, h - 66, w - 22, h - 22, 22, fill=hexc('#FF8C42', 255))
        rd.text((w - 6) / 2, h - 43, label, 26 if len(label) < 11 else 22, WHITE, 'bold')
    else:
        rd.rrect(0, 0, w - 6, h - 10, 28, fill=(255, 255, 255, 30), outline=(255, 255, 255, 120), width=3)
        rd.text((w - 6) / 2, (h - 10) / 2, "?", 90, (255, 255, 255, 150), 'title')
    return rd.im


# ------------------------------------------------------------------ particelle deterministiche
RNG = np.random.default_rng(2026)
N_SUG, N_RICE, N_DOTS = 34, 26, 110
SUG = dict(u=RNG.uniform(-0.85, 0.85, N_SUG), k=RNG.uniform(7, 11, N_SUG), a0=RNG.uniform(0, 6.283, N_SUG),
           r=RNG.uniform(0.15, 0.85, N_SUG), vf=RNG.uniform(0.15, 0.85, N_SUG), dl=RNG.uniform(0, 1, N_SUG),
           sx=RNG.uniform(-14, 14, N_SUG))
SUG['vr'] = RNG.uniform(0, 1, N_SUG) * (1 - SUG['u'] ** 2) * 0.12
RICE = dict(u=RNG.uniform(-0.85, 0.85, N_RICE), a0=RNG.uniform(0, 6.283, N_RICE), r=RNG.uniform(0.15, 0.85, N_RICE),
            vf=RNG.uniform(0.15, 0.85, N_RICE), ang=RNG.uniform(0, 3.14, N_RICE), dl=RNG.uniform(0, 1, N_RICE),
            sx=RNG.uniform(-14, 14, N_RICE), spin=RNG.uniform(-3, 3, N_RICE))
RICE['vr'] = RNG.uniform(0, 1, N_RICE) * (1 - RICE['u'] ** 2) * 0.13
DOTS = dict(u=RNG.uniform(-0.9, 0.9, N_DOTS), v=RNG.uniform(0.03, 0.95, N_DOTS), ph=RNG.uniform(0, 6.283, N_DOTS))
CONF = dict(x=RNG.uniform(0, 1, 160), sp=RNG.uniform(140, 260, 160), ph=RNG.uniform(0, 1, 160), rot=RNG.uniform(0, 6.28, 160),
            vr=RNG.uniform(-4, 4, 160), c=RNG.integers(0, 6, 160), sz=RNG.uniform(9, 16, 160))
CONF_COLS = [YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE]


def stir_intensity(ts):
    return smooth(lin(ts, EV['stir'], EV['stir'] + 1.2)) * (1 - smooth(lin(ts, EV['stir_end'], EV['stir_end'] + 1.6)))


_PHASE = None


def stir_phase(ts):
    global _PHASE
    if _PHASE is None:
        dt = 1 / 120
        tt = np.arange(0, SRC_DUR + 10, dt)
        I = np.array([stir_intensity(x) for x in tt])
        _PHASE = (tt, np.cumsum(I) * dt * 4.2)
    return float(np.interp(ts, *_PHASE))


def dissolve(ts):
    return smooth(lin(ts, EV['stir'] + 1.5, EV['stir_end'] - 2.0))


def particle_pos(g, u, v, r, a, I, vf, lifted=True):
    """Posizione in un bicchiere: a riposo (u,v) oppure in vortice (r,a,vf) secondo l'intensità I."""
    h_w = g['h'] * 0.9
    lvl = g['by'] - g['wy']
    if I > 0.001 and lifted:
        vv = v * (1 - I) + vf * I
        uu = u * (1 - I) + r * math.cos(a) * I
        depth = math.sin(a) * I
    else:
        vv, uu, depth = v, u, 0.0
    y = g['by'] - 10 - vv * (lvl - 22)
    x = g['cx'] + uu * g['hw'](y) * 0.82
    return x, y, depth


def sugar_contents(ts, pour_t0, mode):
    """mode: 'pour' | 'stir' | 'done'"""
    I = stir_intensity(ts) if mode == 'stir' else 0.0
    dv = dissolve(ts) if mode in ('stir', 'done') else 0.0
    if mode == 'done': dv = 1.0
    ph = stir_phase(ts)

    def fn(d, g):
        items = []
        for i in range(N_SUG):
            k = SUG['k'][i] * (1 - dv) * (1 - 0.6 * SUG['dl'][i] * dv)
            if k < 0.8: continue
            a = SUG['a0'][i] + ph * (1 + 0.3 * SUG['r'][i])
            x, y, depth = particle_pos(g, SUG['u'][i], SUG['vr'][i], SUG['r'][i], a, I, SUG['vf'][i])
            if mode == 'pour':
                st = pour_t0 + SUG['dl'][i] * 0.9
                if ts < st: continue
                p = clamp((ts - st) / 0.55) ** 2
                sx = g['cx'] + 70 + SUG['sx'][i]; sy = g['by'] - g['h'] - 120
                x, y = sx + (x - sx) * p, sy + (y - sy) * p
            items.append((depth, x, y, k * (1 + 0.15 * depth)))
        items.sort()
        for depth, x, y, k in items:
            d.rrect(x - k / 2, y - k / 2, x + k / 2, y + k / 2, 2, fill=(255, 255, 255, 240), outline=(160, 200, 235, 255), width=1.2)
        if dv > 0.02:
            a_ = int(200 * min(1, dv * 2) * (1 - 0.75 * smooth(lin(dv, 0.6, 1.0))))
            for i in range(N_DOTS):
                x, y, _ = particle_pos(g, DOTS['u'][i], DOTS['v'][i], 0, 0, 0, 0, False)
                x += 3 * math.sin(ts * 2 + DOTS['ph'][i]); y += 3 * math.cos(ts * 1.7 + DOTS['ph'][i])
                d.ellipse(x, y, 1.8, 1.8, fill=(255, 255, 255, a_))
    return fn


def rice_contents(ts, pour_t0, mode):
    I = stir_intensity(ts) if mode == 'stir' else 0.0
    ph = stir_phase(ts)

    def fn(d, g):
        items = []
        for i in range(N_RICE):
            a = RICE['a0'][i] + ph * (1 + 0.3 * RICE['r'][i])
            x, y, depth = particle_pos(g, RICE['u'][i], RICE['vr'][i], RICE['r'][i], a, I, RICE['vf'][i])
            ang = RICE['ang'][i] + ph * RICE['spin'][i] * 0.3
            if mode == 'pour':
                st = pour_t0 + RICE['dl'][i] * 0.9
                if ts < st: continue
                p = clamp((ts - st) / 0.55) ** 2
                sx = g['cx'] + 70 + RICE['sx'][i]; sy = g['by'] - g['h'] - 120
                x, y = sx + (x - sx) * p, sy + (y - sy) * p
            items.append((depth, x, y, ang))
        items.sort()
        for depth, x, y, ang in items:
            s = 1 + 0.15 * depth
            d.poly(rice_pts(x, y, 17 * s, 7 * s, ang), fill=(255, 249, 228, 255), outline=(200, 178, 130, 255), width=1.3)
    return fn


def draw_stir_spoon(d, g, ts, front):
    I = stir_intensity(ts)
    if I < 0.03: return
    a = stir_phase(ts) * 1.0
    depth = math.sin(a)
    if (depth > 0) != front: return
    lvl_y = g['by'] - 40
    bx = g['cx'] + math.cos(a) * g['hw'](lvl_y) * 0.45
    top = (g['cx'] + 40 + math.cos(a) * 16, g['by'] - g['h'] - 60)
    draw_spoon(d, top[0], top[1], bx, lvl_y, 0.9, bowl=True)


def swirl(d, g, ts):
    I = stir_intensity(ts)
    if I < 0.05: return
    ph = stir_phase(ts)
    for k in range(3):
        yy = g['by'] - 50 - k * 55
        rx = g['hw'](yy) * 0.6
        pts = []
        for i in range(16):
            a = ph * 1.4 + k * 1.3 + i * 0.16
            pts.append((g['cx'] + rx * math.cos(a), yy + 10 * math.sin(a)))
        d.line(pts, fill=(255, 255, 255, int(130 * I)), width=3)


# ------------------------------------------------------------------ pannello destro
GL = dict(c1=165, c2=440, by=650, w=210, h=320)


def right_panel(ts):
    d = D(rp_base())
    cw = RPW
    hdr = None

    def header(text, color, t0):
        sc = pop(ts, t0, 0.4)
        d.sprite(header_img(text, color), cw / 2, 62, sc)

    # --- A. presentazione
    if ts < EV['title_exp'] + 1.0 and ts < 6.92:
        header("LA PUNTATA DI OGGI", '#FF5D8F', -0.3)
        draw_atom(d, cw / 2, 330, 150, ts + 3, 1.0)
        sc = pop(ts, 3.16)
        if sc > 0:
            d.sprite(chip_img("ESPERIMENTO", '#F5B700', 40), cw / 2, 590, sc)
        sc = pop(ts, 4.5)
        if sc > 0:
            d.sprite(chip_img("CHIMICO", '#9B5DE5', 34), cw / 2 - 130, 690, sc)
        sc = pop(ts, EV['title_exp'])
        if sc > 0:
            d.sprite(chip_img("SOLUZIONE", '#2FC48A', 34), cw / 2 + 110, 690, sc)
        sc = pop(ts, 1.9)
        if sc > 0:
            d.text(cw / 2, 820, "Cosa si scioglie", 40, (255, 255, 255, int(255 * clamp(sc))), 'bold')
            d.text(cw / 2, 868, "nell'acqua?", 40, (255, 255, 255, int(255 * clamp(sc))), 'bold')
        return d.done()

    # --- B. materiali
    if ts < 30.5:
        header("COSA CI SERVE?", '#FF8C42', 6.92)
        pos = [(150, 270), (450, 270), (150, 525), (450, 525)]
        for (key, label, tt), (x, y) in zip(TOOLS[:4], pos):
            rev = ts >= tt
            gfull = 0.0
            if key == 'bicchieri':
                gfull = round(smooth(lin(ts, EV['magia'], EV['magia'] + 0.6)) * 10) / 10
            spr = tool_card(key, label, rev, gfull)
            sc = 1.0
            if rev:
                sc = 0.6 + 0.4 * pop(ts, tt, 0.5)
            d.sprite(spr, x, y, sc)
        # magia: scintille sui bicchieri
        m = ts - EV['magia']
        if 0 <= m < 2.4:
            for k in range(14):
                ang = k * 2 * math.pi / 14 + m
                rr = 40 + 150 * out_cubic(m / 1.2)
                a = clamp(1.6 - m / 1.4)
                draw_star(d, 450 + rr * math.cos(ang), 510 + rr * math.sin(ang) * 0.8, 14 * (1 - m / 3),
                          (255, 230, 90, int(255 * a)), m * 3 + k)
            d.sprite(chip_img("MAGIA!", '#9B5DE5', 46), 450, 760, pop(ts, EV['magia']))
        # elenco
        if ts >= 6.92 and ts < EV['magia']:
            n = sum(ts >= tt for _, _, tt in TOOLS[:4])
            if n:
                d.text(cw / 2, 780, f"{n} su 4 trovati!", 34, (255, 255, 255, 220), 'bold')
        return d.done()

    # --- C/D/E/F. bicchieri
    if ts < EV['why']:
        if ts < EV['question']:
            header("NEI BICCHIERI", '#F5B700', 30.5); mode_s = mode_r = 'pour'
        elif ts < EV['stir']:
            header("FACCIAMO UNA PREVISIONE", '#F5B700', EV['question']); mode_s = mode_r = 'pour'
        elif ts < EV['observe']:
            header("MESCOLIAMO!", '#F5B700', EV['stir']); mode_s = mode_r = 'stir'
        elif ts < EV['result']:
            header("OSSERVIAMO...", '#2BB8F0', EV['observe']); mode_s = mode_r = 'stir'
        else:
            header("COSA È SUCCESSO?", '#2BB8F0', EV['result']); mode_s, mode_r = 'done', 'stir'
        g1 = dict(cx=GL['c1']); g2 = dict(cx=GL['c2'])
        # numeri
        for cx, n in ((GL['c1'], '1'), (GL['c2'], '2')):
            d.ellipse(cx, 170, 30, 30, fill=(255, 255, 255, 255))
            d.text(cx, 172, n, 38, NAVY, 'title')
        cs = sugar_contents(ts, EV['pour_sugar'] - 0.9, mode_s)
        cr = rice_contents(ts, EV['pour_rice'] - 0.9, mode_r)

        def with_spoon(fn):
            def f(dd, g):
                draw_stir_spoon(dd, g, ts, False)
                fn(dd, g)
                swirl(dd, g, ts)
                draw_stir_spoon(dd, g, ts, True)
            return f
        g1 = draw_glass(d, GL['c1'], GL['by'], GL['w'], GL['h'], 0.82, with_spoon(cs))
        g2 = draw_glass(d, GL['c2'], GL['by'], GL['w'], GL['h'], 0.82, with_spoon(cr))
        # cucchiaino che versa
        for t0, cx in ((EV['pour_sugar'] - 1.2, GL['c1']), (EV['pour_rice'] - 1.2, GL['c2'])):
            k = window(ts, t0, t0 + 2.4, 0.3, 0.4)
            if k > 0:
                tilt = 0.5 * smooth(lin(ts, t0 + 0.2, t0 + 0.8))
                x1, y1 = cx + 70, GL['by'] - GL['h'] - 120
                x0, y0 = x1 + 120 * math.cos(-0.5 + tilt), y1 - 120 * math.sin(-0.5 + tilt) - 40
                d.sprite(icon('cucchiaino', 200), x1 + 30, y1 - 10, 0.0001 + 0.8 * k, k, rot=40 - 50 * tilt)
        # etichette sotto
        if ts >= 31.0:
            d.sprite(chip_img("ZUCCHERO", '#2BA8E0', 30), GL['c1'], 722, pop(ts, 31.6))
        if ts >= 34.3:
            d.sprite(chip_img("RISO", '#E0A82B', 30), GL['c2'], 722, pop(ts, 34.8))
        if EV['question'] <= ts < EV['stir']:
            for i, cx in enumerate((GL['c1'], GL['c2'])):
                b = math.sin(ts * 3 + i) * 8
                d.ellipse(cx, 232 + b, 46, 46, fill=(255, 255, 255, 255), outline=YELLOW + (255,), width=5)
                d.text(cx, 236 + b, "?", 64, PINK, 'title')
            k = pop(ts, EV['question'] + 0.6)
            d.sprite(chip_img("Si scioglierà?", (255, 255, 255, 255), 34, NAVY), cw / 2, 820, k)
        if EV['stir'] <= ts < EV['observe'] + 4:
            d.sprite(chip_img("CUCCHIAINO", '#FF8C42', 30), cw / 2, 820, pop(ts, EV['stir']) * window(ts, EV['stir'], EV['observe'] + 4, 0.01, 0.4))
        if EV['observe'] + 6 <= ts < EV['result']:
            d.sprite(chip_img("Lo zucchero sparisce...", (255, 255, 255, 255), 28, NAVY), cw / 2, 800, pop(ts, EV['observe'] + 6))
            if ts > 62:
                d.sprite(chip_img("...il riso resta intero!", (255, 255, 255, 255), 28, NAVY), cw / 2, 860, pop(ts, 62))
        if ts >= EV['result']:
            k = pop(ts, EV['sugar_ok'])
            if k > 0:
                draw_check(d, GL['c1'] + 78, 255, 40 * k)
                d.sprite(chip_img("SI È SCIOLTO!", '#2FC48A', 27), GL['c1'], 785, k)
            k = pop(ts, EV['soluzione'], 0.55)
            if k > 0:
                d.sprite(chip_img("SOLUZIONE", '#2FC48A', 40), GL['c1'], 855, k)
            k = pop(ts, EV['rice_no'])
            if k > 0:
                draw_cross(d, GL['c2'] + 78, 255, 40 * k)
                d.sprite(chip_img("NON SI È SCIOLTO!", '#FF8C42', 24), GL['c2'], 785, k)
            k = pop(ts, EV['miscuglio'], 0.55)
            if k > 0:
                d.sprite(chip_img("MISCUGLIO", '#FF8C42', 40), GL['c2'], 855, k)
        return d.done()

    # --- G. spiegazione: zoom sulle particelle
    if ts < EV['end']:
        header("GUARDIAMO DA VICINO", '#2FC48A', EV['why'])
        for idx, (cy, t0, hi0, hi1, label, col, note) in enumerate((
                (300, EV['why'] + 0.3, EV['def_sol'], EV['def_mis'], "SOLUZIONE", '#2FC48A', "Si scioglie: non lo vedi più!"),
                (680, EV['why'] + 1.2, EV['def_mis'], EV['end'], "MISCUGLIO", '#FF8C42', "Non si scioglie: lo vedi ancora!"))):
            k = pop(ts, t0, 0.5)
            if k <= 0: continue
            hi = window(ts, hi0, hi1, 0.3, 0.3)
            cx, R = 165, 135 * k * (1 + 0.05 * hi)
            d.line([(cx + R * 0.7, cy + R * 0.7), (cx + R * 1.05, cy + R * 1.05)], fill=(255, 179, 71, 255), width=22 * k)
            d.ellipse(cx, cy, R, R, fill=(36, 98, 170, 255), outline=(255, 255, 255, 255), width=10 * k)
            if hi > 0:
                d.ellipse(cx, cy, R + 14, R + 14, outline=hexc(col, int(255 * hi)), width=8)
            rng = np.random.default_rng(7 + idx)
            grains = [(-35, 50, 0.5), (40, 62, -0.3), (5, 10, 1.2)] if idx == 1 else []
            for gx_ in range(-5, 6):
                for gy_ in range(-5, 6):
                    px = gx_ * 24.5 + rng.uniform(-6, 6) + 4 * math.sin(ts * 3 + gx_ * 1.7 + gy_)
                    py = gy_ * 24.5 + rng.uniform(-6, 6) + 4 * math.cos(ts * 2.6 + gy_ * 1.3 + gx_)
                    is_sugar = (idx == 0) and rng.uniform() < 0.33
                    if px * px + py * py > (122) ** 2: continue
                    inside = any(((px - gx) * math.cos(a) + (py - gy) * math.sin(a)) ** 2 / 56 ** 2 +
                                 (-(px - gx) * math.sin(a) + (py - gy) * math.cos(a)) ** 2 / 22 ** 2 < 1 for gx, gy, a in grains)
                    if inside: continue
                    c = (250, 250, 255) if is_sugar else (90, 175, 255)
                    d.sprite(sphere(c, 10 if is_sugar else 11), cx + px * k, cy + py * k, k)
            for gx, gy, a in grains:
                d.poly(rice_pts(cx + gx * k, cy + gy * k, 108 * k, 40 * k, a, 24), fill=(255, 249, 228, 255), outline=(200, 178, 130, 255), width=3)
            d.sprite(chip_img(label, col, 34), 450, cy - 60, k)
            for j, ln in enumerate(wrap(note, font('bold', 30), 250)):
                d.text(450, cy + 8 + j * 38, ln, 30, (255, 255, 255, int(255 * clamp(k))), 'bold')
        # legenda
        k = pop(ts, EV['why'] + 1.8)
        if k > 0:
            d.sprite(sphere((90, 175, 255), 11), 60, 905, k); d.text(80, 905, "acqua", 26, WHITE, 'semi', 'lm')
            d.sprite(sphere((250, 250, 255), 10), 230, 905, k); d.text(250, 905, "zucchero", 26, WHITE, 'semi', 'lm')
            d.poly(rice_pts(430, 905, 40, 18, 0.3), fill=(255, 249, 228, 255)); d.text(458, 905, "riso", 26, WHITE, 'semi', 'lm')
        return d.done()

    # --- H. conclusione
    header("OGGI ABBIAMO IMPARATO", '#9B5DE5', EV['end'])
    for i, (lab, col, txt, y, t0) in enumerate((("SOLUZIONE", '#2FC48A', "si scioglie", 280, EV['end'] + 0.3),
                                                ("MISCUGLIO", '#FF8C42', "non si scioglie", 520, EV['end'] + 0.8))):
        k = pop(ts, t0, 0.5)
        if k <= 0: continue
        d.rrect(cw / 2 - 260 * k, y - 95 * k, cw / 2 + 260 * k, y + 95 * k, 34 * k, fill=(255, 255, 255, 255))
        d.sprite(chip_img(lab, col, 40), cw / 2, y - 35 * k, k)
        d.text(cw / 2, y + 45 * k, "= " + txt, 40 * k, NAVY, 'bold')
    draw_atom(d, cw / 2, 790, 85, ts, 1.0)
    confetti(d, ts - EV['end'], cw, RPH)
    return d.done()


def confetti(d, tt, w, h, x0=0):
    if tt < 0: return
    for i in range(0, 160, 2 if w < 1000 else 1):
        y = -30 + ((tt + CONF['ph'][i] * 4) * CONF['sp'][i]) % (h + 60) if tt > CONF['ph'][i] * 0 else -50
        if tt * CONF['sp'][i] + 0 < (1 - CONF['ph'][i]) * 0: continue
        x = x0 + CONF['x'][i] * w + 20 * math.sin(tt * 2 + i)
        r = CONF['rot'][i] + tt * CONF['vr'][i]
        s = CONF['sz'][i]
        c = CONF_COLS[CONF['c'][i]]
        pts = [(x + s * math.cos(r + a), y + s * 0.55 * math.sin(r + a)) for a in (0.5, 2.6, 3.6, 5.7)]
        d.poly(pts, fill=c + (235,))


# ------------------------------------------------------------------ pannello sinistro + composizione principale
def current_section(ts):
    idx = 0
    for i, (_, t0, _) in enumerate(SECTIONS):
        if ts >= t0: idx = i
    return idx


def paste_scaled(frame, spr, cx, cy, sc, alpha=1.0):
    if sc <= 0.02 or alpha <= 0.01: return
    if abs(sc - 1) > 1e-3:
        spr = spr.resize((max(1, int(spr.width * sc)), max(1, int(spr.height * sc))), Image.BILINEAR)
    if alpha < 0.999:
        spr = spr.copy(); spr.putalpha(spr.getchannel('A').point(lambda v: int(v * alpha)))
    frame.paste(spr, (int(cx - spr.width / 2), int(cy - spr.height / 2)), spr)


def left_panel(frame, ts):
    lx = LP[0] + 20
    bob = 3 * math.sin(ts * 2)
    lg = logo_block()
    frame.paste(lg, (lx, int(48 + bob)), lg)
    cur = current_section(ts)
    for i in range(len(SECTIONS)):
        st = 2 if i < cur else (1 if i == cur else 0)
        row = tracker_row(i, st)
        if st == 1:
            k = pop(ts, SECTIONS[i][1], 0.5)
            paste_scaled(frame, row, lx + row.width / 2, 290 + i * 64 + row.height / 2, 0.9 + 0.1 * k)
        else:
            frame.paste(row, (lx, 290 + i * 64), row)
    # cartellino
    cy = 820
    if EV['soluzione'] <= ts < 94.4:
        stage = 2 if ts >= EV['miscuglio'] else 1
        card = keyword_card(stage)
        k = pop(ts, EV['soluzione'], 0.5) * window(ts, EV['soluzione'], 94.4, 0.01, 0.3)
        if stage == 2 and ts < EV['miscuglio'] + 0.4:
            k *= 1 + 0.06 * math.sin(lin(ts, EV['miscuglio'], EV['miscuglio'] + 0.4) * math.pi)
        paste_scaled(frame, card, lx + 285, cy, k)
        return
    for t0, t1, text in PHRASES:
        if t0 <= ts < t1:
            if t0 == 52.0: t1 = EV['soluzione']
            if ts >= t1: continue
            k = pop(ts, t0, 0.5) * window(ts, t0, t1, 0.01, 0.25)
            col = SECTIONS[current_section(ts)][2]
            paste_scaled(frame, phrase_card(text, col), lx + 285, cy + 2 * math.sin(ts * 2.5), k)


def compose_main(ts, vframe):
    frame = bg_main().copy()
    sec = current_section(ts)
    col = SECTIONS[sec][2]
    deco = video_frame_deco(col)
    frame.paste(deco, (VX - 40, VY - 40), deco)
    frame.paste(vframe, (VX, VY), video_mask())
    left_panel(frame, ts)
    frame.paste(right_panel(ts), (RP[0], RP[1]))
    # nastro di sezione sopra la parete (mai sul bambino)
    for name, t0, c in SECTIONS:
        if t0 <= ts < t0 + 2.6:
            rb = ribbon_img(name, c)
            k = ts - t0
            x = VX - rb.width - 20 + (rb.width + 60) * out_back(lin(k, 0.0, 0.5), 1.2) - (VW + rb.width) * smooth(lin(k, 2.15, 2.6))
            y = VY + 34
            x = int(x)
            cl = max(0, VX - x)                       # visibile solo dentro lo schermo del video
            cr = max(0, (x + rb.width) - (VX + VW))
            if rb.width - cl - cr > 4:
                part = rb.crop((cl, 0, rb.width - cr, rb.height))
                frame.paste(part, (x + cl, y), part)
    # sottotitoli
    # una sola frase alla volta: se due frasi sono attaccate si passa all'altra senza dissolvenza
    for i, (s0, s1, text) in enumerate(SUBS):
        prev_end = SUBS[i - 1][1] if i else -9
        nxt = SUBS[i + 1][0] if i + 1 < len(SUBS) else 9e9
        a0 = s0 - 0.05
        a1 = min(s1 + 0.15, nxt - 0.05)
        if a0 <= ts < a1:
            fi = 0.12 if s0 - prev_end > 0.25 else 0.0
            fo = 0.12 if nxt - s1 > 0.25 else 0.0
            a = window(ts, a0, a1, fi, fo) if (fi or fo) else 1.0
            paste_scaled(frame, subtitle_img(text), W / 2, 1015, 1.0, max(a, 0.0) if fi or fo else 1.0)
            break
    return frame


# ------------------------------------------------------------------ sigla e chiusura
INTRO_ICONS = ['flask', 'magnifier', 'tube', 'bulb', 'microscope', 'zucchero', 'riso', 'acqua']


def intro_title(d, t, cx, cy, word, t0, colors, size):
    f = font('title', size)
    total = f.getlength(word)
    x = cx - total / 2
    for i, ch in enumerate(word):
        wch = f.getlength(ch)
        k = out_back(lin(t, t0 + i * 0.07, t0 + i * 0.07 + 0.45), 2.2)
        if k > 0:
            yy = cy - (1 - k) * 260 + 6 * math.sin(t * 3 + i * 0.7) * (t > t0 + 1.5)
            d.text(x + wch / 2, yy + 10, ch, size, (10, 20, 50, int(160 * clamp(k))), 'title')
            d.text(x + wch / 2, yy, ch, size, colors[i % len(colors)] + (int(255 * clamp(k)),), 'title', stroke=7, stroke_fill=(20, 30, 70))
        x += wch


@functools.lru_cache(maxsize=None)
def intro_base():
    return bg_intro().resize((W * SS, H * SS), Image.BILINEAR)


def bubbles(d, t, w, h, n=40, seed=4):
    rng = np.random.default_rng(seed)
    for i in range(n):
        x0, sp, r, ph = rng.uniform(0, w), rng.uniform(60, 160), rng.uniform(5, 18), rng.uniform(0, 10)
        y = h + 30 - ((t + ph) * sp) % (h + 80)
        x = x0 + 14 * math.sin(t * 1.5 + ph)
        d.ellipse(x, y, r, r, fill=(255, 255, 255, 40), outline=(255, 255, 255, 110), width=2)


def compose_intro(t, first_main):
    d = D(intro_base())
    bubbles(d, t, W, H)
    # icone in orbita (pseudo-3D)
    for i, n in enumerate(INTRO_ICONS):
        a = i * 2 * math.pi / len(INTRO_ICONS) + t * 0.5
        k = out_back(lin(t, 0.15 + i * 0.08, 0.75 + i * 0.08))
        depth = math.sin(a)
        x = W / 2 + math.cos(a) * 760 * (0.6 + 0.4 * k)
        y = 420 + depth * 180
        d.sprite(icon(n, 200), x, y, (0.55 + 0.18 * depth) * k, 0.6 + 0.4 * (depth + 1) / 2)
    draw_atom(d, W / 2, 230, 150 * out_back(lin(t, 0.2, 1.0)), t * 1.3 + 1, 1.0)
    intro_title(d, t, W / 2, 470, "PICCOLI", 1.0, [YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE, YELLOW], 190)
    intro_title(d, t, W / 2, 650, "SCIENZIATI", 1.6, [WHITE], 190)
    k = pop(t, 3.0, 0.5)
    if k > 0:
        d.sprite(chip_img("SCOPRIAMO LA SCIENZA!", '#FF5D8F', 58), W / 2, 810, k)
    k = smooth(lin(t, 3.9, 4.6))
    if k > 0:
        d.text(W / 2, 935 + 20 * (1 - k), "Osserviamo, sperimentiamo e impariamo!", 52, (255, 255, 255, int(255 * k)), 'bold',
               stroke=4, stroke_fill=(20, 30, 70, int(255 * k)))
    frame = d.done()
    # transizione a iride verso la puntata
    k = smooth(lin(t, INTRO - 0.8, INTRO))
    if k > 0:
        m = Image.new('L', (W, H), 0)
        R = k * math.hypot(W, H) / 2 + 2
        ImageDraw.Draw(m).ellipse([W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R], fill=255)
        frame.paste(first_main, (0, 0), m)
    return frame


def compose_outro(t, last_main):
    d = D(intro_base())
    bubbles(d, t + 3, W, H, 30, 9)
    confetti(d, t, W, H)
    draw_atom(d, W / 2, 210, 120 * out_back(lin(t, 0.4, 1.2)), t * 1.3, 1.0)
    k = pop(t, 0.9, 0.5)
    if k > 0:
        d.sprite(chip_img("PICCOLI SCIENZIATI", '#1E88E5', 54), W / 2, 390, k)
    intro_title(d, t, W / 2, 560, "Alla prossima", 1.2, [YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE], 150)
    intro_title(d, t, W / 2, 720, "avventura scientifica!", 1.8, [WHITE], 120)
    k = smooth(lin(t, 2.8, 3.4))
    if k > 0:
        d.text(W / 2, 880, "Osserviamo, sperimentiamo e impariamo!", 50, (255, 255, 255, int(255 * k)), 'bold',
               stroke=4, stroke_fill=(20, 30, 70, int(255 * k)))
    frame = d.done()
    k = 1 - smooth(lin(t, 0.0, 0.8))
    if k > 0:
        m = Image.new('L', (W, H), 0)
        R = k * math.hypot(W, H) / 2
        ImageDraw.Draw(m).ellipse([W / 2 - R, H / 2 - R, W / 2 + R, H / 2 + R], fill=255)
        frame.paste(last_main, (0, 0), m)
    f = smooth(lin(t, OUTRO - 0.7, OUTRO))
    if f > 0:
        frame = Image.blend(frame, Image.new('RGB', (W, H), (0, 0, 0)), f)
    return frame


# ------------------------------------------------------------------ lettura del video originale
class Reader:
    def __init__(self, path, start_idx):
        self.path, self.idx, self.last = path, start_idx - 1, None
        self.p = subprocess.Popen(['ffmpeg', '-v', 'error', '-ss', f'{start_idx / FPS:.4f}', '-i', path,
                                   '-vf', f'fps={FPS},scale={VW}:{VH}:flags=lanczos', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                                  stdout=subprocess.PIPE)

    def get(self, n):
        while self.idx < n:
            buf = self.p.stdout.read(VW * VH * 3)
            if len(buf) < VW * VH * 3:
                break
            self.last = Image.frombuffer('RGB', (VW, VH), buf, 'raw', 'RGB', 0, 1)
            self.idx += 1
        return self.last

    def close(self):
        self.p.kill()


def src_index(t): return int(round((t - INTRO) * FPS))


def render_range(src, f0, f1, out, still=None):
    nmax = int(SRC_DUR * FPS) - 1
    need = [min(nmax, max(0, src_index(f / FPS))) for f in range(f0, f1)]
    rd = Reader(src, min(need))
    enc = None
    if not still:
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                                '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        t = f / FPS
        ts = t - INTRO
        if t < INTRO:
            first = compose_main(0.0, rd.get(0)) if t >= INTRO - 0.8 else None
            img = compose_intro(t, first)
        elif ts < SRC_DUR:
            img = compose_main(ts, rd.get(min(nmax, src_index(t))))
        else:
            to = ts - SRC_DUR
            last = compose_main(SRC_DUR - 0.01, rd.get(nmax)) if to < 0.8 else None
            img = compose_outro(to, last)
        if still:
            img.save(still); break
        enc.stdin.write(img.tobytes())
        if (f - f0) % 150 == 0:
            print(f'[{f0}-{f1}] {f}', flush=True)
    rd.close()
    if enc:
        enc.stdin.close(); enc.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--still', type=float, help='salva solo il fotogramma al tempo t (s) come immagine')
    ap.add_argument('--range', help='f0:f1 (uso interno)')
    a = ap.parse_args()
    if a.still is not None:
        f = int(round(a.still * FPS)); render_range(a.src, f, f + 1, None, still=a.out); return
    if a.range:
        f0, f1 = map(int, a.range.split(':')); render_range(a.src, f0, f1, a.out); return
    total = int(round(TOTAL * FPS))
    step = math.ceil(total / a.workers)
    parts, procs = [], []
    tmpdir = os.path.splitext(a.out)[0] + '_parts'
    os.makedirs(tmpdir, exist_ok=True)
    for i in range(a.workers):
        f0, f1 = i * step, min(total, (i + 1) * step)
        p = os.path.join(tmpdir, f'part{i}.mp4'); parts.append(p)
        procs.append(subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), a.src, p, '--range', f'{f0}:{f1}']))
    for p in procs:
        if p.wait() != 0: sys.exit('render fallito')
    lst = os.path.join(tmpdir, 'list.txt')
    with open(lst, 'w') as fh:
        fh.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    subprocess.check_call(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', a.out])
    print('OK', a.out)


if __name__ == '__main__':
    main()
