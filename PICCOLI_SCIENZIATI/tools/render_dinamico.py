#!/usr/bin/env python3
"""PICCOLI SCIENZIATI: versione "dinamica" 16:9 (1920x1080).

Uso:  python3 render_dinamico.py ORIGINALE.mov USCITA.mp4 [--workers 4] [--still t]

* centro: il video del bambino in una finestra grande (810x900) con una TELECAMERA VIRTUALE:
  primo piano sul volto quando spiega, inquadratura larga quando lavora al tavolo, passaggi morbidi
  e piccoli "colpi di zoom" sulle parole chiave. Il video è solo inquadrato e ingrandito, mai ritoccato.
  La posizione del volto viene da dati/volto.json (traccia_volto.py).
* destra: il pannello delle animazioni, come nella versione precedente (render.py).
* sinistra, senza riquadro: logo, frase del programma e parole che arrivano "da lontano" o "da vicino"
  quando il bambino le pronuncia.
"""
import argparse, json, math, os, subprocess, sys, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from render import (pop, window, lin, smooth, clamp, out_back, out_cubic, font, hexc, chip_img, paste_scaled,
                    phrase_card, keyword_card, logo_block, NAVY, WHITE, SS)
from timeline import *  # noqa

R.VW, R.VH = 1080, 1920          # il lettore restituisce il video originale a piena risoluzione
R.LP = R.RP                      # sfondo: solo il riquadro del pannello destro

# finestra della telecamera
WX, WY, WW, WH = 440, 30, 810, 900
ASPECT = WW / WH
SRC_W, SRC_H = 1080, 1920
LCX = 225                        # centro della colonna sinistra

# ------------------------------------------------------------------ volto (traccia levigata)
_DIR = os.path.dirname(os.path.abspath(__file__))
_raw = np.array(json.load(open(os.path.join(_DIR, 'dati', 'volto.json'))))
# tieni solo rilevamenti plausibili (volto eretto, dimensione normale): nei tratti in cui mescola il volto è chinato
_ok = (_raw[:, 2] < 1000) & (_raw[:, 3] > 150) & (_raw[:, 1] > 300) & (_raw[:, 1] < 800)
_f = _raw[_ok]
_tt = np.arange(0, SRC_DUR + 0.05, 0.05)


def _smooth_track(col, sec=0.6):
    v = np.interp(_tt, _f[:, 0], _f[:, col])
    k = int(sec / 0.05)
    pad = np.pad(v, (k, k), mode='edge')
    ker = np.hanning(2 * k + 1); ker /= ker.sum()
    return np.convolve(pad, ker, mode='valid')


FACE_X, FACE_Y, FACE_H = _smooth_track(1), _smooth_track(2), _smooth_track(3, 1.2)


def face(ts):
    return (float(np.interp(ts, _tt, FACE_X)), float(np.interp(ts, _tt, FACE_Y)), float(np.interp(ts, _tt, FACE_H)))


# ------------------------------------------------------------------ inquadrature
# tipo: L = larga (tavolo e bambino interi), M = mezza figura, P = primo piano
SHOTS = [
    (0.0, 'M'), (1.9, 'P'), (6.9, 'M'), (10.7, 'L'),
    (15.8, 'L'), (18.4, 'M'), (23.0, 'L'),
    (74.3, 'M'), (92.26, 'P'), (97.8, 'M'), (101.74, 'P'), (105.88, 'M'), (108.4, 'L'),
]
PULSES = [3.16, 5.92, 11.3, 13.92, 20.36, EV['magia'], EV['sugar_ok'], EV['soluzione'], 86.4, EV['miscuglio'],
          93.4, 96.6, 100.3, 105.1]


def shot_rect(kind, ts):
    """Rettangolo (cx, cy, h) nel video originale."""
    if kind == 'L':
        return 540.0, 1090.0, 1200.0
    fx, fy, fh = face(ts)
    h = 1010.0 if kind == 'M' else 760.0
    cy = fy + (0.5 - (0.30 if kind == 'M' else 0.36)) * h
    return fx, cy, h


def camera(ts):
    # inquadratura attuale e precedente, passaggio morbido di 0.8 s
    i = max(k for k, (t0, _) in enumerate(SHOTS) if ts >= t0 or k == 0)
    t0, kind = SHOTS[i]
    cur = shot_rect(kind, ts)
    if i > 0 and ts < t0 + 0.8:
        prev = shot_rect(SHOTS[i - 1][1], ts)
        a = smooth(lin(ts, t0, t0 + 0.8))
        cur = tuple(p + (c - p) * a for p, c in zip(prev, cur))
    cx, cy, h = cur
    # respiro lento + colpi di zoom sulle parole
    h *= 1 - 0.018 * math.sin(ts * 0.6)
    for tp in PULSES:
        x = ts - tp
        if 0 <= x < 0.9:
            h *= 1 - 0.055 * math.sin(math.pi * min(1, x / 0.9)) * (1 - x / 0.9 * 0.3)
    h = min(h, SRC_W / ASPECT)
    w = h * ASPECT
    cx = clamp(cx, w / 2, SRC_W - w / 2)
    cy = clamp(cy, h / 2, SRC_H - h / 2)
    return cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2


