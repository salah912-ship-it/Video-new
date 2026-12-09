#!/usr/bin/env python3
"""PICCOLI SCIENZIATI: colonna sonora.

Uso: python3 make_audio.py ORIGINALE.mov CARTELLA_USCITA

* VOCE: l'audio originale del bambino, NON elaborato (nessuna voce sintetica, nessun filtro,
  nessuna compressione). Si applica solo un guadagno lineare costante, perché la registrazione
  originale è molto bassa (-35 LUFS) e in classe non si sentirebbe.
* MUSICA: composta qui (marimba, basso, glockenspiel, shaker), quindi libera da diritti.
  Si abbassa automaticamente sotto la voce e torna su nei momenti senza parlato.
* EFFETTI: "pop", "whoosh", scintille e campanelli molto leggeri, sincronizzati con la grafica.
Uscite: VOCE_ORIGINALE.wav, MUSICA.wav, EFFETTI.wav, MIX_FINALE.wav (48 kHz, stereo).
"""
import os, subprocess, sys
import numpy as np
from scipy.signal import butter, sosfilt
from scipy.io import wavfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import *  # noqa

SR = 48000
N = int(TOTAL * SR) + SR // 10
rng = np.random.default_rng(2026)
VOICE_GAIN_DB = 13.0       # solo guadagno lineare (picco originale -14.4 dBFS -> circa -1.4 dBFS)

BPM = 104.0
BEAT = 60 / BPM


def lp(x, f): return sosfilt(butter(2, f / (SR / 2), 'low', output='sos'), x)
def hp(x, f): return sosfilt(butter(2, f / (SR / 2), 'high', output='sos'), x)
def midi(n): return 440.0 * 2 ** ((n - 69) / 12)


def add(buf, t0, sig, gain=1.0):
    i0 = int(t0 * SR)
    if i0 >= len(buf) or i0 + len(sig) <= 0: return
    s0 = max(0, -i0); i0 = max(0, i0)
    n = min(len(sig) - s0, len(buf) - i0)
    buf[i0:i0 + n] += sig[s0:s0 + n] * gain


def marimba(f, dur=0.6):
    t = np.arange(int(dur * SR)) / SR
    e = np.exp(-t * 7) * np.minimum(1, t / 0.003)
    return (np.sin(2 * np.pi * f * t) + 0.28 * np.sin(2 * np.pi * f * 3.98 * t) * np.exp(-t * 18)) * e


def glock(f, dur=1.2):
    t = np.arange(int(dur * SR)) / SR
    e = np.exp(-t * 3.2) * np.minimum(1, t / 0.002)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t * 6)
            + 0.2 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t * 10)) * e


def bass(f, dur):
    t = np.arange(int(dur * SR)) / SR
    e = np.minimum(1, t / 0.01) * np.exp(-t * 2.2)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * e


def shaker(dur=0.08):
    n = int(dur * SR)
    return hp(rng.standard_normal(n), 6000) * np.exp(-np.arange(n) / SR * 60)


# Do – Sol – Lam – Fa
CHORDS = [(48, [60, 64, 67, 72]), (43, [59, 62, 67, 71]), (45, [57, 60, 64, 69]), (41, [57, 60, 65, 69])]
MELODY = [  # sigla: (battito, nota, durata in battiti)
    (0, 72, 1), (1, 76, 1), (2, 79, 1.5), (3.5, 76, 0.5), (4, 74, 1), (5, 79, 1), (6, 83, 2),
    (8, 81, 1), (9, 79, 1), (10, 76, 1.5), (11.5, 79, 0.5), (12, 77, 1), (13, 76, 0.5), (13.5, 74, 0.5), (14, 72, 2)]


