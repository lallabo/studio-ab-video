"""Inserimento della persona (avatar) dentro un render o una foto di progetto.

1. scontorno della persona dalla foto originale (rembg / BiRefNet);
2. armonizzazione del colore verso lo sfondo;
3. posizionamento con ombra morbida.
I pixel del volto restano quelli della foto originale: l'identità è preservata.
"""
from __future__ import annotations

import os

import numpy as np
from PIL import Image, ImageFilter, ImageOps

_SESSION = None


def _session():
    global _SESSION
    if _SESSION is None:
        from rembg import new_session
        first = os.environ.get("SABV_CUTOUT_MODEL", "birefnet-portrait")
        for name in dict.fromkeys((first, "u2net_human_seg", "u2net")):
            try:
                _SESSION = new_session(name)
                break
            except Exception as e:  # modello non disponibile: prova il successivo
                print(f"[compose] modello {name} non disponibile: {e}")
    return _SESSION


def cutout(photo: str, dst: str | None = None) -> Image.Image:
    """Restituisce la persona scontornata (RGBA) ritagliata sul suo ingombro."""
    from rembg import remove
    im = ImageOps.exif_transpose(Image.open(photo)).convert("RGB")
    if max(im.size) > 2048:
        im.thumbnail((2048, 2048), Image.LANCZOS)
    rgba = remove(im, session=_session(), post_process_mask=True)
    bbox = rgba.getchannel("A").point(lambda a: 255 if a > 20 else 0).getbbox()
    if bbox:
        rgba = rgba.crop(bbox)
    if dst:
        rgba.save(dst)
    return rgba


def _match_color(fg: np.ndarray, alpha: np.ndarray, bg: np.ndarray, strength: float) -> np.ndarray:
    """Trasferimento colore (media/deviazione per canale) parziale verso lo sfondo."""
    m = alpha > 0.5
    if m.sum() < 100:
        return fg
    out = fg.astype(np.float32)
    for c in range(3):
        f = out[..., c]
        fm, fs = f[m].mean(), f[m].std() + 1e-3
        bm, bs = bg[..., c].mean(), bg[..., c].std() + 1e-3
        target = (f - fm) * (1 + (bs / fs - 1) * strength * 0.5) + fm + (bm - fm) * strength
        out[..., c] = target
    return np.clip(out, 0, 255)


def place(person: Image.Image, background: str, dst: str, *, position: str = "right",
          height_frac: float = 0.72, anchor_bottom: bool = True, harmonize: float = 0.22,
          shadow: bool = True) -> str:
    """Compone la persona sullo sfondo. position: left | center | right."""
    bg = ImageOps.exif_transpose(Image.open(background)).convert("RGB")
    W, H = bg.size
    p = person.convert("RGBA")
    target_h = int(H * height_frac)
    scale = target_h / p.height
    p = p.resize((max(1, int(p.width * scale)), target_h), Image.LANCZOS)
    if p.width > W * 0.9:
        s2 = W * 0.9 / p.width
        p = p.resize((int(p.width * s2), int(p.height * s2)), Image.LANCZOS)
    xs = {"left": 0.06, "center": 0.5, "right": 0.94}
    fx = xs.get(position, 0.5)
    x = int(fx * W - p.width * fx)
    y = H - p.height if anchor_bottom else int(H * 0.5 - p.height / 2)

    arr = np.asarray(p).astype(np.float32)
    alpha = arr[..., 3] / 255.0
    region = np.asarray(bg.crop((max(0, x - p.width // 2), max(0, y - p.height // 4),
                                 min(W, x + p.width * 3 // 2), H))).astype(np.float32)
    rgb = _match_color(arr[..., :3], alpha, region, harmonize)
    # bordo leggermente sfumato
    a_img = Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2))
    p = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
    p.putalpha(a_img)

    canvas = bg.convert("RGBA")
    if shadow:
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        mask = a_img.point(lambda a: int(a * 0.45))
        blk = Image.new("RGBA", p.size, (0, 0, 0, 255))
        blk.putalpha(mask)
        sh.paste(blk, (x + int(W * 0.012), y + int(H * 0.008)), blk)
        sh = sh.filter(ImageFilter.GaussianBlur(radius=max(6, W // 120)))
        canvas = Image.alpha_composite(canvas, sh)
    canvas.paste(p, (x, y), p)
    canvas.convert("RGB").save(dst, quality=95)
    return dst


def avatar_in_scene(photo: str, background: str, dst: str, **kw) -> str:
    person = cutout(photo)
    return place(person, background, dst, **kw)


if __name__ == "__main__":
    import sys
    if len(sys.argv) >= 4:
        avatar_in_scene(sys.argv[1], sys.argv[2], sys.argv[3])
        print("ok", os.path.getsize(sys.argv[3]))
