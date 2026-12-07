"""Effetti sonori e ambienti da testo: Stable Audio Open 1.0 (ambiente "venv-wan").

Licenza Stability AI Community: uso commerciale gratuito per chi fattura meno di 1 milione di USD l'anno.
Il modello è "gated": bisogna accettare la licenza su huggingface.co con il proprio account.
Input JSON: {"items": [{"prompt": "...", "seconds": 10, "out": "x.wav", "seed": 1}]}
"""
import json
import sys

import soundfile as sf
import torch


def main(spec_path):
    spec = json.load(open(spec_path))
    from diffusers import StableAudioPipeline
    pipe = StableAudioPipeline.from_pretrained("stabilityai/stable-audio-open-1.0", torch_dtype=torch.float16)
    pipe = pipe.to("cuda")
    items = spec["items"]
    for i, it in enumerate(items):
        g = torch.Generator("cuda").manual_seed(int(it.get("seed", 0)))
        audio = pipe(it["prompt"], negative_prompt="low quality, distorted, noise, music" if not it.get("music") else
                     "low quality", num_inference_steps=int(it.get("steps", 100)),
                     audio_end_in_s=float(min(47, max(1, it.get("seconds", 10)))), num_waveforms_per_prompt=1,
                     generator=g).audios
        sf.write(it["out"], audio[0].T.float().cpu().numpy(), pipe.vae.sampling_rate)
        print(f"PROGRESS {i + 1}/{len(items)}", flush=True)
    print("FINE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
