"""Musica da testo: ACE-Step 1.5 (licenza MIT, uso commerciale consentito). Ambiente "venv-music".

Input JSON: {"items": [{"caption": "...", "lyrics": "", "instrumental": true, "seconds": 60,
                        "language": "it", "bpm": null, "variants": 1, "out_dir": "..."}]}
Scrive i file in out_dir e stampa "OUT <percorso>" per ciascuno.
"""
import json
import os
import sys

ACE = os.environ.get("SABV_ACE_DIR", "/tmp/sabv/ACE-Step-1.5")
sys.path.insert(0, ACE)


def main(spec_path):
    spec = json.load(open(spec_path))
    from acestep.handler import AceStepHandler
    from acestep.inference import GenerationConfig, GenerationParams, generate_music
    from acestep.llm_inference import LLMHandler

    dit = AceStepHandler()
    msg, ok = dit.initialize_service(project_root=ACE, config_path="acestep-v15-turbo", device="cuda")
    print("DiT:", msg, flush=True)
    llm = LLMHandler()
    try:
        msg, ok_llm = llm.initialize(checkpoint_dir=os.path.join(ACE, "checkpoints"),
                                     lm_model_path="acestep-5Hz-lm-1.7B", backend="pt", device="cuda")
        print("LM:", msg, flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"LM non disponibile ({e}): genero senza pianificazione", flush=True)
        ok_llm = False
    items = spec["items"]
    for i, it in enumerate(items):
        instrumental = bool(it.get("instrumental", not it.get("lyrics")))
        params = GenerationParams(
            caption=it["caption"],
            lyrics="[Instrumental]" if instrumental else it.get("lyrics", ""),
            instrumental=instrumental,
            vocal_language=it.get("language", "unknown") if not instrumental else "unknown",
            duration=float(it.get("seconds", 60)),
            bpm=it.get("bpm"),
            thinking=bool(ok_llm),
        )
        cfg = GenerationConfig(batch_size=int(it.get("variants", 1)), audio_format="mp3")
        os.makedirs(it["out_dir"], exist_ok=True)
        res = generate_music(dit, llm if ok_llm else None, params, cfg, save_dir=it["out_dir"])
        if not res.success:
            raise RuntimeError(f"Musica non generata: {res.error}")
        for a in res.audios:
            print(f"OUT {a['path']}", flush=True)
        print(f"PROGRESS {i + 1}/{len(items)}", flush=True)
    print("FINE", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
