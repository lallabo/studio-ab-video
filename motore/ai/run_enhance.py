"""Rifinitura dei clip AI: fluidità RIFE + nitidezza Real-ESRGAN + grana pellicola leggera.

Gira nell'ambiente "venv-wan". Input: un file JSON
  {"items": [{"src": "...16fps.mp4", "dst": "...mp4", "fps": 30, "upscale": 2, "film": true}]}

1. RIFE 4.25 (Practical-RIFE, MIT) calcola i fotogrammi intermedi: da 16 a 30 fotogrammi al secondo
   senza le deformazioni dell'interpolazione classica (bordi che "colano" sulle architetture).
2. Real-ESRGAN general x4v3 (BSD-3) ricostruisce i dettagli: il clip passa da circa 480x832 al doppio,
   quindi il montaggio finale a 1080x1920 non è più un ingrandimento sfocato.
3. Nitidezza moderata e grana pellicola finissima: tolgono l'effetto "plastica" tipico dei video AI.
Se RIFE o Real-ESRGAN non sono disponibili il passaggio viene saltato (il motore usa il metodo classico).
"""
import json
import math
import os
import subprocess
import sys
import time

import cv2
import numpy as np
import torch

ROOT = os.environ.get("SABV_ROOT", "/tmp/sabv")
RIFE_W = os.path.join(ROOT, "models", "rife425_flownet.pkl")
ESRGAN = os.path.join(ROOT, "models", "realesr-general-x4v3.pth")
FILM_VF = "unsharp=5:5:0.30:5:5:0.0,noise=c0s=4:c0f=t+u"
DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")


def log(*a):
    print(*a, flush=True)


def load_rife():
    if not os.path.isfile(RIFE_W):
        log("RIFE non trovato: salto la fluidificazione AI")
        return None
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import rife_net
    m = rife_net.load(RIFE_W, DEV)
    log("RIFE 4.25 pronto")
    return m


def load_esrgan():
    if not os.path.isfile(ESRGAN):
        log("Real-ESRGAN non trovato: salto la ricostruzione dei dettagli")
        return None
    from spandrel import ModelLoader
    d = ModelLoader().load_from_file(ESRGAN)
    d.to(DEV).eval()
    half = DEV.type == "cuda" and getattr(d, "supports_half", False)
    if half:
        d.half()
    log(f"Real-ESRGAN pronto (x{d.scale}, {'fp16' if half else 'fp32'})")
    return d, half


def read_frames(path):
    cap = cv2.VideoCapture(path)
    fps = cap.get(cv2.CAP_PROP_FPS) or 16.0
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(f)
    cap.release()
    return frames, fps


def to_t(f):
    return torch.from_numpy(np.ascontiguousarray(f.transpose(2, 0, 1))).to(DEV).unsqueeze(0).float() / 255.0


