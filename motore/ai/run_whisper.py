"""Trascrizione con tempi parola per parola (faster-whisper, licenza MIT).

Uso: python run_whisper.py audio.wav <lingua|auto> out.json [modello]
Prova la GPU (modello large-v3-turbo); se non disponibile usa la CPU (modello small).
Scrive {"language": "it", "words": [...], "segments": [{"start","end","text"}]}.
"""
import json
import sys

from faster_whisper import WhisperModel


def load(size):
    if size in ("auto", "large"):
        try:
            return WhisperModel("large-v3-turbo", device="cuda", compute_type="float16")
        except Exception as e:  # noqa: BLE001
            print(f"GPU non disponibile per whisper ({e}); uso la CPU", flush=True)
            return WhisperModel("small", device="cpu", compute_type="int8")
    return WhisperModel(size, device="cpu", compute_type="int8")


def main(audio, lang, out, size="small"):
    model = load(size)
    segs, info = model.transcribe(audio, language=None if lang in ("", "auto") else lang,
                                  word_timestamps=True, vad_filter=True)
    words, segments = [], []
    for s in segs:
        segments.append({"start": float(s.start), "end": float(s.end), "text": s.text.strip()})
        for w in s.words or []:
            words.append({"start": float(w.start), "end": float(w.end), "word": w.word})
    json.dump({"language": info.language, "words": words, "segments": segments}, open(out, "w"), ensure_ascii=False)
    print(f"lingua {info.language}, parole {len(words)}", flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