def music_part(t0, t1, melody_at=None, energy=1.0):
    out = np.zeros(N)
    nb = int((t1 - t0) / BEAT) + 1
    for b in range(nb):
        tb = t0 + b * BEAT
        if tb >= t1: break
        root, ch = CHORDS[(b // 4) % 4]
        if b % 4 == 0:
            add(out, tb, bass(midi(root), BEAT * 4), 0.55)
        if b % 2 == 1:
            add(out, tb, bass(midi(root + 7), BEAT * 1.5), 0.25)
        for k in range(2):
            n = ch[(b * 2 + k) % 4]
            add(out, tb + k * BEAT / 2, marimba(midi(n)), 0.32 * energy)
        if energy > 0.6:
            for k in range(2):
                add(out, tb + k * BEAT / 2, shaker(), 0.05 * (1.4 if k else 0.8))
    if melody_at is not None:
        for b, n, d in MELODY:
            add(out, melody_at + b * BEAT, glock(midi(n), max(0.5, d * BEAT + 0.4)), 0.30)
    return out


def env_curve(points):
    tt = np.arange(N) / SR
    xs, ys = zip(*points)
    return np.interp(tt, xs, ys)


def smooth_env(e, sec):
    k = int(sec * SR)
    c = np.cumsum(np.insert(e, 0, 0))
    out = (c[k:] - c[:-k]) / k
    return np.concatenate([out, np.full(len(e) - len(out), out[-1])])


# ------------------------------------------------------------------ effetti
def pop_sfx():
    t = np.arange(int(0.12 * SR)) / SR
    f = 500 + 900 * np.exp(-t * 40)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35)


def whoosh_sfx(d=0.6):
    n = int(d * SR); t = np.arange(n) / SR
    x = rng.standard_normal(n)
    x = lp(hp(x, 400), 3500)
    return x * np.sin(np.pi * t / d) ** 2 * 0.6


def sparkle_sfx():
    out = np.zeros(int(1.6 * SR))
    for i in range(14):
        add_local(out, i * 0.08 + rng.uniform(0, 0.04), glock(midi(84 + int(rng.integers(0, 12))), 0.5), 0.35)
    return out


def ding_sfx(n=79):
    return glock(midi(n), 1.2) + 0.6 * glock(midi(n + 7), 1.2)


def sprinkle_sfx(d=1.4):
    out = np.zeros(int(d * SR))
    for i in range(60):
        tt = rng.uniform(0, d - 0.05)
        seg = hp(rng.standard_normal(int(0.01 * SR)), 3000) * np.hanning(int(0.01 * SR))
        add_local(out, tt, seg, 0.25)
    return out


def add_local(buf, t0, sig, g):
    i0 = int(t0 * SR); n = min(len(sig), len(buf) - i0)
    if n > 0: buf[i0:i0 + n] += sig[:n] * g


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    os.makedirs(outdir, exist_ok=True)
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', src, '-vn', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.float32).reshape(-1, 2).astype(np.float64)
    voice = np.zeros((N, 2))
    i0 = int(INTRO * SR)
    n = min(len(v), N - i0)
    voice[i0:i0 + n] = v[:n] * 10 ** (VOICE_GAIN_DB / 20)

    # musica
    I = INTRO
    m = music_part(0.0, I + 0.4, melody_at=0.25, energy=1.0)
    m += music_part(I + 0.4, I + SRC_DUR, None, 0.85)
    m += music_part(I + SRC_DUR - 0.2, TOTAL, melody_at=I + SRC_DUR + 0.3, energy=1.0)
    m = lp(m, 7000)
    # livello: piena nella sigla/chiusura, bassa sotto la voce, media nelle pause
    speech = np.zeros(N)
    for s0, s1 in SPEECH:
        speech[int((I + s0 - 0.15) * SR):int((I + s1 + 0.3) * SR)] = 1
    duck = 1 - smooth_env(speech, 0.35)
    lvl = 0.10 + 0.30 * duck                  # sotto voce ~ -20 dB rispetto alle pause
    shape = env_curve([(0, 1.0), (I - 0.6, 1.0), (I + 0.6, 0.0), (I + SRC_DUR - 0.6, 0.0), (I + SRC_DUR + 0.5, 1.0), (TOTAL, 1.0)])
    lvl = lvl * (1 - shape) + 0.85 * shape
    fade = env_curve([(0, 0), (0.15, 1), (TOTAL - 1.2, 1), (TOTAL, 0)])
    m = m * lvl * fade
    m *= 0.22 / (np.sqrt(np.mean(m[: int(I * SR)] ** 2)) + 1e-9) * 0.35
    music = np.stack([m, np.roll(m, int(0.004 * SR))], 1)

    # effetti
    fx = np.zeros(N)
    for t0, t1, _ in PHRASES:
        add(fx, I + t0, pop_sfx(), 0.10)
    for _, _, tt in TOOLS:
        add(fx, I + tt, pop_sfx(), 0.10)
    for _, t0, _ in SECTIONS:
        add(fx, I + t0 - 0.05, whoosh_sfx(), 0.10)
    add(fx, I + EV['magia'], sparkle_sfx(), 0.16)
    add(fx, I + EV['pour_sugar'] - 0.6, sprinkle_sfx(), 0.10)
    add(fx, I + EV['pour_rice'] - 0.6, sprinkle_sfx(), 0.10)
    for k in ('sugar_ok', 'soluzione', 'rice_no', 'miscuglio'):
        add(fx, I + EV[k], ding_sfx(79 if k != 'rice_no' else 74), 0.07)
    add(fx, 1.0, whoosh_sfx(0.9), 0.18)
    for i in range(7):
        add(fx, 1.0 + i * 0.07 + 0.3, pop_sfx(), 0.08)
    add(fx, 3.0, sparkle_sfx(), 0.14)
    add(fx, I - 0.8, whoosh_sfx(0.8), 0.16)
    add(fx, I + SRC_DUR, whoosh_sfx(0.8), 0.16)
    add(fx, I + SRC_DUR + 1.2, sparkle_sfx(), 0.14)
    effects = np.stack([fx, fx], 1)

    mix = voice + music + effects
    peak = np.abs(mix).max()
    if peak > 0.97:
        print(f'attenzione: picco {peak:.2f}, riduco musica ed effetti')
    mix = np.clip(mix, -0.99, 0.99)
    for name, a in (('VOCE_ORIGINALE', voice), ('MUSICA', music), ('EFFETTI', effects), ('MIX_FINALE', mix)):
        wavfile.write(os.path.join(outdir, name + '.wav'), SR, (np.clip(a, -1, 1) * 32767).astype(np.int16))
    print('picco mix', round(20 * np.log10(peak + 1e-9), 2), 'dBFS')


if __name__ == '__main__':
    main()
