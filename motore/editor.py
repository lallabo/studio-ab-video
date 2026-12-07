"""Strumenti di montaggio "intelligente" senza GPU (stile Shorty / CapCut):
cambi scena, silenzi, inquadratura sul volto, look colore, sottotitoli dinamici,
taglio e unione con audio.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass, field

import media as M

FILLERS = {"ehm", "eh", "ehh", "uhm", "um", "uh", "mmm", "mm", "ah", "ahm", "emm", "hmm"}

LOOKS = {
    "naturale": "",
    "caldo": "colorbalance=rs=.06:gs=.02:bs=-.06:rm=.04:bm=-.04,eq=saturation=1.08:contrast=1.04",
    "freddo": "colorbalance=rs=-.05:bs=.06:bm=.04,eq=saturation=0.98:contrast=1.05",
    "cinematico": "curves=preset=medium_contrast,colorbalance=rs=-.04:bs=.05:rh=.06:bh=-.05,eq=saturation=0.92",
    "luminoso": "eq=brightness=0.04:contrast=1.06:saturation=1.12:gamma=1.04",
    "lusso": "curves=preset=medium_contrast,colorbalance=rm=.03:gm=.01:bm=-.04:rh=.05:bh=-.03,eq=saturation=0.9:gamma=0.98",
    "bianco_nero": "hue=s=0,curves=preset=increase_contrast",
}


@dataclass
class Shot:
    id: str
    clip: str
    start: float
    end: float
    kind: str = "video"  # video | foto
    desc: str = ""
    quality: float = 5.0
    speech: str = ""
    words: list = field(default_factory=list)

    @property
    def dur(self) -> float:
        return self.end - self.start


# ---------------------------------------------------------------- analisi
def scene_cuts(path: str, threshold: float = 0.32) -> list[float]:
    """Istanti dei cambi d'inquadratura (filtro scene di ffmpeg)."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vf",
                        f"scale=320:-2,select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return [float(m) for m in re.findall(r"pts_time:([\d\.]+)", p.stdout)]


def shots_of(clip: str, cid: str, min_len: float = 1.2, max_len: float = 8.0) -> list[Shot]:
    d = M.duration(clip)
    cuts = [0.0] + [c for c in scene_cuts(clip) if 0.3 < c < d - 0.3] + [d]
    out: list[Shot] = []
    for a, b in zip(cuts, cuts[1:]):
        if b - a < min_len and out:  # troppo corta: la unisco alla precedente
            out[-1].end = b
            continue
        t = a
        while b - t > max_len * 1.5:  # inquadrature lunghe: le divido
            out.append(Shot(f"{cid}s{len(out)}", clip, t, t + max_len))
            t += max_len
        out.append(Shot(f"{cid}s{len(out)}", clip, t, b))
    return out


def silences(path: str, noise_db: int = -35, min_sil: float = 0.55) -> list[tuple[float, float]]:
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", f"silencedetect=noise={noise_db}dB:d={min_sil}",
                        "-vn", "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d\.]+)", p.stdout)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d\.]+)", p.stdout)]
    if len(ends) < len(starts):
        ends.append(M.duration(path))
    return list(zip(starts, ends))


def keep_ranges(start: float, end: float, sil: list[tuple[float, float]], words: list[dict] | None = None,
                pad: float = 0.12, min_keep: float = 0.4) -> list[tuple[float, float]]:
    """Intervalli da tenere dentro [start, end], togliendo pause lunghe e intercalari (ehm, uhm…)."""
    cut = [(max(start, a + pad), min(end, b - pad)) for a, b in sil if b > start and a < end]
    for w in words or []:
        if re.sub(r"[^\wàèéìòù]", "", w["word"].lower()) in FILLERS and start <= w["start"] < end:
            cut.append((max(start, w["start"] - 0.03), min(end, w["end"] + 0.03)))
    cut = sorted((a, b) for a, b in cut if b - a > 0.05)
    keep, t = [], start
    for a, b in cut:
        if a > t:
            keep.append((t, a))
        t = max(t, b)
    if end > t:
        keep.append((t, end))
    return [(a, b) for a, b in keep if b - a >= min_keep]


