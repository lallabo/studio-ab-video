"""Modello linguistico e visivo: Qwen2.5-VL-7B-Instruct (licenza Apache 2.0), in 4 bit sulla T4.

Serve per: descrivere le inquadrature, pianificare il montaggio, scegliere i momenti migliori,
tradurre (doppiaggio) e trasformare le descrizioni in prompt per musica ed effetti.
Input JSON: {"requests": [{"id": "x", "system": "...", "text": "...", "images": ["a.jpg"],
                           "max_tokens": 600}], "out": "risultati.json"}
"""
import json
import os
import sys

import torch
from PIL import Image, ImageOps

MODEL = os.environ.get("SABV_LLM", "Qwen/Qwen2.5-VL-7B-Instruct")


def log(*a):
    print(*a, flush=True)


def import_errors():
    """Causa vera di un import fallito, in poche righe (la libreria nasconde l'errore originale)."""
    import importlib
    out = []
    for mod in ("torchvision", "transformers.models.qwen2_5_vl.processing_qwen2_5_vl",
                "transformers.models.qwen2_5_vl.modeling_qwen2_5_vl", "transformers.models.auto.processing_auto",
                "bitsandbytes"):
        try:
            importlib.import_module(mod)
        except Exception as e:  # noqa: BLE001
            cause = e
            while cause.__cause__ is not None:
                cause = cause.__cause__
            out.append(f"{mod.split('.')[-1]} -> {type(cause).__name__}: {str(cause)[:220]}")
    return out


def load():
    # import diretti del modello e del suo processore: evitano il caricamento "automatico"
    # di tutti gli altri modelli, che su Kaggle può fallire per pacchetti estranei
    try:
        from transformers import BitsAndBytesConfig
        from transformers.models.qwen2_5_vl.modeling_qwen2_5_vl import Qwen2_5_VLForConditionalGeneration
        from transformers.models.qwen2_5_vl.processing_qwen2_5_vl import Qwen2_5_VLProcessor as AutoProcessor
    except Exception as e:  # noqa: BLE001
        diag = import_errors()
        log("[diagnosi] " + " | ".join(diag))
        raise RuntimeError("Import del modello non riuscito. Cause: " + (" | ".join(diag) or str(e))) from None
    q = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                           bnb_4bit_compute_dtype=torch.float16)
    model = Qwen2_5_VLForConditionalGeneration.from_pretrained(MODEL, quantization_config=q, device_map="cuda:0",
                                                               torch_dtype=torch.float16)
    proc = AutoProcessor.from_pretrained(MODEL, min_pixels=128 * 28 * 28, max_pixels=448 * 448, use_fast=False)
    return model, proc


def image(path, side=448):
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    im.thumbnail((side, side))
    return im


def ask(model, proc, req):
    content = [{"type": "image"} for _ in req.get("images", [])]
    content.append({"type": "text", "text": req["text"]})
    msgs = []
    if req.get("system"):
        msgs.append({"role": "system", "content": [{"type": "text", "text": req["system"]}]})
    msgs.append({"role": "user", "content": content})
    prompt = proc.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    imgs = [image(p) for p in req.get("images", [])] or None
    inputs = proc(text=[prompt], images=imgs, return_tensors="pt", padding=True).to("cuda:0")
    with torch.no_grad():
        out = model.generate(**inputs, max_new_tokens=int(req.get("max_tokens", 600)), do_sample=False,
                             repetition_penalty=1.05)
    return proc.batch_decode(out[:, inputs.input_ids.shape[1]:], skip_special_tokens=True)[0].strip()


def main(spec_path):
    spec = json.load(open(spec_path))
    model, proc = load()
    res = {}
    reqs = spec["requests"]
    for i, r in enumerate(reqs):
        try:
            res[r["id"]] = ask(model, proc, r)
        except Exception as e:  # noqa: BLE001
            log(f"richiesta {r['id']} non riuscita: {e}")
            res[r["id"]] = ""
        log(f"PROGRESS {i + 1}/{len(reqs)}")
    json.dump({"results": res}, open(spec["out"], "w"), ensure_ascii=False)
    log("FINE")


if __name__ == "__main__":
    main(sys.argv[1])
