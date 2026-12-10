#!/usr/bin/env python3
"""PICCOLI SCIENZIATI: versione a schermo intero (verticale 1080x1920), grafica direttamente sul video.

Uso:  python3 render_verticale.py ORIGINALE.mov USCITA.mp4 [--workers 4] [--still t]

Il video del bambino occupa tutto lo schermo. Le grafiche stanno SOLO in zone che non lo coprono mai:
  * fascia alta (y 0–480), sulla parete: logo, sezione, frase del programma e una "lavagna trasparente"
    con strumenti e animazioni; la testa del bambino in tutto il video non sale mai sopra y≈540;
  * fascia bassa (y≈1800), all'altezza delle gambe del tavolino: sottotitoli.
Riusa disegni, icone e animazioni di render.py.
"""
import argparse, math, os, subprocess, sys, functools
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import render as R
from render import (D, SS, pop, window, lin, smooth, clamp, out_back, out_cubic, font, hexc, chip_img, tool_card,
                    sugar_contents, rice_contents, draw_stir_spoon, swirl, draw_glass, draw_check, draw_cross,
                    draw_atom, draw_star, sphere, rice_pts, wrap, icon, intro_title, bubbles, confetti, logo_block,
                    sub_tokens, paste_scaled, NAVY, WHITE, YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE)
from timeline import *  # noqa

W, H = 1080, 1920
R.W, R.H = W, H                 # sfondi di sigla e chiusura in verticale
R.VW, R.VH = W, H               # il video originale a piena risoluzione
CA_Y, CA_H = 190, 290           # "lavagna" delle animazioni (sempre sopra la testa del bambino)
CA_BOX = (24, CA_Y, W - 24, CA_Y + CA_H)


def current_section(ts):
    idx = 0
    for i, (_, t0, _) in enumerate(SECTIONS):
        if ts >= t0: idx = i
    return idx


# ------------------------------------------------------------------ elementi della fascia alta
@functools.lru_cache(maxsize=None)
def banner_img(text, color):
    size = 52
    f = font('bold', size)
    while f.getlength(text) > 880 and size > 36:
        size -= 2; f = font('bold', size)
    w, h = int(f.getlength(text) + 150), 80
    rd = R.RD(w, h)
    rd.rrect(4, 8, w, h, 40, fill=(0, 0, 0, 70))
    rd.rrect(0, 0, w - 4, h - 6, 37, fill=(255, 255, 255, 255), outline=hexc(color, 255), width=5)
    rd.ellipse(40, (h - 6) / 2, 26, 26, fill=hexc(color, 255))
    draw_star(rd, 40, (h - 6) / 2, 17, (255, 255, 255, 255))
    rd.text(78, (h - 6) / 2 + 2, text, size, NAVY, 'bold', 'lm')
    return rd.im.reduce(SS)


@functools.lru_cache(maxsize=None)
def section_chip(i):
    name, _, col = SECTIONS[i]
    return chip_img(f"{i + 1} · {name}", col, 28).reduce(SS)


