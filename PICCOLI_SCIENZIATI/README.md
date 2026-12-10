# PICCOLI SCIENZIATI · *Scopriamo la scienza!*

**Puntata: "Cosa si scioglie nell'acqua?" — Soluzione e miscuglio**
*Osserviamo, sperimentiamo e impariamo!*

Montaggio del video del piccolo presentatore, pensato per essere proiettato in classe.
Il video originale non è stato modificato: è stato scaricato da Google Drive e usato solo come sorgente.

## File finali

| File | Contenuto |
|---|---|
| `render/PICCOLI_SCIENZIATI_dinamico.mp4` | **versione principale**: 16:9, telecamera virtuale con zoom sul bambino, pannello destro, parole "vicino/lontano" |
| `render/PICCOLI_SCIENZIATI_puntata.mp4` | versione con pannelli laterali fissi (16:9) |
| `render/PICCOLI_SCIENZIATI_verticale.mp4` | versione verticale a schermo intero (1080×1920) |
| `render/PICCOLI_SCIENZIATI_proiettore_16x9.mp4` | la versione verticale adattata al 16:9 con sfondo sfocato |
| `sottotitoli/PICCOLI_SCIENZIATI_puntata.srt` | sottotitoli sincronizzati con il video montato (sono già impressi nel video) |
| `sottotitoli/video_originale.srt` | gli stessi sottotitoli, con i tempi del video originale |
| `sottotitoli/trascrizione.md` | trascrizione completa delle parole del bambino |
| `anteprime/` | fotogrammi di controllo della versione verticale |

Durata: 2 min 3 s (sigla 7 s + video originale 1 min 50 s + chiusura 6 s).

### Versione dinamica (principale)

- **Centro**: il video del bambino in una finestra grande (810×900) con una *telecamera virtuale*. Va in primo piano sul volto
  quando spiega, si allarga quando lavora al tavolo e fa piccoli colpi di zoom sulle parole chiave. Il video è solo
  inquadrato e ingrandito, non è mai ritoccato. La posizione del volto è tracciata in locale con OpenCV
  (`tools/traccia_volto.py` → `tools/dati/volto.json`).
- **Destra**: il pannello con strumenti e animazioni, come nella versione con pannelli.
- **Sinistra**, senza riquadro: logo, frase del programma e parole che arrivano "da lontano" (piccole → grandi) o "da vicino"
  (grandi → normali) quando il bambino le pronuncia.
- **Sotto la finestra**: sottotitoli.

Si rigenera con `python3 tools/render_dinamico.py ORIGINALE.mov uscita.mp4`.

### Versione a schermo intero: dove stanno le grafiche

Il video del bambino occupa tutto lo schermo. Le grafiche stanno solo dove non lo coprono mai:

- **in alto, sulla parete** (sopra y≈480; la testa del bambino in tutto il video non sale mai sopra y≈540):
  logo e sezione, la frase del programma, una "lavagna" di vetro smerigliato con strumenti e animazioni;
- **in basso**, all'altezza delle gambe del tavolino: i sottotitoli.

## Il bambino protagonista

- **Voce originale**: nessuna voce sintetica e nessun filtro. L'audio originale era molto basso (-35 LUFS), quindi
  è stato solo alzato con un guadagno costante di +13 dB, che non cambia il timbro né il modo di parlare.
- **Immagine originale**: il video è intero e solo ridimensionato. Non è tagliato, rallentato, accelerato o ritoccato,
  e il volto non è modificato.
- **Nessuna grafica copre il bambino**: le animazioni stanno nei pannelli ai lati. I nastri delle sezioni passano solo
  sulla parete in alto. I sottotitoli stanno in basso, all'altezza delle gambe del tavolino.
- **Sottotitoli** = le sue parole esatte, trascritte in locale (il file audio non è stato inviato a servizi esterni)
  e sincronizzate parola per parola.

## Struttura della puntata

