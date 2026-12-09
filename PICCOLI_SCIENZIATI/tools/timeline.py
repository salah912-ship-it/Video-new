"""PICCOLI SCIENZIATI: timeline condivisa (immagine, audio, sottotitoli).

Tutti i tempi "src" sono nel tempo del video originale del bambino (0 – 110.29 s).
Nel montaggio finale il video originale parte dopo la sigla: t_finale = t_src + INTRO.
I tempi delle frasi vengono dalla trascrizione con marcatura per parola (Whisper large-v3, in locale).
"""

FPS = 30
W, H = 1920, 1080
SRC_DUR = 110.29          # durata del video originale
INTRO = 7.0               # sigla animata
OUTRO = 6.0               # chiusura "Alla prossima avventura scientifica!"
TOTAL = INTRO + SRC_DUR + OUTRO

# --- Sottotitoli: parole ORIGINALI del bambino (nessuna riscrittura) ------------------
# (inizio_src, fine_src, testo)
SUBS = [
    (0.00, 1.60, "Ciao amici, come state?"),
    (1.88, 4.10, "Oggi si fanno due esperimenti,"),
    (4.10, 6.90, "sia chimico che di soluzione."),
    (6.92, 10.72, "Per fare l'esperimento abbiamo due ingredienti,"),
    (10.74, 14.85, "lo zucchero e il riso."),
    (15.84, 18.25, "Ed ora si inizia l'esperimento."),
    (18.38, 21.75, "Questo è un bicchiere di acqua pieno."),
    (23.16, 25.85, "Invece questi due sono vuoti."),
    (27.74, 30.45, "Magia, i bicchieri sono pieni."),
    (30.50, 34.26, "Nel primo bicchiere mettiamo lo zucchero"),
    (34.26, 37.30, "e nel secondo mettiamo il riso."),
    (48.90, 50.60, "Iniziamo a mescolare."),
    (74.38, 77.80, "Si nota che lo zucchero si è sciolto totalmente."),
    (77.88, 81.30, "In questo caso si chiama soluzione."),
    (81.40, 85.45, "Invece nel bicchiere del riso si nota"),
    (85.52, 88.98, "che il riso non si è sciolto."),
    (89.00, 92.15, "E in questo caso si chiama miscuglio."),
    (92.26, 94.40, "Sapete qual è la differenza"),
    (94.40, 96.50, "tra il miscuglio e la soluzione?"),
    (96.54, 97.78, "Ora ve lo dico."),
    (97.80, 101.40, "È quando due ingredienti si sciolgono."),
    (101.74, 104.10, "Miscuglio è quando due ingredienti"),
    (104.10, 105.82, "non si riescono a sciogliere."),
    (105.88, 108.40, "Grazie per aver guardato il mio video."),
    (108.56, 109.90, "Ciao ciao!"),
]

# Parole scientifiche evidenziate a colori nei sottotitoli
KEYWORDS = {
    "esperimento": "#FFD23F", "esperimenti": "#FFD23F", "chimico": "#FF8CC6",
    "soluzione": "#3DDC97", "miscuglio": "#FF9F43",
    "zucchero": "#7FD6FF", "riso": "#FFE08A", "acqua": "#5CC8FF",
    "bicchiere": "#B39DFF", "bicchieri": "#B39DFF", "ingredienti": "#FFB3D9",
    "sciolto": "#3DDC97", "sciolgono": "#3DDC97", "sciogliere": "#FF9F43",
    "mescolare": "#FFD23F",
}

# Momenti in cui il voice-activity è presente (per abbassare la musica sotto la voce)
SPEECH = [(s, e) for s, e, _ in SUBS]

# --- Sezioni della puntata --------------------------------------------------------
SECTIONS = [
    # (nome, inizio_src, colore)
    ("PRESENTAZIONE", 0.0, "#FF5D8F"),
    ("MATERIALI", 6.92, "#FF8C42"),
    ("ESPERIMENTO", 27.6, "#F5B700"),
    ("OSSERVAZIONE", 52.0, "#2BB8F0"),
    ("SPIEGAZIONE", 92.26, "#2FC48A"),
    ("CONCLUSIONE", 105.88, "#9B5DE5"),
]

# Frasi del programma (cartellino nel pannello sinistro)
PHRASES = [
    (0.00, 3.85, "Benvenuti piccoli scienziati!"),
    (3.85, 8.60, "Oggi facciamo un esperimento!"),
    (8.60, 16.00, "Cosa ci serve?"),
    (16.00, 37.60, "Prepariamo il materiale!"),
    (37.60, 52.00, "Secondo voi, cosa succederà?"),
    (52.00, 74.30, "Osserviamo cosa succede!"),
    # 80.1 – 94.4: al posto della frase compaiono le parole scientifiche SOLUZIONE / MISCUGLIO
    (94.40, 105.88, "Scopriamo perché!"),
    (105.88, SRC_DUR + 0.5, "La scienza è divertente!"),
]

# Strumenti: compaiono quando il bambino li nomina (parola -> tempo src)
TOOLS = [
    ("zucchero", "ZUCCHERO", 11.30),
    ("riso", "RISO", 13.92),
    ("acqua", "ACQUA", 19.58),
    ("bicchieri", "3 BICCHIERI", 23.92),
    ("cucchiaino", "CUCCHIAINO", 48.90),
]

# Eventi puntuali
EV = dict(
    title_exp=5.92,        # "soluzione" -> titolo dell'esperimento
    magia=27.74,           # "Magia, i bicchieri sono pieni"
    pour_sugar=33.24,      # "mettiamo lo zucchero"
    pour_rice=36.26,       # "mettiamo il riso"
    question=37.60,        # previsione
    stir=48.90,            # "Iniziamo a mescolare"
    observe=52.0,
    stir_end=71.0,
    result=74.30,
    sugar_ok=77.24,        # "si è sciolto totalmente"
    soluzione=80.10,       # parola "soluzione"
    rice_no=87.98,         # "non si è sciolto"
    miscuglio=91.16,       # parola "miscuglio"
    why=92.26,
    def_sol=97.80,
    def_mis=101.74,
    end=105.88,
)
