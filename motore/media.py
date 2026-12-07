"""Montaggio video senza AI (solo CPU): formati, logo, sottotitoli, musica,
cartelli titolo, prima/dopo, timelapse classico, transizioni.

Tutte le funzioni usano ffmpeg e Pillow/numpy; nessuna GPU richiesta.
"""
from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Iterable, Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.environ.get("SABV_FONT_DIR", os.path.join(HERE, "fonts"))
FONT_BOLD = os.path.join(FONT_DIR, "Montserrat-SemiBold.ttf")
FONT_LIGHT = os.path.join(FONT_DIR, "Montserrat-Light.ttf")
FONT_SERIF = os.path.join(FONT_DIR, "CormorantGaramond-SemiBold.ttf")

FORMATS = {
    "9:16": (1080, 1920),
    "16:9": (1920, 1080),
    "1:1": (1080, 1080),
    "4:5": (1080, 1350),
    "3:4": (1080, 1440),
    "4:3": (1440, 1080),
    "21:9": (2520, 1080),
}

# Palette "premium": blu notte + champagne
NAVY = (12, 20, 33)
GOLD = (201, 169, 110)
IVORY = (245, 240, 230)

FPS = 30


# ----------------------------------------------------------------- utilità
def run(cmd: Sequence[str], quiet: bool = True) -> None:
    """Esegue un comando; in caso di errore mostra la coda dell'output."""
    p = subprocess.run(list(cmd), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if p.returncode != 0:
        tail = "\n".join(p.stdout.splitlines()[-30:])
        raise RuntimeError(f"Comando fallito ({cmd[0]}):\n{tail}")
    if not quiet:
        print(p.stdout)


def ffmpeg(*args: str) -> None:
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *args])


def probe(path: str) -> dict:
    p = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", path],
        stdout=subprocess.PIPE, text=True, check=True,
    )
    return json.loads(p.stdout)


def duration(path: str) -> float:
    info = probe(path)
    d = info.get("format", {}).get("duration")
    if d:
        return float(d)
    for s in info.get("streams", []):
        if s.get("duration"):
            return float(s["duration"])
    return 0.0


def video_size(path: str) -> tuple[int, int]:
    for s in probe(path)["streams"]:
        if s.get("codec_type") == "video":
            return int(s["width"]), int(s["height"])
    raise ValueError("nessuna traccia video")


def has_audio(path: str) -> bool:
    return any(s.get("codec_type") == "audio" for s in probe(path)["streams"])


def even(x: float) -> int:
    v = int(round(x))
    return v - (v % 2)


