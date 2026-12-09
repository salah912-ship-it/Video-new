#!/usr/bin/env python3
"""Scrive i sottotitoli .srt: tempi del video montato (con la sigla) e del video originale."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from timeline import SUBS, INTRO

def ts(x):
    ms = int(round(x * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for name, off in (("PICCOLI_SCIENZIATI_puntata.srt", INTRO), ("video_originale.srt", 0.0)):
    with open(os.path.join(root, "sottotitoli", name), "w", encoding="utf-8") as f:
        for i, (a, b, t) in enumerate(SUBS, 1):
            f.write(f"{i}\n{ts(a + off)} --> {ts(b + off)}\n{t}\n\n")