def retime(frames, src_fps, dst_fps, rife):
    """Fotogrammi a dst_fps; quelli intermedi li calcola RIFE (o una dissolvenza se RIFE manca)."""
    n = len(frames)
    if n < 2:
        return frames
    dur = (n - 1) / src_fps
    count = int(math.floor(dur * dst_fps)) + 1
    h, w = frames[0].shape[:2]
    pad = 128
    ph, pw = ((h - 1) // pad + 1) * pad, ((w - 1) // pad + 1) * pad
    cache = {}

    def padded(i):
        if i not in cache:
            if len(cache) > 4:
                cache.clear()
            cache[i] = torch.nn.functional.pad(to_t(frames[i]), (0, pw - w, 0, ph - h))
        return cache[i]

    out = []
    for k in range(count):
        pos = k * src_fps / dst_fps
        a = min(int(math.floor(pos)), n - 1)
        frac = pos - a
        if frac < 1e-3 or a >= n - 1:
            out.append(frames[a])
            continue
        if frac > 1 - 1e-3:
            out.append(frames[a + 1])
            continue
        if rife is None:
            out.append(cv2.addWeighted(frames[a], 1 - frac, frames[a + 1], frac, 0))
            continue
        with torch.no_grad():
            mid = rife(padded(a), padded(a + 1), frac)
        img = (mid[0] * 255.0).clamp(0, 255).byte().cpu().numpy().transpose(1, 2, 0)[:h, :w]
        out.append(np.ascontiguousarray(img))
    return out


def fit_target(img, tw, th, interp):
    """Ridimensiona coprendo tw x th e ritaglia al centro: risultato esattamente tw x th."""
    h, w = img.shape[:2]
    k = max(tw / w, th / h)
    nw, nh = max(tw, round(w * k)), max(th, round(h * k))
    img = cv2.resize(img, (nw, nh), interpolation=interp)
    x, y = (nw - tw) // 2, (nh - th) // 2
    return np.ascontiguousarray(img[y:y + th, x:x + tw])


def upscale(frame, esr, factor, target=None):
    """Dettagli ricostruiti con Real-ESRGAN. Con target=[1920, 1080] il clip esce esattamente
    a quella risoluzione con dettaglio vero (il modello lavora x4 e poi si riduce)."""
    h, w = frame.shape[:2]
    if target:
        tw, th = int(target[0]) // 2 * 2, int(target[1]) // 2 * 2
    else:
        tw, th = int(w * factor) // 2 * 2, int(h * factor) // 2 * 2
    if esr is None or (factor <= 1 and not target):
        return fit_target(frame, tw, th, cv2.INTER_LANCZOS4) if target else frame
    model, half = esr
    t = to_t(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    if half:
        t = t.half()
    with torch.no_grad():
        o = model(t)
    o = (o[0].float().clamp(0, 1) * 255.0).byte().cpu().numpy().transpose(1, 2, 0)
    o = cv2.cvtColor(o, cv2.COLOR_RGB2BGR)
    o = fit_target(o, tw, th, cv2.INTER_AREA)
    # 85% dettaglio ricostruito + 15% immagine originale ingrandita: evita l'effetto "dipinto"
    base = fit_target(frame, tw, th, cv2.INTER_LANCZOS4)
    return cv2.addWeighted(o, 0.85, base, 0.15, 0)


def write(frames, dst, fps, film):
    h, w = frames[0].shape[:2]
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    vf = ["-vf", FILM_VF] if film else []
    p = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
                          "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", *vf, "-c:v", "libx264", "-preset", "slow",
                          "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", dst],
                         stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(np.ascontiguousarray(f).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("scrittura del video non riuscita")


def main(spec_path):
    spec = json.load(open(spec_path))
    items = spec["items"]
    rife = None
    esr = None
    try:
        rife = load_rife()
    except Exception as e:  # noqa: BLE001
        log(f"RIFE non caricato ({type(e).__name__}: {e})")
    if any(int(it.get("upscale", 2)) > 1 or it.get("target") for it in items):
        try:
            esr = load_esrgan()
        except Exception as e:  # noqa: BLE001
            log(f"Real-ESRGAN non caricato ({type(e).__name__}: {e})")
    total = len(items)
    for i, it in enumerate(items):
        t0 = time.time()
        frames, src_fps = read_frames(it["src"])
        if not frames:
            raise RuntimeError(f"clip vuoto: {it['src']}")
        fps = int(it.get("fps", 30))
        frames = retime(frames, src_fps, fps, rife)
        factor = int(it.get("upscale", 2))
        frames = [upscale(f, esr, factor, it.get("target")) for f in frames]
        write(frames, it["dst"], fps, bool(it.get("film", True)))
        h, w = frames[0].shape[:2]
        log(f"PROGRESS {i + 1}/{total}")
        log(f"RIFINITO {i + 1}/{total}: {w}x{h} a {fps} fps in {time.time() - t0:.0f}s")
        torch.cuda.empty_cache() if DEV.type == "cuda" else None
    log("FINE")


if __name__ == "__main__":
    main(sys.argv[1])
