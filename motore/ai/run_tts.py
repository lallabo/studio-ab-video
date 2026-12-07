"""Voce clonata con Chatterbox Multilingual (open-source, licenza MIT).

Gira nell'ambiente "venv-tts". Input JSON:
  {"items": [{"text": "...", "lang": "it", "ref": "voce_riferimento.wav", "out": "voce.wav"}]}
Il testo viene diviso in frasi; le frasi generate sono unite con brevi pause.
Nota: ogni audio prodotto da Chatterbox contiene una filigrana inudibile (PerTh).
"""
import json
import re
import sys

import torch
import torchaudio as ta


def log(*a):
    print(*a, flush=True)


def chunks(text, max_len=220):
    sent = [s.strip() for s in re.split(r"(?<=[\.\!\?;:])\s+|\n+", text) if s.strip()]
    out, cur = [], ""
    for s in sent:
        if len(s) > max_len:  # frase lunghissima: spezza sulle virgole
            parts = [p.strip() for p in re.split(r"(?<=,)\s+", s) if p.strip()]
        else:
            parts = [s]
        for p in parts:
            if cur and len(cur) + 1 + len(p) > max_len:
                out.append(cur)
                cur = p
            else:
                cur = (cur + " " + p).strip()
    if cur:
        out.append(cur)
    return out


def main(spec_path):
    spec = json.load(open(spec_path))
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    try:
        model = ChatterboxMultilingualTTS.from_pretrained(device=dev, t3_model="v3")
    except TypeError:
        model = ChatterboxMultilingualTTS.from_pretrained(device=dev)
    items = spec["items"]
    for n, it in enumerate(items):
        parts = chunks(it["text"])
        pause = torch.zeros(1, int(model.sr * float(it.get("pause", 0.28))))
        wavs = []
        for i, c in enumerate(parts):
            torch.manual_seed(1234 + i)
            kw = dict(language_id=it.get("lang", "it"), exaggeration=float(it.get("exaggeration", 0.45)),
                      cfg_weight=float(it.get("cfg_weight", 0.5)))
            if it.get("ref"):
                kw["audio_prompt_path"] = it["ref"]  # voce clonata; altrimenti voce standard del modello
            wav = model.generate(c, **kw)
            wavs += [wav.cpu(), pause]
            log(f"PROGRESS {i + 1}/{len(parts)}")
        ta.save(it["out"], torch.cat(wavs[:-1], dim=1), model.sr)
        log(f"VOCE {n + 1}/{len(items)} pronta")
    log("FINE")


if __name__ == "__main__":
    main(sys.argv[1])
