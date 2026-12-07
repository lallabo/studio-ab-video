"""Generazione video con Wan 2.2 I2V A14B (open-source, Apache 2.0).

Gira nell'ambiente "venv-wan". Input: un file JSON con l'elenco dei clip.
  {"clips": [{"image": "...", "last_image": null, "prompt": "...", "out": "...mp4",
              "frames": 81, "seed": 42}], "max_area": 399360}
Il modello viene caricato una sola volta per tutti i clip del lavoro.
Stampa righe "PROGRESS a/b" che il motore usa per aggiornare la percentuale.
"""
import gc
import json
import math
import os
import sys
import time

import numpy as np
import torch
from PIL import Image, ImageOps

MODELS = os.environ.get("SABV_MODELS", "/tmp/sabv/models")
BASE = os.path.join(MODELS, "wan22-i2v")
QUANT = os.environ.get("SABV_WAN_QUANT", "Q5_K_M")  # Q5_K_M = qualità alta, Q4_K_M = veloce
GGUF_HIGH = os.path.join(MODELS, "wan22-gguf", "HighNoise", os.environ.get(
    "SABV_WAN_HIGH", f"Wan2.2-I2V-A14B-HighNoise-{QUANT}.gguf"))
GGUF_LOW = os.path.join(MODELS, "wan22-gguf", "LowNoise", os.environ.get(
    "SABV_WAN_LOW", f"Wan2.2-I2V-A14B-LowNoise-{QUANT}.gguf"))
LORA_DIR = os.path.join(MODELS, "wan22-lightning", "Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1")

# testo "negativo" ufficiale di Wan (in cinese, come lo ha addestrato il produttore) + difetti tipici
# delle architetture. Viene usato solo nella modalità senza Lightning (con guida CFG).
NEG = ("色调艳丽，过曝，静态，细节模糊不清，字幕，风格，作品，画作，画面，静止，整体发灰，最差质量，低质量，"
       "JPEG压缩残留，丑陋的，残缺的，多余的手指，画得不好的手部，画得不好的脸部，畸形的，毁容的，形态畸形的肢体，"
       "手指融合，静止不动的画面，杂乱的背景，三条腿，背景人很多，倒着走, "
       "warped architecture, melting walls, bent lines, flicker, text, watermark, logo, cartoon, CGI look")


def log(*a):
    print(*a, flush=True)


def pick_dtype():
    forced = os.environ.get("SABV_DTYPE")
    if forced:
        return getattr(torch, forced)
    major = torch.cuda.get_device_capability(0)[0] if torch.cuda.is_available() else 0
    return torch.bfloat16 if major >= 8 else torch.float16


def fit_area(im: Image.Image, max_area: int, mod: int = 16):
    ar = im.height / im.width
    h = int(round(math.sqrt(max_area * ar))) // mod * mod
    w = int(round(math.sqrt(max_area / ar))) // mod * mod
    return im.resize((w, h), Image.LANCZOS), h, w