| Tempo | Sezione | Cosa succede sullo schermo |
|---|---|---|
| 0:00 | **SIGLA** | atomo 3D che ruota, icone scientifiche in orbita, titolo PICCOLI SCIENZIATI, *Scopriamo la scienza!*, slogan |
| 0:07 | **PRESENTAZIONE** | *Benvenuti piccoli scienziati!*, *Oggi facciamo un esperimento!*, parole ESPERIMENTO · SOLUZIONE |
| 0:14 | **MATERIALI** | *Cosa ci serve?*: le schede ZUCCHERO, RISO, ACQUA e 3 BICCHIERI compaiono quando il bambino le nomina |
| 0:34 | **ESPERIMENTO** | *Prepariamo il materiale!*, scintille su "Magia!", zucchero e riso che cadono nei bicchieri 1 e 2 |
| 0:44 | | *Secondo voi, cosa succederà?*: la previsione |
| 0:56 | | "Iniziamo a mescolare": compare il CUCCHIAINO e i bicchieri animati vengono mescolati |
| 0:59 | **OSSERVAZIONE** | *Osserviamo cosa succede!*: lo zucchero si scioglie e non si vede più, il riso resta intero |
| 1:21 | | risultati: ✔ lo zucchero SI È SCIOLTO → **SOLUZIONE** · ✘ il riso NON SI È SCIOLTO → **MISCUGLIO** |
| 1:39 | **SPIEGAZIONE** | *Scopriamo perché!*: lenti d'ingrandimento sulle particelle (acqua, zucchero, riso) |
| 1:53 | **CONCLUSIONE** | *La scienza è divertente!*, riepilogo "Oggi abbiamo imparato" (soluzione = miscuglio omogeneo, miscuglio eterogeneo), coriandoli |
| 1:57 | **CHIUSURA** | *Alla prossima avventura scientifica!* |

Parole scientifiche colorate nei sottotitoli: esperimento, soluzione, miscuglio, zucchero, riso, acqua, bicchiere,
ingredienti, sciolto/sciolgono/sciogliere, mescolare.

## Impaginazione

- **Sinistra**: logo del programma e, da solo e in grande, il cartellino con la frase del momento oppure le parole della scienza.
- **Centro**: il video del bambino.
- **Destra**: strumenti e animazioni dell'esperimento.
- I nomi delle sezioni compaiono in un nastro colorato in alto, sulla parete, all'inizio di ogni sezione.

## Revisione scientifica

- Sciogliere lo zucchero nell'acqua è una **trasformazione fisica**, non chimica. Il bambino dice "esperimento chimico":
  le sue parole restano nei sottotitoli, ma la parola "chimico" non è evidenziata come termine scientifico.
  È uno spunto di discussione per l'insegnante.
- Lo zucchero **non sparisce**: "non si vede più, ma c'è ancora: l'acqua è dolce!".
- La soluzione è un **miscuglio omogeneo**, il miscuglio di acqua e riso è **eterogeneo** (riepilogo finale).

## Audio

- `VOCE_ORIGINALE`: la voce del bambino (solo guadagno lineare).
- `MUSICA`: brano originale composto per il programma (marimba, basso, glockenspiel). Si abbassa di circa 18 dB
  quando il bambino parla e sale nelle pause, nella sigla e nella chiusura.
- `EFFETTI`: "pop" leggeri quando compaiono i cartelli, scintille sulla "magia", campanelli sui risultati.

Musica ed effetti sono generati da codice, senza materiale di terzi. I font Fredoka e Baloo 2 sono sotto licenza
SIL Open Font License (vedi `fonts/`).

## Rigenerare il video

```bash
pip install numpy pillow scipy faster-whisper     # ffmpeg sul PATH
python3 tools/make_audio.py ORIGINALE.mov audio/                     # voce + musica + effetti
python3 tools/render_verticale.py ORIGINALE.mov render/video_senza_audio.mp4   # immagine, schermo intero
# (tools/render.py = versione precedente con pannelli laterali)
ffmpeg -i render/video_senza_audio.mp4 -i audio/MIX_FINALE.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k \
       -shortest -movflags +faststart render/PICCOLI_SCIENZIATI_puntata.mp4
python3 tools/make_subs.py                                           # file .srt
```

Tutti i tempi (sottotitoli, sezioni, comparsa degli strumenti, animazioni) sono in `tools/timeline.py`.

Il video originale (`copy_08B8D3BA-….mov`, 176 MB) non è nel repository perché supera il limite di 100 MB di GitHub:
resta su Google Drive.