def keyframe(clip: str, t: float, dst: str) -> str:
    M.ffmpeg("-ss", f"{t:.2f}", "-i", clip, "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "3", dst)
    return dst


def face_center(clip: str, start: float, end: float, samples: int = 5) -> float | None:
    """Posizione orizzontale media dei volti (0–1) per inquadrare in verticale; None se nessun volto."""
    try:
        import cv2
    except ImportError:
        return None
    try:
        casc = cv2.CascadeClassifier(os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml"))
    except Exception:  # noqa: BLE001
        return None
    if casc.empty():  # rilevatore non disponibile: inquadratura centrale
        return None
    xs = []
    with tempfile.TemporaryDirectory() as td:
        for i in range(samples):
            t = start + (end - start) * (i + 0.5) / samples
            f = os.path.join(td, f"{i}.jpg")
            try:
                keyframe(clip, t, f)
            except RuntimeError:
                continue
            img = cv2.imread(f)
            if img is None:
                continue
            g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            faces = casc.detectMultiScale(g, 1.1, 5, minSize=(img.shape[1] // 14, img.shape[1] // 14))
            if len(faces):
                x, y, w, h = max(faces, key=lambda r: r[2] * r[3])
                xs.append((x + w / 2) / img.shape[1])
    return sorted(xs)[len(xs) // 2] if xs else None


def pacing(clip: str) -> dict:
    """Ritmo di un video di riferimento: durata, numero di tagli, durata media delle inquadrature."""
    d = M.duration(clip)
    cuts = scene_cuts(clip, 0.3)
    w, h = M.video_size(clip)
    n = len(cuts) + 1
    return {"duration": round(d, 1), "shots": n, "avg_shot": round(d / n, 2),
            "aspect": "9:16" if h > w * 1.2 else "16:9" if w > h * 1.2 else "1:1"}


# ---------------------------------------------------------------- resa
def look_filter(name: str) -> str:
    return LOOKS.get(name or "naturale", "")


def render_piece(src: str, a: float, b: float, dst: str, w: int, h: int, *, center: float | None = None,
                 look: str = "", is_photo: bool = False, speed: float = 1.0) -> str:
    """Un pezzo del montaggio, già nel formato finale, con audio (silenzio se manca)."""
    dur = (b - a) / speed
    if center is not None and not is_photo:
        sw, sh = M.video_size(src)
        if sw / sh <= w / h + 0.01:  # la sorgente non è più larga del formato: niente inseguimento
            center = None
    crop = (f"scale=-2:{h}:flags=lanczos,crop={w}:{h}:'max(0,min(iw-{w},iw*{center:.3f}-{w}/2))':0"
            if center is not None else
            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}")
    vf = [crop, "setsar=1", f"fps={M.FPS}"]
    if speed != 1.0:
        vf.insert(0, f"setpts=PTS/{speed}")
    lf = look_filter(look)
    if lf:
        vf.append(lf)
    if is_photo:
        frames = int(dur * M.FPS)
        vf = [f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,crop={w * 2}:{h * 2}",
              f"zoompan=z='min(zoom+0.0009,1.12)':d={frames}:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s={w}x{h}:fps={M.FPS}",
              "setsar=1"] + ([lf] if lf else [])
        M.ffmpeg("-loop", "1", "-i", src, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{dur:.3f}",
                 "-filter_complex", f"[0:v]{','.join(vf)}[v]", "-map", "[v]", "-map", "1:a",
                 *M.ENC, "-c:a", "aac", "-b:a", "192k", "-shortest", dst)
        return dst
    has_a = M.has_audio(src)
    args = ["-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", src]
    if not has_a:
        args += ["-f", "lavfi", "-t", f"{dur:.3f}", "-i", "anullsrc=r=48000:cl=stereo"]
    af = "aresample=48000,aformat=channel_layouts=stereo"
    if speed != 1.0:
        af += f",atempo={speed}"
    af += ",afade=t=in:d=0.03,afade=t=out:st=%.3f:d=0.05" % max(0, dur - 0.05)
    M.ffmpeg(*args, "-filter_complex", f"[0:v]{','.join(vf)}[v];[{0 if has_a else 1}:a]{af}[a]",
             "-map", "[v]", "-map", "[a]", "-t", f"{dur:.3f}", *M.ENC, "-c:a", "aac", "-b:a", "192k", dst)
    return dst


def concat_av(pieces: list[str], dst: str, trans: float = 0.0) -> str:
    """Unisce pezzi con audio: tagli netti (trans=0) o dissolvenze incrociate."""
    if len(pieces) == 1:
        M.ffmpeg("-i", pieces[0], "-c", "copy", dst)
        return dst
    inputs = []
    for p in pieces:
        inputs += ["-i", p]
    n = len(pieces)
    if trans <= 0:
        chain = "".join(f"[{i}:v][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[v][a]"
    else:
        durs = [M.duration(p) for p in pieces]
        parts, lv, la, off = [], "[0:v]", "[0:a]", 0.0
        for i in range(1, n):
            off += durs[i - 1] - trans
            parts.append(f"{lv}[{i}:v]xfade=transition=fade:duration={trans}:offset={off:.3f}[v{i}]")
            parts.append(f"{la}[{i}:a]acrossfade=d={trans}[a{i}]")
            lv, la = f"[v{i}]", f"[a{i}]"
        chain = ";".join(parts) + f";{lv}null[v];{la}anull[a]"
    M.ffmpeg(*inputs, "-filter_complex", chain, "-map", "[v]", "-map", "[a]", *M.ENC, "-c:a", "aac", "-b:a", "192k", dst)
    return dst


def extract_audio(video: str, dst: str) -> str:
    M.ffmpeg("-i", video, "-vn", "-ac", "2", "-ar", "48000", dst)
    return dst


# ---------------------------------------------------------------- sottotitoli dinamici (parola per parola)
def ass_color(rgb) -> str:
    r, g, b = rgb
    return f"&H00{b:02X}{g:02X}{r:02X}"


def write_dynamic_ass(words: list[dict], dst: str, w: int, h: int, max_words: int = 3, upper: bool = True,
                      overlays: list[dict] | None = None) -> str:
    """Sottotitoli 'da reel': poche parole alla volta, la parola detta si accende in oro."""
    size = int(min(w, h) * (0.066 if h > w else 0.055))
    y = int(h * (0.64 if h > w else 0.80))
    gold = ass_color(M.GOLD)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 1
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Dyn,Montserrat SemiBold,{size},&H00FFFFFF,&H00FFFFFF,&H00140C0B,&H78000000,0,0,0,0,100,100,1,0,1,{max(3, size // 12)},{max(1, size // 18)},5,{int(w*0.07)},{int(w*0.07)},0,1
Style: Info,Montserrat SemiBold,{int(size * 0.8)},&H00F0EEF3,&H00FFFFFF,&H00140C0B,&H8C140C0B,0,0,0,0,100,100,2,0,3,{max(8, size // 5)},0,1,{int(w*0.07)},{int(w*0.07)},{int(h*(0.2 if h > w else 0.12))},1
Style: Hook,Cormorant Garamond SemiBold,{int(size * 1.15)},&H00F0EEF3,&H00FFFFFF,&H00140C0B,&H96000000,0,0,0,0,100,100,0,0,3,{max(10, size // 4)},0,8,{int(w*0.08)},{int(w*0.08)},{int(h*0.12)},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    # raggruppo le parole in righe brevi, spezzando sulle pause e sulla punteggiatura
    lines, cur = [], []
    for wd in words:
        if cur and (len(cur) >= max_words or wd["start"] - cur[-1]["end"] > 0.5
                    or cur[-1]["word"].strip()[-1:] in ".!?,;:"):
            lines.append(cur)
            cur = []
        cur.append(wd)
    if cur:
        lines.append(cur)
    clean = lambda s: s.strip().replace("{", "(").replace("}", ")")
    for ln in lines:
        txt = [clean(x["word"]).upper() if upper else clean(x["word"]) for x in ln]
        for i, wd in enumerate(ln):
            st = wd["start"]
            en = ln[i + 1]["start"] if i + 1 < len(ln) else wd["end"] + 0.15
            parts = []
            for j, t in enumerate(txt):
                parts.append(f"{{\\c{gold}&\\fscx112\\fscy112}}{t}{{\\r}}" if j == i else t)
            pos = f"{{\\pos({w // 2},{y})}}" + ("{\\fad(80,0)}" if i == 0 else "")
            ev.append(f"Dialogue: 0,{M.ass_time(st)},{M.ass_time(en)},Dyn,,0,0,0,,{pos}{' '.join(parts)}")
    for o in overlays or []:
        stl = "Info" if o.get("info") else "Hook"
        ev.append(f"Dialogue: 1,{M.ass_time(o['start'])},{M.ass_time(o['end'])},{stl},,0,0,0,,"
                  f"{{\\fad(200,200)}}{clean(o['text']).upper() if stl == 'Info' else clean(o['text'])}")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(ev) + "\n")
    return dst


def overlays_ass(overlays: list[dict], dst: str, w: int, h: int) -> str:
    return write_dynamic_ass([], dst, w, h, overlays=overlays)


def parse_json(text: str):
    """Estrae il primo oggetto JSON da una risposta del modello."""
    if not text:
        return None
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = min([i for i in (text.find("{"), text.find("[")) if i >= 0], default=-1)
    if start < 0:
        return None
    for end in range(len(text), start, -1):
        try:
            return json.loads(text[start:end])
        except json.JSONDecodeError:
            continue
    return None


def remap_words(words: list[dict], ranges: list[tuple[float, float]], offsets: list[float]) -> list[dict]:
    """Riporta i tempi delle parole sulla linea del tempo del montaggio (dopo tagli e unioni)."""
    out = []
    for (a, b), off in zip(ranges, offsets):
        for w in words:
            if w["start"] >= a - 0.02 and w["end"] <= b + 0.08:
                out.append({"start": off + max(0.0, w["start"] - a), "end": off + min(b, w["end"]) - a,
                            "word": w["word"]})
    return out


def words_to_srt(segments: list[dict], dst: str) -> str:
    def ts(t):
        h, r = divmod(max(0.0, t), 3600)
        m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d},{int((s - int(s)) * 1000):03d}"
    with open(dst, "w", encoding="utf-8") as f:
        for i, s in enumerate(segments, 1):
            f.write(f"{i}\n{ts(s['start'])} --> {ts(s['end'])}\n{s['text'].strip()}\n\n")
    return dst


def srt_to_vtt(srt: str, dst: str) -> str:
    txt = open(srt, encoding="utf-8").read()
    txt = re.sub(r"(\d{2}:\d{2}:\d{2}),(\d{3})", r"\1.\2", txt)
    open(dst, "w", encoding="utf-8").write("WEBVTT\n\n" + txt)
    return dst


def fit_audio(src: str, dst: str, max_seconds: float, max_speed: float = 1.3) -> str:
    """Accelera leggermente una frase doppiata se è più lunga dello spazio disponibile."""
    d = M.duration(src)
    speed = min(max_speed, d / max_seconds) if max_seconds > 0 and d > max_seconds else 1.0
    if speed > 1.01:
        M.ffmpeg("-i", src, "-af", f"atempo={speed:.3f}", "-ar", "48000", "-ac", "1", dst)
    else:
        M.ffmpeg("-i", src, "-ar", "48000", "-ac", "1", dst)
    return dst


def place_on_timeline(clips: list[tuple[float, str]], dst: str, min_total: float = 0.0) -> str:
    """Posiziona frasi audio (inizio, file) su una traccia; se una frase sfora, la successiva slitta."""
    with tempfile.TemporaryDirectory() as td:
        inputs, parts, t_end = [], [], 0.0
        for i, (start, path) in enumerate(clips):
            st = max(start, t_end + 0.05)
            t_end = st + M.duration(path)
            inputs += ["-i", path]
            parts.append(f"[{i}:a]adelay={int(st * 1000)}:all=1[d{i}]")
        total = max(t_end, min_total) + 0.3
        mix = "".join(f"[d{i}]" for i in range(len(clips)))
        fc = ";".join(parts) + f";{mix}amix=inputs={len(clips)}:normalize=0,apad,atrim=0:{total:.3f}[a]"
        M.ffmpeg(*inputs, "-filter_complex", fc, "-map", "[a]", "-ar", "48000", "-ac", "1", dst)
    return dst


def append_overlays(ass_path: str, overlays: list[dict], w: int, h: int) -> str:
    """Aggiunge titoli e dati (stili Hook/Info) a un file di sottotitoli classici."""
    tmp = ass_path + ".ov.ass"
    write_dynamic_ass([], tmp, w, h, overlays=overlays)
    ov = open(tmp, encoding="utf-8").read().splitlines()
    styles = [l for l in ov if l.startswith("Style: Hook") or l.startswith("Style: Info")]
    events = [l for l in ov if l.startswith("Dialogue:")]
    out = []
    for line in open(ass_path, encoding="utf-8").read().splitlines():
        out.append(line)
        if line.startswith("Style: Main"):
            out += styles
    open(ass_path, "w", encoding="utf-8").write("\n".join(out + events) + "\n")
    return ass_path