# ------------------------------------------------------------------ parole "vicino / lontano"
WORDS = [  # (tempo src, parola, colore, da: 'lontano' | 'vicino')
    (3.16, "ESPERIMENTO", '#F5B700', 'lontano'), (5.92, "SOLUZIONE", '#2FC48A', 'vicino'),
    (9.34, "INGREDIENTI", '#FF5D8F', 'lontano'), (11.3, "ZUCCHERO", '#2BA8E0', 'vicino'),
    (13.92, "RISO", '#E0A82B', 'lontano'), (16.6, "SI INIZIA!", '#9B5DE5', 'vicino'),
    (20.36, "ACQUA", '#1E88E5', 'lontano'), (24.6, "VUOTI", '#7A8BA8', 'vicino'),
    (27.74, "MAGIA!", '#9B5DE5', 'lontano'), (33.58, "ZUCCHERO", '#2BA8E0', 'vicino'),
    (36.42, "RISO", '#E0A82B', 'lontano'), (49.26, "MESCOLIAMO!", '#FF8C42', 'vicino'),
    (EV['sugar_ok'], "SCIOLTO!", '#2FC48A', 'lontano'), (86.4, "NON SCIOLTO!", '#FF8C42', 'vicino'),
    (93.4, "DIFFERENZA?", '#FF5D8F', 'lontano'), (100.3, "SI SCIOLGONO", '#2FC48A', 'vicino'),
    (105.1, "NON SI SCIOLGONO", '#FF8C42', 'lontano'), (106.5, "GRAZIE!", '#9B5DE5', 'vicino'),
]
WORD_HOLD = 2.2


@functools.lru_cache(maxsize=None)
def word_img(text, color):
    size = 64
    f = font('title', size)
    while f.getlength(text) > 360 and size > 34:
        size -= 2; f = font('title', size)
    w, h = int(f.getlength(text) + 60), int(size * 1.55)
    rd = R.RD(w, h)
    rd.rrect(4, 8, w, h, h / 2, fill=(0, 0, 0, 80))
    rd.rrect(0, 0, w - 4, h - 6, (h - 6) / 2, fill=hexc(color, 255), outline=(255, 255, 255, 255), width=5)
    rd.text((w - 4) / 2, (h - 6) / 2 + 4, text, size, WHITE, 'title', stroke=0)
    return rd.im.reduce(SS)


def draw_words(frame, ts):
    for i, (t0, text, col, mode) in enumerate(WORDS):
        nxt = WORDS[i + 1][0] if i + 1 < len(WORDS) else 1e9
        t1 = min(t0 + WORD_HOLD, nxt - 0.05)
        if not (t0 <= ts < t1 + 0.45): continue
        im = word_img(text, col)
        a = lin(ts, t0, t0 + 0.45)
        if mode == 'lontano':          # arriva da lontano: piccolo -> grande
            sc = 0.15 + 0.85 * out_back(a, 2.0)
        else:                          # arriva da vicino: enorme -> normale
            sc = 2.6 - 1.6 * out_cubic(a)
        al = smooth(a * 1.6)
        if ts > t1:                    # si allontana
            b = smooth(lin(ts, t1, t1 + 0.45))
            sc *= 1 - 0.6 * b; al *= 1 - b
        y = 720 + 6 * math.sin(ts * 3)
        paste_scaled(frame, im, LCX, y, sc, al)


# ------------------------------------------------------------------ cornice della finestra
@functools.lru_cache(maxsize=None)
def win_mask():
    m = Image.new('L', (WW, WH), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, WW - 1, WH - 1], 30, fill=255)
    return m


