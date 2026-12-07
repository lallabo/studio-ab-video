"""Strumenti voce stile ElevenLabs, nell'ambiente "venv-tts".

  separate: separa la voce dal resto (Demucs htdemucs, licenza MIT) -> voce.wav + fondo.wav
  convert:  trasforma una voce in un'altra (Chatterbox VC, MIT), a pezzi da ~20 s
Input JSON: {"items": [{"mode": "separate", "in": "a.wav", "voice_out": "v.wav", "bg_out": "b.wav"},
                       {"mode": "convert", "in": "v.wav", "target": "rif.wav", "out": "c.wav"}]}
"""
import json
import os
import subprocess
import sys
import tempfile

import numpy as np


def log(*a):
    print(*a, flush=True)


def separate(it):
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([sys.executable, "-m", "demucs", "--two-stems=vocals", "-n", "htdemucs", "-o", td,
                        "--filename", "{stem}.{ext}", it["in"]], check=True)
        base = None
        for root, _, files in os.walk(td):
            if "vocals.wav" in files:
                base = root
        if not base:
            raise RuntimeError("separazione non riuscita")
        os.replace(os.path.join(base, "vocals.wav"), it["voice_out"])
        if it.get("bg_out"):
            os.replace(os.path.join(base, "no_vocals.wav"), it["bg_out"])


def quiet_cuts(y, sr, target=20.0, window=4.0):
    """Punti di taglio vicini a ogni 'target' secondi, scelti dove il segnale è più basso."""
    hop = int(sr * 0.02)
    rms = np.sqrt(np.convolve(y ** 2, np.ones(hop) / hop, mode="same"))[::hop]
    cuts, t, total = [0], target, len(y) / sr
    while t < total - 3:
        a, b = int((t - window / 2) / 0.02), int(min(total, t + window / 2) / 0.02)
        seg = rms[a:b]
        k = a + int(np.argmin(seg)) if len(seg) else int(t / 0.02)
        cuts.append(k * hop)
        t = k * 0.02 + target
    cuts.append(len(y))
    return cuts


def convert(model, it):
    import librosa
    import soundfile as sf
    y, sr = librosa.load(it["in"], sr=16000)
    cuts = quiet_cuts(y, sr)
    model.set_target_voice(it["target"])
    out = []
    with tempfile.TemporaryDirectory() as td:
        for i, (a, b) in enumerate(zip(cuts, cuts[1:])):
            p = os.path.join(td, f"{i}.wav")
            sf.write(p, y[a:b], sr)
            wav = model.generate(p)
            out.append(wav.squeeze().cpu().numpy() if hasattr(wav, "cpu") else np.asarray(wav).squeeze())
            log(f"PROGRESS {i + 1}/{len(cuts) - 1}")
    sf.write(it["out"], np.concatenate(out), model.sr)


def main(spec_path):
    spec = json.load(open(spec_path))
    vc = None
    for n, it in enumerate(spec["items"]):
        if it["mode"] == "separate":
            separate(it)
        elif it["mode"] == "convert":
            if vc is None:
                import torch
                from chatterbox.vc import ChatterboxVC
                vc = ChatterboxVC.from_pretrained("cuda" if torch.cuda.is_available() else "cpu")
            convert(vc, it)
        log(f"PASSO {n + 1}/{len(spec['items'])} fatto")
    log("FINE")


if __name__ == "__main__":
    main(sys.argv[1])