def font(path: str, size: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default(size=size)


ENC = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart"]


# ----------------------------------------------------------------- immagini
def load_rgb(path: str) -> Image.Image:
    im = Image.open(path)
    im = ImageOps.exif_transpose(im)
    return im.convert("RGB")


def aspect_of(fmt: str) -> float | None:
    if fmt not in FORMATS:
        return None
    w, h = FORMATS[fmt]
    return w / h


def cover(im: Image.Image, w: int, h: int, focus_x: float = 0.5, focus_y: float = 0.5) -> Image.Image:
    """Ridimensiona e ritaglia per riempire w×h (come object-fit: cover)."""
    scale = max(w / im.width, h / im.height)
    nw, nh = math.ceil(im.width * scale), math.ceil(im.height * scale)
    im = im.resize((nw, nh), Image.LANCZOS)
    x = int((nw - w) * focus_x)
    y = int((nh - h) * focus_y)
    return im.crop((x, y, x + w, y + h))


def contain_on_blur(im: Image.Image, w: int, h: int) -> Image.Image:
    """Immagine intera centrata su uno sfondo sfocato della stessa immagine."""
    bg = cover(im, w, h).filter(ImageFilter.GaussianBlur(radius=max(w, h) / 30))
    bg = Image.blend(bg, Image.new("RGB", (w, h), NAVY), 0.35)
    scale = min(w / im.width, h / im.height)
    fg = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS)
    bg.paste(fg, ((w - fg.width) // 2, (h - fg.height) // 2))
    return bg


def prep_image(src: str, dst: str, fmt: str = "orig", mode: str = "crop", max_side: int = 1920) -> str:
    """Prepara un'immagine per la generazione: formato del video finale.

    mode="crop": ritaglio centrale; mode="fit": intera su sfondo sfocato.
    """
    im = load_rgb(src)
    ar = aspect_of(fmt)
    if ar is not None:
        # lavora a una risoluzione ragionevole mantenendo il formato
        if ar >= 1:
            w, h = max_side, even(max_side / ar)
        else:
            w, h = even(max_side * ar), max_side
        im = cover(im, w, h) if mode == "crop" else contain_on_blur(im, w, h)
    elif max(im.size) > max_side:
        im.thumbnail((max_side, max_side), Image.LANCZOS)
    im.save(dst, quality=95)
    return dst


# ----------------------------------------------------------------- video di base
def normalize_clip(src: str, dst: str, w: int, h: int, fps: int = FPS, mode: str = "crop") -> str:
    """Porta un clip a w×h, fps costanti, senza audio (per concatenazioni)."""
    if mode == "crop":
        vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h},setsar=1,fps={fps}"
        ffmpeg("-i", src, "-an", "-vf", vf, *ENC, dst)
    else:  # fit su sfondo sfocato
        fc = (
            f"[0:v]split=2[a][b];"
            f"[a]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},boxblur=40:2,eq=brightness=-0.08[bg];"
            f"[b]scale={w}:{h}:force_original_aspect_ratio=decrease:flags=lanczos[fg];"
            f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,fps={fps}[v]"
        )
        ffmpeg("-i", src, "-an", "-filter_complex", fc, "-map", "[v]", *ENC, dst)
    return dst


# nitidezza moderata + grana pellicola finissima: toglie l'effetto "plastica" dei video AI
FILM_VF = "unsharp=5:5:0.30:5:5:0.0,noise=c0s=4:c0f=t+u"


def interpolate(src: str, dst: str, fps: int = FPS, film: bool = False) -> str:
    """Metodo di riserva: fluidifica un clip AI (16 fps) con l'interpolazione classica di ffmpeg."""
    vf = f"minterpolate=fps={fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    tail = f",{FILM_VF}" if film else ""
    try:
        ffmpeg("-i", src, "-an", "-vf", vf + tail, *ENC, dst)
    except RuntimeError:
        ffmpeg("-i", src, "-an", "-vf", f"fps={fps}" + tail, *ENC, dst)
    return dst


def trim(src: str, dst: str, seconds: float) -> str:
    """Taglia un video alla durata indicata (mantiene l'audio se c'è)."""
    ffmpeg("-i", src, "-t", f"{seconds:.3f}", *ENC, "-c:a", "aac", "-b:a", "192k", dst)
    return dst


def fit_duration(src: str, dst: str, seconds: float) -> str:
    """Porta un clip esattamente alla durata: taglia se è più lungo, prolunga l'ultimo fotogramma se è più corto."""
    d = duration(src)
    if d > seconds + 0.04:
        return trim(src, dst, seconds)
    if d < seconds - 0.04:
        ffmpeg("-i", src, "-an", "-vf", f"tpad=stop_mode=clone:stop_duration={seconds - d:.3f}", *ENC, dst)
        return dst
    return src


def loop_to(clips: Sequence[str], dst: str, seconds: float) -> str:
    """Ripete in avanti clip che iniziano e finiscono sullo stesso fotogramma (nessun effetto moviola)."""
    with tempfile.TemporaryDirectory() as td:
        lst = os.path.join(td, "lista.txt")
        total, names = 0.0, []
        while total < seconds + 0.5:
            for c in clips:
                names.append(c)
                total += duration(c)
        with open(lst, "w") as f:
            f.write("".join(f"file '{os.path.abspath(n)}'\n" for n in names))
        ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-t", f"{seconds:.3f}", "-an", *ENC, dst)
    return dst


def pingpong_to(src: str, dst: str, seconds: float) -> str:
    """Allunga un clip avanti-indietro fino alla durata richiesta (per l'avatar che parla)."""
    d = duration(src)
    with tempfile.TemporaryDirectory() as td:
        rev = os.path.join(td, "rev.mp4")
        pair = os.path.join(td, "pair.mp4")
        ffmpeg("-i", src, "-an", "-vf", "reverse", *ENC, rev)
        ffmpeg("-i", src, "-i", rev, "-filter_complex", "[0:v][1:v]concat=n=2:v=1:a=0[v]", "-map", "[v]", *ENC, pair)
        loops = max(0, math.ceil(seconds / max(0.1, 2 * d)) - 1)
        ffmpeg("-stream_loop", str(loops), "-i", pair, "-t", f"{seconds:.3f}", "-an", *ENC, dst)
    return dst


def extend_last_frame(src: str, dst: str, seconds: float) -> str:
    d = duration(src)
    if d >= seconds - 0.05:
        ffmpeg("-i", src, "-t", f"{seconds:.3f}", "-an", *ENC, dst)
    else:
        ffmpeg("-i", src, "-an", "-vf", f"tpad=stop_mode=clone:stop_duration={seconds - d + 0.1:.3f}",
               "-t", f"{seconds:.3f}", *ENC, dst)
    return dst


# ----------------------------------------------------------------- generatori a fotogrammi
class FrameWriter:
    """Scrive fotogrammi numpy RGB in un mp4 tramite ffmpeg."""

    def __init__(self, dst: str, w: int, h: int, fps: int = FPS):
        self.p = subprocess.Popen(
            ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{w}x{h}", "-r", str(fps), "-i", "-", *ENC, dst],
            stdin=subprocess.PIPE,
        )
        self.w, self.h = w, h

    def write(self, frame: np.ndarray) -> None:
        assert frame.shape[0] == self.h and frame.shape[1] == self.w
        self.p.stdin.write(np.ascontiguousarray(frame, dtype=np.uint8).tobytes())

    def close(self) -> None:
        self.p.stdin.close()
        if self.p.wait() != 0:
            raise RuntimeError("ffmpeg: scrittura fotogrammi fallita")


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def ken_burns_frames(im: Image.Image, w: int, h: int, n: int, zoom: float = 1.08, direction: str = "in"):
    """Lento zoom (effetto Ken Burns) su un'immagine già w×h."""
    big = im.resize((int(w * zoom) + 2, int(h * zoom) + 2), Image.LANCZOS)
    arr = np.asarray(big)
    for i in range(n):
        t = i / max(1, n - 1)
        z = 1 + (zoom - 1) * (t if direction == "in" else 1 - t)
        cw, ch = big.width / z, big.height / z  # finestra nell'immagine ingrandita
        x0 = (big.width - cw) / 2
        y0 = (big.height - ch) / 2
        crop = Image.fromarray(arr).crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.BILINEAR)
        yield np.asarray(crop)