@functools.lru_cache(maxsize=16)
def win_deco(color):
    pad = 40
    im = Image.new('RGBA', (WW + 2 * pad, WH + 2 * pad), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([pad - 14, pad - 14, pad + WW + 13, pad + WH + 13], 40, fill=hexc(color, 210))
    im = im.filter(ImageFilter.GaussianBlur(14))
    ImageDraw.Draw(im).rounded_rectangle([pad - 8, pad - 8, pad + WW + 7, pad + WH + 7], 36, fill=(255, 255, 255, 255))
    return im


def current_section(ts):
    idx = 0
    for i, (_, t0, _) in enumerate(SECTIONS):
        if ts >= t0: idx = i
    return idx


# ------------------------------------------------------------------ composizione
def compose_main(ts, src_frame):
    frame = R.bg_main().copy()
    col = SECTIONS[current_section(ts)][2]
    deco = win_deco(col)
    frame.paste(deco, (WX - 40, WY - 40), deco)
    box = camera(ts)
    view = src_frame.resize((WW, WH), Image.BICUBIC, box=box)
    frame.paste(view, (WX, WY), win_mask())
    # nastro della sezione sulla parete in alto (solo dentro la finestra)
    for name, t0, c in SECTIONS:
        if t0 <= ts < t0 + 2.6:
            rb = R.ribbon_img(name, c)
            k = ts - t0
            x = int(WX - rb.width - 20 + (rb.width + 60) * out_back(lin(k, 0.0, 0.5), 1.2) - (WW + rb.width) * smooth(lin(k, 2.15, 2.6)))
            cl, cr = max(0, WX - x), max(0, (x + rb.width) - (WX + WW))
            if rb.width - cl - cr > 4:
                part = rb.crop((cl, 0, rb.width - cr, rb.height))
                frame.paste(part, (x + cl, WY + 26), part)
    # colonna sinistra
    paste_scaled(frame, logo_block(), LCX, 105 + 3 * math.sin(ts * 2), 0.66)
    cy = 370
    if EV['soluzione'] <= ts < 94.4:
        stage = 2 if ts >= EV['miscuglio'] else 1
        k = pop(ts, EV['soluzione'], 0.5) * window(ts, EV['soluzione'], 94.4, 0.01, 0.3)
        paste_scaled(frame, keyword_card(stage), LCX, cy, 0.66 * k)
    else:
        for t0, t1, text in PHRASES:
            if t0 == 52.0: t1 = EV['soluzione']
            if t0 <= ts < t1:
                k = pop(ts, t0, 0.5) * window(ts, t0, t1, 0.01, 0.25)
                paste_scaled(frame, phrase_card(text, col), LCX, cy + 2 * math.sin(ts * 2.5), 0.66 * k)
    draw_words(frame, ts)
    # pannello destro (come prima)
    frame.paste(R.right_panel(ts), (R.RP[0], R.RP[1]))
    # sottotitoli sotto la finestra
    for i, (s0, s1, text) in enumerate(SUBS):
        prev_end = SUBS[i - 1][1] if i else -9
        nxt = SUBS[i + 1][0] if i + 1 < len(SUBS) else 9e9
        a0, a1 = s0 - 0.05, min(s1 + 0.15, nxt - 0.05)
        if a0 <= ts < a1:
            fi = 0.12 if s0 - prev_end > 0.25 else 0.0
            fo = 0.12 if nxt - s1 > 0.25 else 0.0
            a = window(ts, a0, a1, fi, fo) if (fi or fo) else 1.0
            im = R.subtitle_img(text)
            x = clamp(WX + WW / 2, im.width / 2 + 20, 1920 - im.width / 2 - 20)
            paste_scaled(frame, im, x, 1003, 1.0, a)
            break
    return frame


def src_index(t): return int(round((t - INTRO) * FPS))


def render_range(src, f0, f1, out, still=None):
    nmax = int(SRC_DUR * FPS) - 1
    need = [min(nmax, max(0, src_index(f / FPS))) for f in range(f0, f1)]
    rd = R.Reader(src, min(need))
    enc = None
    if not still:
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1920x1080', '-r', str(FPS),
                                '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        t = f / FPS
        ts = t - INTRO
        if t < INTRO:
            img = R.compose_intro(t, compose_main(0.0, rd.get(0)) if t >= INTRO - 0.8 else None)
        elif ts < SRC_DUR:
            img = compose_main(ts, rd.get(min(nmax, src_index(t))))
        else:
            to = ts - SRC_DUR
            img = R.compose_outro(to, compose_main(SRC_DUR - 0.01, rd.get(nmax)) if to < 0.8 else None)
        if still:
            img.save(still); break
        enc.stdin.write(img.tobytes())
        if (f - f0) % 150 == 0: print(f'[{f0}-{f1}] {f}', flush=True)
    rd.close()
    if enc: enc.stdin.close(); enc.wait()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src'); ap.add_argument('out')
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--still', type=float)
    ap.add_argument('--range')
    a = ap.parse_args()
    if a.still is not None:
        f = int(round(a.still * FPS)); render_range(a.src, f, f + 1, None, still=a.out); return
    if a.range:
        f0, f1 = map(int, a.range.split(':')); render_range(a.src, f0, f1, a.out); return
    total = int(round(TOTAL * FPS)); step = math.ceil(total / a.workers)
    tmp = os.path.splitext(a.out)[0] + '_parts'; os.makedirs(tmp, exist_ok=True)
    parts, procs = [], []
    for i in range(a.workers):
        p = os.path.join(tmp, f'part{i}.mp4'); parts.append(p)
        procs.append(subprocess.Popen([sys.executable, '-I', os.path.abspath(__file__), a.src, p, '--range', f'{i * step}:{min(total, (i + 1) * step)}']))
    if any(p.wait() != 0 for p in procs): sys.exit('render fallito')
    lst = os.path.join(tmp, 'list.txt')
    with open(lst, 'w') as fh: fh.writelines(f"file '{os.path.abspath(p)}'\n" for p in parts)
    subprocess.check_call(['ffmpeg', '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', a.out])
    print('OK', a.out)


if __name__ == '__main__':
    main()