def center_crop_to(im: Image.Image, w: int, h: int):
    s = max(w / im.width, h / im.height)
    im = im.resize((math.ceil(im.width * s), math.ceil(im.height * s)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def encode_prompts(prompts, use_cfg, dtype):
    """Codifica i testi con UMT5 e libera subito la memoria del text encoder."""
    from diffusers import WanImageToVideoPipeline
    p = WanImageToVideoPipeline.from_pretrained(
        BASE, transformer=None, transformer_2=None, vae=None, torch_dtype=dtype)
    p.text_encoder.to("cuda:0")
    out = []
    with torch.no_grad():
        for pr in prompts:
            pe, ne = p.encode_prompt(prompt=pr, negative_prompt=NEG if use_cfg else None,
                                     do_classifier_free_guidance=use_cfg, num_videos_per_prompt=1,
                                     max_sequence_length=512, device=torch.device("cuda:0"))
            bad = not torch.isfinite(pe).all()
            if bad:
                log("ATTENZIONE: embedding non finiti in fp16, ricodifico in float32 su CPU")
                p.text_encoder.to("cpu", dtype=torch.float32)
                pe, ne = p.encode_prompt(prompt=pr, negative_prompt=NEG if use_cfg else None,
                                         do_classifier_free_guidance=use_cfg, num_videos_per_prompt=1,
                                         max_sequence_length=512, device=torch.device("cpu"))
                p.text_encoder.to("cuda:0", dtype=dtype)
            out.append((pe.to("cpu", dtype), ne.to("cpu", dtype) if ne is not None else None))
    del p
    gc.collect()
    torch.cuda.empty_cache()
    return out


def load_pipe(dtype):
    from diffusers import (AutoencoderKLWan, GGUFQuantizationConfig, WanImageToVideoPipeline,
                           WanTransformer3DModel)
    qc = GGUFQuantizationConfig(compute_dtype=dtype)
    t0 = time.time()
    high = WanTransformer3DModel.from_single_file(GGUF_HIGH, quantization_config=qc, config=BASE,
                                                  subfolder="transformer", torch_dtype=dtype)
    low = WanTransformer3DModel.from_single_file(GGUF_LOW, quantization_config=qc, config=BASE,
                                                 subfolder="transformer_2", torch_dtype=dtype)
    vae = AutoencoderKLWan.from_pretrained(BASE, subfolder="vae", torch_dtype=torch.float32)
    pipe = WanImageToVideoPipeline.from_pretrained(BASE, transformer=high, transformer_2=low, vae=vae,
                                                   text_encoder=None, tokenizer=None, torch_dtype=dtype)
    log(f"modello caricato in {time.time() - t0:.0f}s")

    fast = False
    if os.environ.get("SABV_LIGHTNING", "1") == "1" and os.path.isdir(LORA_DIR):
        try:
            pipe.load_lora_weights(LORA_DIR, weight_name="high_noise_model.safetensors", adapter_name="light")
            pipe.load_lora_weights(LORA_DIR, weight_name="low_noise_model.safetensors", adapter_name="light_2",
                                   load_into_transformer_2=True)
            pipe.set_adapters(["light", "light_2"], adapter_weights=[1.0, 1.0])
            fast = True
            log("LoRA Lightning attiva: 4 passi")
        except Exception as e:  # noqa: BLE001
            log(f"LoRA Lightning non caricata ({type(e).__name__}: {e}); uso più passi, più lento")

    from diffusers import FlowMatchEulerDiscreteScheduler, UniPCMultistepScheduler
    if fast:
        pipe.scheduler = FlowMatchEulerDiscreteScheduler.from_config(pipe.scheduler.config, shift=5.0)
    else:
        pipe.scheduler = UniPCMultistepScheduler.from_config(pipe.scheduler.config, flow_shift=5.0)

    try:
        pipe.vae.enable_tiling()
    except Exception:  # noqa: BLE001
        pass

    placed = False
    if torch.cuda.device_count() >= 2 and os.environ.get("SABV_TWO_GPU", "1") == "1":
        # un esperto per GPU: niente travasi CPU<->GPU tra un clip e l'altro
        try:
            from accelerate.hooks import AlignDevicesHook, add_hook_to_module
            pipe.transformer.to("cuda:0")
            pipe.vae.to("cuda:0")
            pipe.transformer_2.to("cuda:1")
            add_hook_to_module(pipe.transformer_2, AlignDevicesHook(execution_device="cuda:1", io_same_device=True))
            placed = True
            log("2 GPU: esperto 'high' su cuda:0, esperto 'low' su cuda:1")
        except Exception as e:  # noqa: BLE001
            log(f"modalità 2 GPU non riuscita ({e}); uso offload")
            pipe.transformer.to("cpu")
            pipe.transformer_2.to("cpu")
            pipe.vae.to("cpu")
    if not placed:
        pipe.enable_model_cpu_offload()
    return pipe, fast


def save_mp4(frames, path, fps=16):
    import imageio.v2 as imageio
    arr = [(np.clip(np.asarray(f), 0, 1) * 255).astype(np.uint8) if np.asarray(f).dtype != np.uint8
           else np.asarray(f) for f in frames]
    w = imageio.get_writer(path, fps=fps, codec="libx264", quality=None, macro_block_size=16,
                           ffmpeg_params=["-crf", "12", "-preset", "slow", "-pix_fmt", "yuv420p"])
    for a in arr:
        w.append_data(a)
    w.close()


def main(spec_path):
    spec = json.load(open(spec_path))
    clips = spec["clips"]
    max_area = int(spec.get("max_area", 480 * 832))
    dtype = pick_dtype()
    log(f"qualità {QUANT}, dtype {dtype}, GPU: {torch.cuda.device_count()} x "
        f"{torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'nessuna'}")
    lightning = os.environ.get("SABV_LIGHTNING", "1") == "1" and os.path.isdir(LORA_DIR)
    use_cfg = not lightning
    embeds = encode_prompts([c["prompt"] for c in clips], use_cfg, dtype)
    pipe, fast = load_pipe(dtype)
    if not fast and not use_cfg:  # LoRA prevista ma fallita: ricodifica con il negativo
        embeds = encode_prompts([c["prompt"] for c in clips], True, dtype)
        use_cfg = True
    steps = 4 if fast else int(os.environ.get("SABV_STEPS", "20"))
    total = sum(max(1, min(6, int(c.get("segments", 1)))) for c in clips) * steps
    done = 0
    for i, c in enumerate(clips):
        t0 = time.time()
        im = ImageOps.exif_transpose(Image.open(c["image"])).convert("RGB")
        im, h, w = fit_area(im, max_area)
        last = None
        if c.get("last_image"):
            last = center_crop_to(ImageOps.exif_transpose(Image.open(c["last_image"])).convert("RGB"), w, h)
        pe, ne = embeds[i]
        g = torch.Generator("cpu").manual_seed(int(c.get("seed", 42)))
        frames = int(c.get("frames", 81))
        frames = (frames - 1) // 4 * 4 + 1

        prog = {"base": done}

        def cb(p, step, t, kw, _prog=prog):
            log(f"PROGRESS {min(total, _prog['base'] + step + 1)}/{total}")
            if step + 1 == steps:
                _prog["base"] += steps
            return kw

        kwargs = dict(image=im, prompt_embeds=pe, height=h, width=w, num_frames=frames,
                      num_inference_steps=steps, generator=g, callback_on_step_end=cb)
        if last is not None:
            kwargs["last_image"] = last
        if use_cfg:
            kwargs.update(negative_prompt_embeds=ne, guidance_scale=3.5, guidance_scale_2=3.5)
        else:
            kwargs.update(guidance_scale=1.0, guidance_scale_2=1.0)
        # Inquadrature lunghe: "segments" pezzi da 5 s concatenati; ogni pezzo riparte dall'ultimo
        # fotogramma del precedente, così il movimento di camera continua senza stacchi (fino a 30 s).
        segs = max(1, min(6, int(c.get("segments", 1))))
        allf = []
        for sgi in range(segs):
            if sgi > 0:
                prev = allf[-1]
                if not isinstance(prev, Image.Image):
                    arr = np.asarray(prev)
                    prev = Image.fromarray((arr * 255).clip(0, 255).astype("uint8") if arr.dtype != np.uint8 else arr)
                kwargs["image"] = prev.convert("RGB").resize((w, h), Image.LANCZOS)
                kwargs.pop("last_image", None)
                kwargs["generator"] = torch.Generator("cpu").manual_seed(int(c.get("seed", 42)) + 1000 * sgi)
            try:
                with torch.no_grad():
                    out = pipe(**kwargs).frames[0]
            except torch.cuda.OutOfMemoryError:
                # memoria della GPU insufficiente: passo alla modalità a turni (più lenta ma sicura) e riprovo
                log("Memoria GPU insufficiente: passo alla modalità a turni e riprovo il clip")
                del pipe
                gc.collect()
                torch.cuda.empty_cache()
                os.environ["SABV_TWO_GPU"] = "0"
                pipe, fast = load_pipe(dtype)
                with torch.no_grad():
                    out = pipe(**kwargs).frames[0]
            out = list(out)
            allf.extend(out if sgi == 0 else out[1:])
            if segs > 1:
                log(f"pezzo {sgi + 1}/{segs} dell'inquadratura pronto")
                gc.collect()
                torch.cuda.empty_cache()
        out = allf
        save_mp4(out, c["out"], fps=16)
        done += steps * segs
        log(f"CLIP {i + 1}/{len(clips)} pronto in {time.time() - t0:.0f}s ({w}x{h}, {frames} fotogrammi)")
        gc.collect()
        torch.cuda.empty_cache()
    log("FINE")


if __name__ == "__main__":
    main(sys.argv[1])