@functools.lru_cache(maxsize=None)
def keyword_banner(stage):
    a = chip_img("SOLUZIONE", '#2FC48A', 44).reduce(SS)
    b = chip_img("MISCUGLIO", '#FF8C42', 44).reduce(SS) if stage >= 2 else chip_img("  ?  ", (255, 255, 255, 255), 44, (180, 185, 200)).reduce(SS)
    w, h = a.width + b.width + 30, max(a.height, b.height)
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    im.paste(a, (0, (h - a.height) // 2), a)
    im.paste(b, (a.width + 30, (h - b.height) // 2), b)
    return im


@functools.lru_cache(maxsize=None)
def card_mask():
    m = Image.new('L', (CA_BOX[2] - CA_BOX[0], CA_BOX[3] - CA_BOX[1]), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, m.width - 1, m.height - 1], 34, fill=255)
    return m


@functools.lru_cache(maxsize=16)
def card_border(color):
    w, h = CA_BOX[2] - CA_BOX[0], CA_BOX[3] - CA_BOX[1]
    im = Image.new('RGBA', (w + 20, h + 20), (0, 0, 0, 0))
    ImageDraw.Draw(im).rounded_rectangle([10, 10, w + 9, h + 9], 34, outline=hexc(color, 255), width=5)
    ImageDraw.Draw(im).rounded_rectangle([14, 14, w + 5, h + 5], 31, outline=(255, 255, 255, 120), width=2)
    return im


def frosted_card(frame, color, k=1.0):
    """Lavagna di vetro smerigliato sulla parete: sfoca e scurisce ciò che c'è dietro."""
    if k <= 0.01: return
    reg = frame.crop(CA_BOX).filter(ImageFilter.BoxBlur(14))
    reg = Image.blend(reg, Image.new('RGB', reg.size, (18, 34, 80)), 0.62)
    m = card_mask() if k >= 0.999 else card_mask().point(lambda v: int(v * k))
    frame.paste(reg, CA_BOX[:2], m)
    if k >= 0.999:
        b = card_border(color)
        frame.paste(b, (CA_BOX[0] - 10, CA_BOX[1] - 10), b)


# ------------------------------------------------------------------ contenuti della lavagna (coordinate locali 1080 x 290)
C1, C2 = 330, 750
GBY, GW, GH = 268, 150, 212
LX, RX = 140, 940          # colonne di testo a sinistra e a destra dei bicchieri


def note(d, x, y, text, size, k, width=250, color=WHITE):
    for j, ln in enumerate(wrap(text, font('bold', size), width)):
        d.text(x, y + j * size * 1.18, ln, size, color + (int(255 * clamp(k)),), 'bold')


def board(d, ts):
    # --- A. presentazione
    if ts < 6.92:
        draw_atom(d, 190, 145, 105, ts + 3, 1.0)
        k = pop(ts, 1.9)
        if k > 0: note(d, 650, 70, "Cosa si scioglie nell'acqua?", 44, k, 640)
        k = pop(ts, 3.16)
        if k > 0: d.sprite(chip_img("ESPERIMENTO", '#F5B700', 40), 540, 165, k)
        k = pop(ts, EV['title_exp'])
        if k > 0: d.sprite(chip_img("SOLUZIONE", '#2FC48A', 40), 800, 165, k)
        return
    # --- B. materiali
    if ts < 30.5:
        for (key, label, tt), x in zip(TOOLS[:4], (155, 400, 680, 925)):
            gfull = round(smooth(lin(ts, EV['magia'], EV['magia'] + 0.6)) * 10) / 10 if key == 'bicchieri' else 0.0
            rev = ts >= tt
            sc = 0.74 * ((0.6 + 0.4 * pop(ts, tt, 0.5)) if rev else 1.0)
            d.sprite(tool_card(key, label, rev, gfull), x, 145, sc)
        m = ts - EV['magia']
        if 0 <= m < 2.4:
            for j in range(14):
                ang = j * 2 * math.pi / 14 + m
                rr = 30 + 120 * out_cubic(m / 1.2)
                draw_star(d, 925 + rr * math.cos(ang), 140 + rr * math.sin(ang) * 0.7, 12 * (1 - m / 3),
                          (255, 230, 90, int(255 * clamp(1.6 - m / 1.4))), m * 3 + j)
            d.sprite(chip_img("MAGIA!", '#9B5DE5', 34), 925, 40, pop(ts, EV['magia']))
        return
    # --- C/D/E/F. i due bicchieri
    if ts < EV['why']:
        mode_s = mode_r = 'pour'
        if EV['stir'] <= ts < EV['result']: mode_s = mode_r = 'stir'
        if ts >= EV['result']: mode_s, mode_r = 'done', 'stir'
        cs = sugar_contents(ts, EV['pour_sugar'] - 0.9, mode_s)
        cr = rice_contents(ts, EV['pour_rice'] - 0.9, mode_r)

        def with_spoon(fn):
            def f(dd, g):
                draw_stir_spoon(dd, g, ts, False); fn(dd, g); swirl(dd, g, ts); draw_stir_spoon(dd, g, ts, True)
            return f
        draw_glass(d, C1, GBY, GW, GH, 0.82, with_spoon(cs), lw=4)
        draw_glass(d, C2, GBY, GW, GH, 0.82, with_spoon(cr), lw=4)
        for t0, cx in ((EV['pour_sugar'] - 1.2, C1), (EV['pour_rice'] - 1.2, C2)):
            k = window(ts, t0, t0 + 2.4, 0.3, 0.4)
            if k > 0:
                tilt = smooth(lin(ts, t0 + 0.2, t0 + 0.8))
                d.sprite(icon('cucchiaino', 200), cx + 95, 30, 0.0001 + 0.6 * k, k, rot=40 - 50 * tilt)
        if ts >= 31.0: d.sprite(chip_img("1 · ZUCCHERO", '#2BA8E0', 28), LX, 55, pop(ts, 31.6))
        if ts >= 34.3: d.sprite(chip_img("2 · RISO", '#E0A82B', 28), RX, 55, pop(ts, 34.8))
        mid = 540
        if EV['question'] <= ts < EV['stir']:
            for i, cx in enumerate((C1, C2)):
                b = math.sin(ts * 3 + i) * 6
                d.ellipse(cx + 100, 60 + b, 30, 30, fill=(255, 255, 255, 255), outline=YELLOW + (255,), width=4)
                d.text(cx + 100, 63 + b, "?", 44, PINK, 'title')
            k = pop(ts, EV['question'] + 0.6)
            if k > 0:
                note(d, mid, 135, "Si scioglierà?", 34, k, 200)
        if EV['stir'] <= ts < EV['observe'] + 4:
            k = pop(ts, EV['stir']) * window(ts, EV['stir'], EV['observe'] + 4, 0.01, 0.4)
            d.sprite(chip_img("CUCCHIAINO", '#FF8C42', 26), mid, 150, k)
        if EV['observe'] + 6 <= ts < EV['result']:
            note(d, LX, 125, "Lo zucchero non si vede più...", 31, pop(ts, EV['observe'] + 6), 230)
            if ts > 62: note(d, RX, 125, "...il riso resta intero!", 31, pop(ts, 62), 230)
        if ts >= EV['result']:
            k = pop(ts, EV['sugar_ok'])
            if k > 0:
                draw_check(d, C1 + 92, 70, 32 * k)
                d.sprite(chip_img("SI È SCIOLTO!", '#2FC48A', 26), LX, 135, k)
            k = pop(ts, EV['soluzione'], 0.55)
            if k > 0: d.sprite(chip_img("SOLUZIONE", '#2FC48A', 38), LX, 215, k)
            k = pop(ts, EV['rice_no'])
            if k > 0:
                draw_cross(d, C2 + 92, 70, 32 * k)
                d.sprite(chip_img("NON SI È SCIOLTO!", '#FF8C42', 22), RX, 135, k)
            k = pop(ts, EV['miscuglio'], 0.55)
            if k > 0: d.sprite(chip_img("MISCUGLIO", '#FF8C42', 38), RX, 215, k)
        return
    # --- G. spiegazione: lenti sulle particelle
    if ts < EV['end']:
        for idx, (cx, tx, t0, hi0, hi1, label, col, txt, leg) in enumerate((
                (150, 400, EV['why'] + 0.3, EV['def_sol'], EV['def_mis'], "SOLUZIONE", '#2FC48A',
                 "Non lo vedi più, ma c'è ancora: l'acqua è dolce!", 'zucchero'),
                (690, 935, EV['why'] + 1.2, EV['def_mis'], EV['end'], "MISCUGLIO", '#FF8C42',
                 "Non si scioglie: lo vedi ancora!", 'riso'))):
            k = pop(ts, t0, 0.5)
            if k <= 0: continue
            hi = window(ts, hi0, hi1, 0.3, 0.3)
            cy, Rr = 145, 112 * k * (1 + 0.05 * hi)
            d.line([(cx + Rr * 0.7, cy + Rr * 0.7), (cx + Rr * 1.0, cy + Rr * 1.0)], fill=(255, 179, 71, 255), width=18 * k)
            d.ellipse(cx, cy, Rr, Rr, fill=(36, 98, 170, 255), outline=(255, 255, 255, 255), width=8 * k)
            if hi > 0: d.ellipse(cx, cy, Rr + 11, Rr + 11, outline=hexc(col, int(255 * hi)), width=7)
            rng = R.np.random.default_rng(7 + idx)
            grains = [(-30, 42, 0.5), (34, 52, -0.3), (4, 8, 1.2)] if idx == 1 else []
            s = 0.83
            for gx_ in range(-5, 6):
                for gy_ in range(-5, 6):
                    px = (gx_ * 24.5 + rng.uniform(-6, 6) + 4 * math.sin(ts * 3 + gx_ * 1.7 + gy_)) * s
                    py = (gy_ * 24.5 + rng.uniform(-6, 6) + 4 * math.cos(ts * 2.6 + gy_ * 1.3 + gx_)) * s
                    is_sugar = (idx == 0) and rng.uniform() < 0.33
                    if px * px + py * py > 100 ** 2: continue
                    if any(((px - gx) * math.cos(a) + (py - gy) * math.sin(a)) ** 2 / 47 ** 2 +
                           (-(px - gx) * math.sin(a) + (py - gy) * math.cos(a)) ** 2 / 19 ** 2 < 1 for gx, gy, a in grains):
                        continue
                    c = (250, 250, 255) if is_sugar else (90, 175, 255)
                    d.sprite(sphere(c, 8 if is_sugar else 9), cx + px * k, cy + py * k, k)
            for gx, gy, a in grains:
                d.poly(rice_pts(cx + gx * k, cy + gy * k, 90 * k, 34 * k, a, 24), fill=(255, 249, 228, 255), outline=(200, 178, 130, 255), width=2.5)
            d.sprite(chip_img(label, col, 32), tx, 42, k)
            note(d, tx, 100, txt, 28, k, 250)
            if k >= 0.99:
                d.sprite(sphere((90, 175, 255), 9), tx - 95, 262, 1); d.text(tx - 80, 262, "acqua", 22, WHITE, 'semi', 'lm')
                if leg == 'zucchero':
                    d.sprite(sphere((250, 250, 255), 8), tx + 5, 262, 1); d.text(tx + 20, 262, "zucchero", 22, WHITE, 'semi', 'lm')
                else:
                    d.poly(rice_pts(tx + 12, 262, 30, 13, 0.3), fill=(255, 249, 228, 255)); d.text(tx + 32, 262, "riso", 22, WHITE, 'semi', 'lm')
        return
    # --- H. conclusione
    confetti(d, ts - EV['end'], W, CA_H)
    for lab, col, txt, sub, x, t0 in (("SOLUZIONE", '#2FC48A', "si scioglie", "(miscuglio omogeneo)", 280, EV['end'] + 0.3),
                                      ("MISCUGLIO", '#FF8C42', "non si scioglie", "(miscuglio eterogeneo)", 790, EV['end'] + 0.8)):
        k = pop(ts, t0, 0.5)
        if k <= 0: continue
        d.rrect(x - 230 * k, 145 - 110 * k, x + 230 * k, 145 + 110 * k, 30 * k, fill=(255, 255, 255, 255))
        d.sprite(chip_img(lab, col, 38), x, 145 - 55 * k, k)
        d.text(x, 145 + 20 * k, "= " + txt, 38 * k, NAVY, 'bold')
        d.text(x, 145 + 68 * k, sub, 26 * k, (110, 120, 150), 'semi')


# ------------------------------------------------------------------ sottotitoli
@functools.lru_cache(maxsize=None)
def subtitle_img_v(text):
    size = 48
    while True:
        f = font('semi', size)
        toks = sub_tokens(text)
        sp = f.getlength(' ')
        tw = sum(f.getlength(w) for w, _ in toks) + sp * (len(toks) - 1)
        if tw <= 960 or size <= 34: break
        size -= 2
    pw, ph = int(tw + 70), int(size * 1.6)
    im = Image.new('RGBA', (pw, ph), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    dr.rounded_rectangle([0, 0, pw - 1, ph - 1], ph // 2, fill=(12, 22, 48, 225), outline=(255, 255, 255, 90), width=2)
    x = 35
    for w, col in toks:
        dr.text((x, ph / 2 + 2), w, font=f, fill=hexc(col) if col else (255, 255, 255), anchor='lm',
                stroke_width=2 if col else 0, stroke_fill=(12, 22, 48))
        x += f.getlength(w) + sp
    return im


def draw_subs(frame, ts):
    for i, (s0, s1, text) in enumerate(SUBS):
        prev_end = SUBS[i - 1][1] if i else -9
        nxt = SUBS[i + 1][0] if i + 1 < len(SUBS) else 9e9
        a0, a1 = s0 - 0.05, min(s1 + 0.15, nxt - 0.05)
        if a0 <= ts < a1:
            fi = 0.12 if s0 - prev_end > 0.25 else 0.0
            fo = 0.12 if nxt - s1 > 0.25 else 0.0
            a = window(ts, a0, a1, fi, fo) if (fi or fo) else 1.0
            paste_scaled(frame, subtitle_img_v(text), W / 2, 1838, 1.0, a)
            break


# ------------------------------------------------------------------ composizione
def compose_main(ts, vframe):
    frame = vframe.copy()
    sec = current_section(ts)
    col = SECTIONS[sec][2]
    # riga 1: logo e sezione
    paste_scaled(frame, logo_block(), 24 + 128, 58 + 2 * math.sin(ts * 2), 0.45)
    sc = section_chip(sec)
    k = pop(ts, SECTIONS[sec][1], 0.5)
    paste_scaled(frame, sc, W - 24 - sc.width / 2, 58, 0.7 + 0.3 * k + 0.25 * window(ts, SECTIONS[sec][1], SECTIONS[sec][1] + 1.2, 0.01, 0.6))
    # riga 2: frase del programma oppure parole della scienza
    if EV['soluzione'] <= ts < 94.4:
        kb = keyword_banner(2 if ts >= EV['miscuglio'] else 1)
        k = pop(ts, EV['soluzione'], 0.5) * window(ts, EV['soluzione'], 94.4, 0.01, 0.3)
        paste_scaled(frame, kb, W / 2, 145, k)
    else:
        for t0, t1, text in PHRASES:
            if t0 == 52.0: t1 = EV['soluzione']
            if t0 <= ts < t1:
                k = pop(ts, t0, 0.5) * window(ts, t0, t1, 0.01, 0.25)
                paste_scaled(frame, banner_img(text, col), W / 2, 145, k)
    # riga 3: lavagna con animazioni
    kc = smooth(lin(ts, 0.0, 0.5))
    frosted_card(frame, col, kc)
    if kc > 0.5:
        base = frame.crop((0, CA_Y, W, CA_Y + CA_H)).resize((W * SS, CA_H * SS), Image.BILINEAR)
        d = D(base)
        board(d, ts)
        frame.paste(d.done(), (0, CA_Y))
    draw_subs(frame, ts)
    return frame


@functools.lru_cache(maxsize=None)
def intro_base():
    return R.bg_intro().resize((W * SS, H * SS), Image.BILINEAR)


def iris(frame, other, k, grow=True):
    if k <= 0: return frame
    m = Image.new('L', (W, H), 0)
    Rr = k * math.hypot(W, H) / 2 + 2
    ImageDraw.Draw(m).ellipse([W / 2 - Rr, H / 2 - Rr, W / 2 + Rr, H / 2 + Rr], fill=255)
    frame.paste(other, (0, 0), m)
    return frame


def compose_intro(t, first_main):
    d = D(intro_base())
    bubbles(d, t, W, H, 45)
    for i, n in enumerate(R.INTRO_ICONS):
        a = i * 2 * math.pi / len(R.INTRO_ICONS) + t * 0.5
        k = out_back(lin(t, 0.15 + i * 0.08, 0.75 + i * 0.08))
        depth = math.sin(a)
        d.sprite(icon(n, 200), W / 2 + math.cos(a) * 400 * (0.6 + 0.4 * k), 1560 + depth * 130,
                 (0.6 + 0.2 * depth) * k, 0.6 + 0.4 * (depth + 1) / 2)
    draw_atom(d, W / 2, 470, 190 * out_back(lin(t, 0.2, 1.0)), t * 1.3 + 1, 1.0)
    intro_title(d, t, W / 2, 820, "PICCOLI", 1.0, [YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE, YELLOW], 175)
    intro_title(d, t, W / 2, 1000, "SCIENZIATI", 1.6, [WHITE], 165)
    k = pop(t, 3.0, 0.5)
    if k > 0: d.sprite(chip_img("SCOPRIAMO LA SCIENZA!", '#FF5D8F', 54), W / 2, 1170, k)
    k = smooth(lin(t, 3.9, 4.6))
    if k > 0:
        for j, ln in enumerate(("Osserviamo, sperimentiamo", "e impariamo!")):
            d.text(W / 2, 1310 + j * 66 + 20 * (1 - k), ln, 54, (255, 255, 255, int(255 * k)), 'bold', stroke=4, stroke_fill=(20, 30, 70, int(255 * k)))
    frame = d.done()
    return iris(frame, first_main, smooth(lin(t, INTRO - 0.8, INTRO))) if first_main is not None else frame


def compose_outro(t, last_main):
    d = D(intro_base())
    bubbles(d, t + 3, W, H, 35, 9)
    confetti(d, t, W, H)
    draw_atom(d, W / 2, 390, 150 * out_back(lin(t, 0.4, 1.2)), t * 1.3, 1.0)
    k = pop(t, 0.9, 0.5)
    if k > 0: d.sprite(chip_img("PICCOLI SCIENZIATI", '#1E88E5', 54), W / 2, 640, k)
    intro_title(d, t, W / 2, 830, "Alla prossima", 1.2, [YELLOW, PINK, CYAN, GREEN, ORANGE, PURPLE], 130)
    intro_title(d, t, W / 2, 990, "avventura", 1.7, [WHITE], 130)
    intro_title(d, t, W / 2, 1150, "scientifica!", 2.1, [WHITE], 130)
    k = smooth(lin(t, 3.0, 3.6))
    if k > 0:
        for j, ln in enumerate(("Osserviamo, sperimentiamo", "e impariamo!")):
            d.text(W / 2, 1360 + j * 66, ln, 52, (255, 255, 255, int(255 * k)), 'bold', stroke=4, stroke_fill=(20, 30, 70, int(255 * k)))
    frame = d.done()
    if last_main is not None:
        k = 1 - smooth(lin(t, 0.0, 0.8))
        if k > 0:
            m = Image.new('L', (W, H), 0)
            Rr = k * math.hypot(W, H) / 2
            ImageDraw.Draw(m).ellipse([W / 2 - Rr, H / 2 - Rr, W / 2 + Rr, H / 2 + Rr], fill=255)
            frame.paste(last_main, (0, 0), m)
    f = smooth(lin(t, OUTRO - 0.7, OUTRO))
    return Image.blend(frame, Image.new('RGB', (W, H), (0, 0, 0)), f) if f > 0 else frame


def src_index(t): return int(round((t - INTRO) * FPS))


def render_range(src, f0, f1, out, still=None):
    nmax = int(SRC_DUR * FPS) - 1
    need = [min(nmax, max(0, src_index(f / FPS))) for f in range(f0, f1)]
    rd = R.Reader(src, min(need))
    enc = None
    if not still:
        enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS),
                                '-i', '-', '-c:v', 'libx264', '-preset', 'medium', '-crf', '19', '-pix_fmt', 'yuv420p',
                                '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', out], stdin=subprocess.PIPE)
    for f in range(f0, f1):
        t = f / FPS
        ts = t - INTRO
        if t < INTRO:
            img = compose_intro(t, compose_main(0.0, rd.get(0)) if t >= INTRO - 0.8 else None)
        elif ts < SRC_DUR:
            img = compose_main(ts, rd.get(min(nmax, src_index(t))))
        else:
            to = ts - SRC_DUR
            img = compose_outro(to, compose_main(SRC_DUR - 0.01, rd.get(nmax)) if to < 0.8 else None)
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
