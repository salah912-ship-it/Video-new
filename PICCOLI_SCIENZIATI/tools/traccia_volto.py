#!/usr/bin/env python3
"""Traccia la posizione del volto del bambino (solo per guidare gli zoom della telecamera virtuale).

Uso: python3 traccia_volto.py ORIGINALE.mov dati/volto.json
Rilevamento locale con OpenCV (Haar, volto frontale e di profilo), 8 campioni al secondo.
Non modifica il video: produce solo coordinate (t, cx, cy, h) in pixel del video originale.
"""
import json, sys
import cv2

cap = cv2.VideoCapture(sys.argv[1]); fps = cap.get(cv2.CAP_PROP_FPS)
front = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
prof = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')
step = max(1, int(round(fps / 8)))
out, i = [], 0
while cap.grab():
    if i % step == 0:
        _, fr = cap.retrieve()
        g = cv2.equalizeHist(cv2.cvtColor(cv2.resize(fr, (540, 960)), cv2.COLOR_BGR2GRAY))
        fs = list(front.detectMultiScale(g, 1.08, 5, minSize=(45, 45)))
        if not fs:
            fs = list(prof.detectMultiScale(g, 1.08, 5, minSize=(45, 45))) + \
                 [(540 - x - w, y, w, h) for x, y, w, h in prof.detectMultiScale(cv2.flip(g, 1), 1.08, 5, minSize=(45, 45))]
        fs = [f for f in fs if 150 < f[1] * 2 < 1500]          # il volto è sempre nella parte centrale
        if fs:
            x, y, w, h = max(fs, key=lambda f: f[2] * f[3])
            out.append([round(i / fps, 3), float(x + w / 2) * 2, float(y + h / 2) * 2, float(h) * 2])
    i += 1
json.dump(out, open(sys.argv[2], 'w'))
print(len(out), 'rilevamenti')