def draw_label(frame: Image.Image, text: str, xy: tuple[int, int], size: int, anchor: str = "lt") -> None:
    d = ImageDraw.Draw(frame, "RGBA")
    f = font(FONT_BOLD, size)
    bbox = d.textbbox(xy, text, font=f, anchor=anchor)
    pad = size // 2
    d.rounded_rectangle((bbox[0] - pad, bbox[1] - pad // 2, bbox[2] + pad, bbox[3] + pad // 2),
                        radius=size // 2, fill=(12, 20, 33, 170))
    d.text(xy, text, font=f, fill=IVORY + (255,), anchor=anchor)


def before_after_slider(before: str, after: str, dst: str, fmt: str = "9:16", seconds: float = 7.0,
                        labels: tuple[str, str] = ("OGGI", "PROGETTO")) -> str:
    """Prima/dopo a tendina con linea dorata che scorre (senza AI)."""
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    a = cover(load_rgb(before), w, h)
    b = cover(load_rgb(after), w, h)
    A, B = np.asarray(a), np.asarray(b)
    n = int(seconds * FPS)
    hold = int(1.2 * FPS)
    fw = FrameWriter(dst, w, h)
    lab = max(28, w // 30)
    for i in range(n):
        if i < hold:
            p = 0.0
        elif i > n - hold:
            p = 1.0
        else:
            p = ease((i - hold) / max(1, n - 2 * hold))
        x = int(w * p)
        frame = A.copy()
        if x > 0:
            frame[:, :x] = B[:, :x]
        img = Image.fromarray(frame)
        d = ImageDraw.Draw(img)
        if 0 < x < w:
            d.rectangle((x - 2, 0, x + 2, h), fill=GOLD)
            cy = h // 2
            r = max(18, w // 40)
            d.ellipse((x - r, cy - r, x + r, cy + r), fill=GOLD)
            d.polygon([(x - r // 2, cy), (x - 4, cy - r // 3), (x - 4, cy + r // 3)], fill=NAVY)
            d.polygon([(x + r // 2, cy), (x + 4, cy - r // 3), (x + 4, cy + r // 3)], fill=NAVY)
        m = lab
        if x < w - 4 * lab:
            draw_label(img, labels[0], (w - m, int(h * 0.08)), lab, anchor="rt")
        if x > 4 * lab:
            draw_label(img, labels[1], (m, int(h * 0.08)), lab, anchor="lt")
        fw.write(np.asarray(img))
    fw.close()
    return dst


def crossfade_sequence(images: Sequence[str], dst: str, fmt: str = "9:16", per_image: float = 2.5,
                       fade: float = 1.0, labels: Sequence[str] | None = None) -> str:
    """Timelapse classico: dissolvenze tra foto con lento zoom."""
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    frames_per = int(per_image * FPS)
    fade_n = int(fade * FPS)
    imgs = [cover(load_rgb(p), w, h) for p in images]
    seqs = [list(ken_burns_frames(im, w, h, frames_per + fade_n, zoom=1.06)) for im in imgs]
    fw = FrameWriter(dst, w, h)
    lab = max(28, w // 30)
    for k, seq in enumerate(seqs):
        start = fade_n if k > 0 else 0
        for i in range(start, len(seq) if k == len(seqs) - 1 else frames_per):
            f = seq[i]
            if k < len(seqs) - 1 and i >= frames_per - fade_n:
                j = i - (frames_per - fade_n)
                t = ease(j / max(1, fade_n))
                f = (f.astype(np.float32) * (1 - t) + seqs[k + 1][j].astype(np.float32) * t).astype(np.uint8)
            img = Image.fromarray(f)
            if labels and k < len(labels) and labels[k]:
                draw_label(img, labels[k], (lab, int(h * 0.08)), lab)
            fw.write(np.asarray(img))
    fw.close()
    return dst


def still_clip(image: str, dst: str, fmt: str, seconds: float, zoom: float = 1.06) -> str:
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    im = cover(load_rgb(image), w, h)
    fw = FrameWriter(dst, w, h)
    for f in ken_burns_frames(im, w, h, int(seconds * FPS), zoom=zoom):
        fw.write(f)
    fw.close()
    return dst


# ----------------------------------------------------------------- cartelli
def title_card(dst: str, fmt: str, title: str, subtitle: str = "", lines: Sequence[str] = (),
               logo: str | None = None, seconds: float = 3.0, background: str | None = None) -> str:
    """Cartello elegante (intro/outro) con logo, titolo, sottotitolo e contatti."""
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    if background and os.path.exists(background):
        bg = cover(load_rgb(background), w, h).filter(ImageFilter.GaussianBlur(radius=w / 60))
        bg = Image.blend(bg, Image.new("RGB", (w, h), NAVY), 0.72)
    else:
        bg = Image.new("RGB", (w, h), NAVY)
        # leggero sfumato radiale
        yy, xx = np.mgrid[0:h, 0:w]
        r = np.sqrt(((xx - w / 2) / w) ** 2 + ((yy - h * 0.42) / h) ** 2)
        glow = np.clip(1 - r * 1.6, 0, 1)[..., None] * np.array([28, 30, 34])
        bg = Image.fromarray(np.clip(np.asarray(bg) + glow, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(bg)
    unit = min(w, h)
    y = int(h * (0.30 if h > w else 0.24))
    if logo and os.path.exists(logo):
        lg = Image.open(logo).convert("RGBA")
        lw = int(unit * 0.34)
        lg = lg.resize((lw, max(1, int(lg.height * lw / lg.width))), Image.LANCZOS)
        bg.paste(lg, ((w - lg.width) // 2, y - lg.height // 2), lg)
        y += lg.height // 2 + int(unit * 0.08)
    ft = font(FONT_SERIF, int(unit * 0.085))
    for line in wrap_text(d, title, ft, int(w * 0.84)):
        d.text((w // 2, y), line, font=ft, fill=IVORY, anchor="mt")
        y += int(unit * 0.1)
    if subtitle:
        d.line((w // 2 - unit * 0.08, y + unit * 0.01, w // 2 + unit * 0.08, y + unit * 0.01), fill=GOLD, width=3)
        y += int(unit * 0.045)
        fs = font(FONT_LIGHT, int(unit * 0.04))
        for line in wrap_text(d, subtitle.upper(), fs, int(w * 0.84)):
            d.text((w // 2, y), line, font=fs, fill=GOLD, anchor="mt")
            y += int(unit * 0.055)
    if lines:
        fl = font(FONT_LIGHT, int(unit * 0.032))
        yb = int(h * 0.86) - len(lines) * int(unit * 0.045)
        for line in lines:
            d.text((w // 2, yb), line, font=fl, fill=IVORY, anchor="mt")
            yb += int(unit * 0.045)
    png = dst + ".png"
    bg.save(png)
    n = int(seconds * FPS)
    fade = int(0.5 * FPS)
    fw = FrameWriter(dst, w, h)
    base = np.asarray(bg).astype(np.float32)
    for i, f in enumerate(ken_burns_frames(bg, w, h, n, zoom=1.03)):
        a = min(1.0, i / max(1, fade), (n - 1 - i) / max(1, fade))
        fw.write((np.asarray(f).astype(np.float32) * max(0.0, a)).astype(np.uint8))
    fw.close()
    os.remove(png)
    return dst


def wrap_text(d: ImageDraw.ImageDraw, text: str, f, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if d.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


# ----------------------------------------------------------------- concatenazione
def concat_xfade(clips: Sequence[str], dst: str, fmt: str, trans: float = 0.6, transition: str = "fade",
                 mode: str = "crop") -> str:
    """Unisce clip con dissolvenze incrociate, normalizzando formato e fps."""
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    with tempfile.TemporaryDirectory() as td:
        norm = []
        for i, c in enumerate(clips):
            out = os.path.join(td, f"n{i}.mp4")
            normalize_clip(c, out, w, h, FPS, mode)
            norm.append(out)
        if len(norm) == 1:
            shutil.copy(norm[0], dst)
            return dst
        durs = [duration(c) for c in norm]
        inputs: list[str] = []
        for c in norm:
            inputs += ["-i", c]
        parts, last, offset = [], "[0:v]", 0.0
        for i in range(1, len(norm)):
            offset += durs[i - 1] - trans
            out = f"[x{i}]"
            parts.append(f"{last}[{i}:v]xfade=transition={transition}:duration={trans}:offset={offset:.3f}{out}")
            last = out
        ffmpeg(*inputs, "-filter_complex", ";".join(parts), "-map", last, *ENC, dst)
    return dst


# ----------------------------------------------------------------- sottotitoli
@dataclass
class Seg:
    start: float
    end: float
    text: str


def split_sentences(text: str) -> list[str]:
    import re
    parts = re.split(r"(?<=[\.\!\?;:])\s+|\n+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def segments_from_text(text: str, total: float, max_chars: int = 38) -> list[Seg]:
    """Sottotitoli stimati (senza trascrizione): durata proporzionale ai caratteri."""
    chunks: list[str] = []
    for s in split_sentences(text):
        words, cur = s.split(), ""
        for wd in words:
            t = (cur + " " + wd).strip()
            if len(t) > max_chars and cur:
                chunks.append(cur)
                cur = wd
            else:
                cur = t
        if cur:
            chunks.append(cur)
    tot_chars = sum(len(c) for c in chunks) or 1
    segs, t = [], 0.0
    for c in chunks:
        d = total * len(c) / tot_chars
        segs.append(Seg(t, t + d, c))
        t += d
    return segs


def segments_from_words(words: Iterable[dict], max_chars: int = 38, max_gap: float = 0.6) -> list[Seg]:
    """Raggruppa le parole di whisper (start,end,word) in righe di sottotitoli."""
    segs: list[Seg] = []
    cur: list[dict] = []

    def flush():
        if cur:
            segs.append(Seg(cur[0]["start"], cur[-1]["end"], " ".join(x["word"].strip() for x in cur).strip()))
            cur.clear()

    for wd in words:
        text = " ".join(x["word"].strip() for x in cur + [wd])
        gap = wd["start"] - cur[-1]["end"] if cur else 0
        if cur and (len(text) > max_chars or gap > max_gap):
            flush()
        cur.append(wd)
        if wd["word"].strip()[-1:] in ".!?":
            flush()
    flush()
    return segs


def ass_time(t: float) -> str:
    t = max(0.0, t)
    hh = int(t // 3600)
    mm = int(t % 3600 // 60)
    ss = t % 60
    return f"{hh}:{mm:02d}:{ss:05.2f}"


def write_ass(segs: Sequence[Seg], dst: str, w: int, h: int) -> str:
    size = int(min(w, h) * 0.058)
    margin_v = int(h * (0.16 if h > w else 0.08))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Montserrat SemiBold,{size},&H00FFFFFF,&H00FFFFFF,&H00211408,&H64000000,0,0,0,0,100,100,0,0,1,{max(2, size // 14)},{max(1, size // 20)},2,{int(w*0.08)},{int(w*0.08)},{margin_v},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    for s in segs:
        txt = s.text.replace("\n", " ").replace("{", "(").replace("}", ")")
        lines.append(f"Dialogue: 0,{ass_time(s.start)},{ass_time(s.end)},Main,,0,0,0,,{{\\fad(120,120)}}{txt}")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")
    return dst


# ----------------------------------------------------------------- audio
def to_wav(src: str, dst: str, sr: int = 48000) -> str:
    ffmpeg("-i", src, "-vn", "-ac", "1", "-ar", str(sr), dst)
    return dst


def concat_audio(parts: Sequence[str], dst: str, pause: float = 0.25, sr: int = 48000) -> str:
    with tempfile.TemporaryDirectory() as td:
        sil = os.path.join(td, "sil.wav")
        ffmpeg("-f", "lavfi", "-i", f"anullsrc=r={sr}:cl=mono", "-t", f"{pause}", sil)
        lst = os.path.join(td, "list.txt")
        with open(lst, "w") as f:
            for i, p in enumerate(parts):
                w = os.path.join(td, f"p{i}.wav")
                to_wav(p, w, sr)
                f.write(f"file '{w}'\n")
                if i < len(parts) - 1:
                    f.write(f"file '{sil}'\n")
        ffmpeg("-f", "concat", "-safe", "0", "-i", lst, "-c:a", "pcm_s16le", dst)
    return dst


# ----------------------------------------------------------------- finale
def finalize(video: str, dst: str, fmt: str, *, fit: str = "crop", logo: str | None = None,
             logo_pos: str = "tr", subs: str | None = None, voice: str | None = None,
             music: str | None = None, music_vol: float = 0.18, keep_audio: bool = False,
             fade_out: bool = True) -> str:
    """Passaggio unico finale: formato, logo, sottotitoli, voce + musica con ducking."""
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    vdur = duration(video)
    adur = duration(voice) if voice else 0.0
    total = max(vdur, adur + 0.4) if voice else vdur
    with tempfile.TemporaryDirectory() as td:
        base = os.path.join(td, "base.mp4")
        normalize_clip(video, base, w, h, FPS, fit)
        if total > vdur + 0.05:
            ext = os.path.join(td, "ext.mp4")
            extend_last_frame(base, ext, total)
            base = ext
        inputs = ["-i", base]
        idx = 1
        vchain = "[0:v]"
        filters = []
        if subs:
            subs_esc = subs.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
            filters.append(f"{vchain}subtitles='{subs_esc}':fontsdir='{FONT_DIR}'[vs]")
            vchain = "[vs]"
        if logo and os.path.exists(logo):
            inputs += ["-i", logo]
            lw = int(min(w, h) * 0.22)
            m = int(min(w, h) * 0.05)
            pos = {"tr": f"W-w-{m}:{m}", "tl": f"{m}:{m}", "br": f"W-w-{m}:H-h-{m}", "bl": f"{m}:H-h-{m}",
                   "tc": f"(W-w)/2:{m}"}.get(logo_pos, f"W-w-{m}:{m}")
            filters.append(f"[{idx}:v]scale={lw}:-1,format=rgba,colorchannelmixer=aa=0.92[lg]")
            filters.append(f"{vchain}[lg]overlay={pos}[vl]")
            vchain = "[vl]"
            idx += 1
        if fade_out:
            filters.append(f"{vchain}fade=t=out:st={max(0, total - 0.6):.3f}:d=0.6[vf]")
            vchain = "[vf]"
        achain = None
        if voice:
            inputs += ["-i", voice]
            vi = idx
            idx += 1
            filters.append(f"[{vi}:a]aresample=48000,aformat=channel_layouts=stereo,apad[voice]")
            achain = "[voice]"
        if music:
            inputs += ["-stream_loop", "-1", "-i", music]
            mi = idx
            idx += 1
            filters.append(f"[{mi}:a]aresample=48000,aformat=channel_layouts=stereo,volume={music_vol},"
                           f"afade=t=in:d=1.0,afade=t=out:st={max(0, total - 1.5):.3f}:d=1.5[mus]")
            if achain:
                filters.append("[voice]asplit=2[v1][v2]")
                filters.append("[mus][v1]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400[duck]")
                filters.append("[duck][v2]amix=inputs=2:duration=longest:normalize=0[amix]")
                achain = "[amix]"
            else:
                achain = "[mus]"
        elif keep_audio and has_audio(video):
            achain = "0:a"
        if achain and achain.startswith("["):
            filters.append(f"{achain}loudnorm=I=-16:TP=-1.5:LRA=11[aout]")
            achain = "[aout]"
        args = [*inputs]
        if filters:
            args += ["-filter_complex", ";".join(filters)]
        args += ["-map", vchain if vchain != "[0:v]" else "0:v"]
        if achain:
            args += ["-map", achain, "-c:a", "aac", "-b:a", "192k"]
        args += ["-t", f"{total:.3f}", *ENC, dst]
        ffmpeg(*args)
    return dst


def thumbnail(video: str, dst: str, at: float | None = None) -> str:
    t = at if at is not None else min(1.5, duration(video) / 2)
    ffmpeg("-ss", f"{t:.2f}", "-i", video, "-frames:v", "1", "-vf", "scale=540:-2", "-q:v", "3", dst)
    return dst
