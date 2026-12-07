"""I sei tipi di video: dalla richiesta dell'app al file finito."""
from __future__ import annotations

import json
import math
import os
import shutil

import media as M

# ---------------------------------------------------------------- testi per il modello video
# Regole per il realismo (valgono per tutti i testi): un solo movimento di camera, lento e descritto
# con termini da operatore; luce e materiali reali; geometrie ferme. Il modello rende meglio i testi
# in inglese, quindi restano in inglese.
REAL = ("photorealistic real camera footage, shot on a full-frame cinema camera with a prime lens, "
        "natural light with soft realistic shadows, true-to-life colors, physically accurate reflections, "
        "real material textures (stone, wood, glass, fabric), crisp fine detail, stable geometry, "
        "perfectly straight vertical lines, no warping")

CAMERA = {
    "drone_avanti": "Aerial drone shot gliding slowly and steadily forward toward the building at constant "
                    "altitude, gentle perspective change, the architecture stays rigid and unchanged",
    "drone_orbita": "Aerial drone shot slowly orbiting the building from left to right at constant distance "
                    "and altitude, smooth natural parallax between building, trees and background, level "
                    "horizon, the building keeps exactly its shape",
    "dolly_in": "Slow dolly-in on a stabilized gimbal, the camera moves straight forward toward the center "
                "of the scene, steady and continuous, nothing in the scene changes shape",
    "dolly_out": "Slow dolly-out on a stabilized gimbal, the camera pulls straight back revealing more of the "
                 "space, steady and continuous, nothing in the scene changes shape",
    "panoramica": "Slow horizontal pan from left to right on a fluid-head tripod, constant speed, level "
                  "horizon, vertical lines remain vertical",
    "gru": "Slow crane shot rising vertically, the camera lifts smoothly and reveals the building and its "
           "surroundings, constant speed, level horizon",
    "interno": "Slow steadicam walkthrough moving forward through the interior at walking pace, eye level, "
               "soft daylight entering from the windows, furniture and walls stay perfectly still",
    "giorno_notte": "Locked-off static camera, natural time-lapse from late afternoon to blue hour: the sky "
                    "slowly darkens to deep blue, warm interior and garden lights turn on one by one, the "
                    "building does not move or change",
    "vita": "Locked-off static camera, the scene is alive with subtle natural motion: leaves and plants sway "
            "gently in a light breeze, clouds drift slowly, soft light shimmers on glass and water, the "
            "building does not move or change",
}

AZIONI = {
    "parla": "The {p} talks naturally to the camera as in a real interview, relaxed breathing, natural blinking, "
             "small head movements and occasional light hand gestures, calm and confident expression, static "
             "camera at eye level, shallow depth of field, real skin texture with pores, sharp eyes",
    "cammina": "The {p} walks slowly toward the camera with relaxed confident posture and a warm natural smile, "
               "the camera tracks backward smoothly at the same pace, natural arm swing, real skin texture",
    "indica": "The {p} turns slightly and gestures with an open hand toward the building behind, then looks "
              "back at the camera and smiles naturally, static camera, real skin texture, natural hands",
    "panorama": "The {p} looks around admiring the space with a natural expression, then smiles at the camera, "
                "slow gentle camera push-in, real skin texture, natural hands",
    "benvenuto": "The {p} smiles warmly and makes a natural welcoming gesture with both hands toward the camera, "
                 "static camera, real skin texture, natural hands",
}

TRASFORMA = ("Locked-off static camera, construction time-lapse of the same site seen from the same "
             "viewpoint: scaffolding, cranes and building materials gradually disappear while the finished "
             "facades, windows and landscaping appear exactly as in the final frame, natural daylight")


def with_real(prompt: str) -> str:
    return f"{prompt}. {REAL}."


def person_word(avatar: dict) -> str:
    return {"donna": "woman", "uomo": "man"}.get((avatar or {}).get("genere", ""), "person")


# ---------------------------------------------------------------- contesto di lavoro
class Ctx:
    """Strumenti a disposizione di una pipeline (fornito dal motore)."""

    def __init__(self, job, engine, workdir):
        self.job, self.engine, self.dir = job, engine, workdir
        self.fmt = job.get("format", "16:9")
        self.fit = job.get("fit", "crop")

    def file(self, path: str | None) -> str | None:
        if not path:
            return None
        return self.engine.fetch(path)

    def p(self, name: str) -> str:
        return os.path.join(self.dir, name)

    def stage(self, msg: str, progress: float) -> None:
        self.engine.report(self.job["id"], msg, progress)

    def check_cancel(self) -> None:
        self.engine.check_cancel(self.job["id"])


# ---------------------------------------------------------------- voce e sottotitoli
def prepare_voice(ctx: Ctx, avatar: dict | None) -> str | None:
    """Restituisce il .wav della voce (clonata o registrata) oppure None."""
    v = ctx.job.get("voice") or {}
    mode = v.get("mode", "none")
    if mode == "audio" and v.get("audio"):
        return M.to_wav(ctx.file(v["audio"]), ctx.p("voce.wav"))
    if mode == "tts" and (v.get("text") or "").strip():
        ref_path = (avatar or {}).get("voice") or v.get("ref")
        if not ref_path:
            raise RuntimeError("Per la voce clonata serve un campione della tua voce nell'avatar.")
        ref = ctx.p("rif.wav")
        # campione pulito: mono 24 kHz, silenzi iniziali tolti, max 20 s
        M.ffmpeg("-i", ctx.file(ref_path), "-af",
                 "silenceremove=start_periods=1:start_threshold=-45dB,highpass=f=70,loudnorm",
                 "-ac", "1", "-ar", "24000", "-t", "20", ref)
        ctx.stage("Genero la voce", 0.12)
        out = ctx.p("voce_tts.wav")
        ctx.engine.tts([{"text": v["text"], "lang": v.get("lang", "it"), "ref": ref, "out": out}])
        return M.to_wav(out, ctx.p("voce.wav"))
    return None


def subtitles_for(ctx: Ctx, voice: str | None, offset: float = 0.0) -> str | None:
    """File .ass dei sottotitoli, sincronizzati sulla voce (trascrizione) se possibile."""
    if not ctx.job.get("subtitles") or not voice:
        return None
    v = ctx.job.get("voice") or {}
    w, h = M.FORMATS.get(ctx.fmt, M.FORMATS["9:16"])
    segs = []
    try:
        words = ctx.engine.whisper(voice, v.get("lang", "it"))
        segs = M.segments_from_words(words)
    except Exception as e:  # noqa: BLE001
        print(f"[sottotitoli] trascrizione non riuscita: {e}", flush=True)
    if not segs and v.get("text"):
        segs = M.segments_from_text(v["text"], M.duration(voice))
    if not segs:
        return None
    for s in segs:
        s.start += offset
        s.end += offset
    return M.write_ass(segs, ctx.p("sub.ass"), w, h)


def brand(ctx: Ctx):
    b = ctx.job.get("brand") or {}
    logo = ctx.file(b.get("logo")) if b.get("logo") else None
    return b, logo


def intro_outro(ctx: Ctx, clips: list[str], background: str | None = None) -> list[str]:
    b, logo = brand(ctx)
    intro = ctx.job.get("intro") or {}
    out = list(clips)
    if intro.get("title"):
        out.insert(0, M.title_card(ctx.p("intro.mp4"), ctx.fmt, intro["title"], intro.get("subtitle", ""),
                                   logo=logo, seconds=3.0, background=background))
    if b.get("outro"):
        out.append(M.title_card(ctx.p("outro.mp4"), ctx.fmt, b.get("outro_title") or "Contattaci",
                                b.get("outro_subtitle", ""), lines=b.get("contacts") or [], logo=logo,
                                seconds=3.5, background=background))
    return out


SEG = 5.0  # secondi di un pezzo di video AI (81 fotogrammi a 16 al secondo)
TRANS = 0.6  # durata delle dissolvenze tra le parti (concat_xfade)


def target_seconds(ctx: Ctx) -> float | None:
    """Durata totale scelta nell'app (5–30 s), oppure None."""
    d = ctx.job.get("duration")
    return max(5.0, min(30.0, float(d))) if d else None


def body_budget(ctx: Ctx, total: float) -> float:
    """Secondi per il contenuto, tolti i cartelli iniziale e finale (che si sovrappongono con le dissolvenze)."""
    b = ctx.job.get("brand") or {}
    cards = 0.0
    if ctx.job.get("intro"):
        cards += 3.0 - TRANS
    if b.get("outro", True):
        cards += 3.5 - TRANS
    return max(3.0, total - cards)


def segments_for(seconds: float) -> int:
    return max(1, min(6, math.ceil(seconds / SEG - 0.05)))


def deliver(ctx: Ctx, video: str, voice: str | None = None, subs: str | None = None,
            keep_audio: bool = False) -> str:
    b, logo = brand(ctx)
    tgt = target_seconds(ctx)
    if tgt and M.duration(video) > tgt + 0.05:
        video = M.trim(video, ctx.p("durata.mp4"), tgt)
    music = ctx.file(ctx.job.get("music")) if ctx.job.get("music") else None
    ctx.stage("Montaggio finale", 0.93)
    final = ctx.p("finale.mp4")
    M.finalize(video, final, ctx.fmt, fit=ctx.fit, logo=logo if b.get("watermark", True) else None,
               logo_pos=b.get("logo_pos", "tr"), subs=subs, voice=voice, music=music,
               music_vol=float(ctx.job.get("music_volume", 0.18)), keep_audio=keep_audio)
    return final


def ai_clip(ctx: Ctx, image: str, prompt: str, name: str, last: str | None = None, frames: int = 81, segments: int = 1,
            seed: int = 42) -> dict:
    return {"image": image, "last_image": last, "prompt": prompt, "out": ctx.p(name), "frames": frames,
            "seed": seed, "segments": segments}


def enhance_all(ctx: Ctx, clips: list[str], fps: int = M.FPS, p0: float | None = None,
                p1: float | None = None) -> list[str]:
    """Rifinisce i clip AI: fluidità RIFE, dettagli Real-ESRGAN, grana leggera.
    Se la rifinitura non riesce usa il metodo classico, così il video viene comunque consegnato."""
    outs = [c.replace(".mp4", f"_hq{fps}.mp4") for c in clips]
    film = bool(ctx.job.get("film_look", True))
    if hasattr(ctx.engine, "enhance") and os.environ.get("SABV_ENHANCE", "1") == "1":
        try:
            # risoluzione finale vera (es. 1920x1080 per il 16:9): il clip non viene più ingrandito dopo
            target = list(M.FORMATS.get(ctx.fmt, (1920, 1080)))
            ctx.engine.enhance([{"src": c, "dst": o, "fps": fps, "upscale": 2, "target": target, "film": film}
                                for c, o in zip(clips, outs)], p0, p1)
            if all(os.path.exists(o) for o in outs):
                return outs
        except Exception as e:  # noqa: BLE001
            print(f"[rifinitura] non riuscita, uso il metodo classico: {e}", flush=True)
    return [M.interpolate(c, o, fps, film=film) for c, o in zip(clips, outs)]


def smooth(ctx: Ctx, clip: str, fps: int = M.FPS) -> str:
    return enhance_all(ctx, [clip], fps)[0]


# ---------------------------------------------------------------- 1. avatar che parla
def avatar_parla(ctx: Ctx) -> str:
    j = ctx.job
    avatar = ctx.engine.avatar(j["avatar"])
    photo = ctx.file(avatar["photos"][int(j.get("photo_index", 0)) % len(avatar["photos"])])
    voice = prepare_voice(ctx, avatar)
    if not voice:
        raise RuntimeError("Serve un testo da far leggere o un audio registrato.")
    vdur = M.duration(voice)
    ctx.check_cancel()

    # immagine di partenza: foto originale o foto inserita nel render
    if j.get("background") == "render" and j.get("render"):
        ctx.stage("Inserisco l'avatar nel render", 0.2)
        import compose
        start = compose.avatar_in_scene(photo, M.prep_image(ctx.file(j["render"]), ctx.p("bg.jpg"), ctx.fmt, "crop"),
                                        ctx.p("start.jpg"), position=j.get("position", "right"),
                                        height_frac=float(j.get("height", 0.78)))
    else:
        start = M.prep_image(photo, ctx.p("start.jpg"), ctx.fmt, "crop" if j.get("fit") != "fit" else "fit")

    ctx.stage("Animo l'avatar (video AI)", 0.25)
    prompt = with_real(AZIONI["parla"].format(p=person_word(avatar)))
    # Ogni clip inizia e finisce sulla tua foto: si ripetono in avanti senza l'effetto "moviola"
    # dell'avanti-indietro. Oltre 10 s di voce si generano 2 clip diversi per non ripetere gli stessi gesti.
    n = 2 if vdur > 10 else 1
    clips = [ai_clip(ctx, start, prompt, f"base{i}.mp4", last=start, frames=81, seed=42 + i * 17)
             for i in range(n)]
    ctx.engine.wan(clips, 0.25, 0.6)
    ctx.stage("Rifinisco il video (fluidità e dettagli)", 0.6)
    bases = enhance_all(ctx, [c["out"] for c in clips], fps=25, p0=0.6, p1=0.68)
    if os.environ.get("SABV_AVATAR_LOOP", "avanti") == "pingpong":
        looped = M.pingpong_to(bases[0], ctx.p("loop.mp4"), vdur + 0.3)
    else:
        looped = M.loop_to(bases, ctx.p("loop.mp4"), vdur + 0.3)
    ctx.check_cancel()

    ctx.stage("Sincronizzo le labbra con la voce", 0.7)
    synced = ctx.p("lipsync.mp4")
    ctx.engine.lipsync(looped, voice, synced)

    clips = intro_outro(ctx, [synced], background=start)
    intro_len = 3.0 - 0.6 if (j.get("intro") or {}).get("title") else 0.0
    montage = M.concat_xfade(clips, ctx.p("montaggio.mp4"), ctx.fmt) if len(clips) > 1 else synced
    # sottotitoli calcolati sulla voce originale, poi spostati dopo l'eventuale cartello iniziale
    subs = subtitles_for(ctx, voice, offset=intro_len)
    if intro_len:
        delayed = ctx.p("voce_rit.wav")
        M.ffmpeg("-i", voice, "-af", f"adelay={int(intro_len * 1000)}:all=1", delayed)
        voice = delayed
    return deliver(ctx, montage, voice=voice, subs=subs)


# ---------------------------------------------------------------- 2. avatar nella scena
def avatar_scena(ctx: Ctx) -> str:
    j = ctx.job
    avatar = ctx.engine.avatar(j["avatar"])
    photo = ctx.file(avatar["photos"][int(j.get("photo_index", 0)) % len(avatar["photos"])])
    ctx.stage("Inserisco l'avatar nella scena", 0.08)
    import compose
    bg = M.prep_image(ctx.file(j["scene"]), ctx.p("bg.jpg"), ctx.fmt, "crop")
    start = compose.avatar_in_scene(photo, bg, ctx.p("start.jpg"), position=j.get("position", "right"),
                                    height_frac=float(j.get("height", 0.62)))
    voice = prepare_voice(ctx, avatar)
    ctx.check_cancel()
    action = j.get("action", "indica")
    prompt = AZIONI.get(action, AZIONI["indica"]).format(p=person_word(avatar))
    if j.get("prompt"):
        prompt += ". " + j["prompt"]
    prompt = with_real(prompt)
    tgt = target_seconds(ctx)
    if tgt:
        # un'unica inquadratura continua lunga quanto serve (pezzi da 5 s concatenati)
        body = body_budget(ctx, tgt)
        clips = [ai_clip(ctx, start, prompt, "scena0.mp4", seed=42, segments=segments_for(body))]
    else:
        n = max(1, min(4, int(j.get("clips", 1))))
        clips = [ai_clip(ctx, start, prompt, f"scena{i}.mp4", seed=42 + i) for i in range(n)]
    ctx.stage("Genero il video AI", 0.2)
    ctx.engine.wan(clips, 0.2, 0.8)
    parts = enhance_all(ctx, [c["out"] for c in clips], p0=0.8, p1=0.9)
    if tgt:
        parts = [M.fit_duration(parts[0], ctx.p("scena_durata.mp4"), body)]
    parts = intro_outro(ctx, parts, background=bg)
    montage = M.concat_xfade(parts, ctx.p("montaggio.mp4"), ctx.fmt)
    return deliver(ctx, montage, voice=voice, subs=subtitles_for(ctx, voice))


# ---------------------------------------------------------------- 3/6. render -> video, tour di progetto
def render_video(ctx: Ctx) -> str:
    j = ctx.job
    scenes = j.get("scenes") or []
    if not scenes:
        raise RuntimeError("Nessuna immagine caricata.")
    voice = prepare_voice(ctx, ctx.engine.avatar(j["avatar"]) if j.get("avatar") else None)
    ctx.stage("Preparo le immagini", 0.15)
    tgt = target_seconds(ctx)
    per = None
    if tgt:
        # il tempo si divide tra le scene (le dissolvenze tra scene si sovrappongono)
        per = (body_budget(ctx, tgt) + TRANS * (len(scenes) - 1)) / len(scenes)
    clips, captions = [], []
    for i, s in enumerate(scenes):
        img = M.prep_image(ctx.file(s["image"]), ctx.p(f"img{i}.jpg"), ctx.fmt, s.get("fit", ctx.fit))
        prompt = CAMERA.get(s.get("move", "dolly_in"), CAMERA["dolly_in"])
        if s.get("prompt"):
            prompt += ". " + s["prompt"]
        prompt = with_real(prompt)
        clips.append(ai_clip(ctx, img, prompt, f"scena{i}.mp4", seed=100 + i,
                             segments=segments_for(per) if per else 1))
        captions.append(s.get("caption", ""))
    ctx.check_cancel()
    ctx.stage(f"Genero {len(clips)} clip AI", 0.2)
    ctx.engine.wan(clips, 0.2, 0.85)
    parts = []
    w, h = M.FORMATS.get(ctx.fmt, M.FORMATS["9:16"])
    ctx.stage("Rifinisco i clip (fluidità e dettagli)", 0.85)
    smoothed = enhance_all(ctx, [c["out"] for c in clips], p0=0.85, p1=0.92)
    for i, sm in enumerate(smoothed):
        if per:
            sm = M.fit_duration(sm, ctx.p(f"durata{i}.mp4"), max(1.5, per))
        if captions[i]:
            sm = caption_clip(ctx, sm, captions[i], f"cap{i}.mp4", w, h)
        parts.append(sm)
    parts = intro_outro(ctx, parts, background=clips[0]["image"])
    montage = M.concat_xfade(parts, ctx.p("montaggio.mp4"), ctx.fmt)
    return deliver(ctx, montage, voice=voice, subs=subtitles_for(ctx, voice))


def caption_clip(ctx: Ctx, clip: str, text: str, name: str, w: int, h: int) -> str:
    """Didascalia elegante in basso a sinistra (es. 'Living 45 m²')."""
    from PIL import Image, ImageDraw
    norm = M.normalize_clip(clip, ctx.p("n_" + name), w, h, M.FPS, ctx.fit)
    png = ctx.p(name + ".png")
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    size = int(min(w, h) * 0.068)
    f = M.font(M.FONT_SERIF, size)
    x, y = int(w * 0.09), int(h * (0.74 if h > w else 0.78))
    # velatura scura sfumata nella parte bassa per la leggibilità
    band_top = y - int(size * 1.5)
    for yy in range(band_top, h):
        a = int(150 * min(1.0, (yy - band_top) / max(1, size * 2)))
        d.line((0, yy, w, yy), fill=(12, 20, 33, a))
    d.rectangle((x - int(size * 0.45), y + int(size * 0.1), x - int(size * 0.45) + 5, y + int(size * 1.05)),
                fill=M.GOLD + (255,))
    d.text((x, y), text, font=f, fill=M.IVORY + (255,))
    im.save(png)
    out = ctx.p(name)
    M.ffmpeg("-i", norm, "-loop", "1", "-i", png, "-filter_complex",
             "[1:v]format=rgba,fade=t=in:st=0.3:d=0.6:alpha=1[c];[0:v][c]overlay=0:0:shortest=1[v]",
             "-map", "[v]", *M.ENC, out)
    return out


# ---------------------------------------------------------------- 4. prima / dopo
def prima_dopo(ctx: Ctx) -> str:
    j = ctx.job
    before, after = ctx.file(j["before"]), ctx.file(j["after"])
    labels = tuple(j.get("labels") or ("OGGI", "PROGETTO"))
    mode = j.get("mode", "tendina")
    parts = []
    tgt = target_seconds(ctx)
    body = body_budget(ctx, tgt) if tgt else None
    ai_sec = 0.0
    if body and mode == "ai":
        ai_sec = body
    elif body and mode == "entrambi":
        ai_sec = min(SEG, max(3.0, body / 2))
    if mode in ("ai", "entrambi"):
        b = M.prep_image(before, ctx.p("b.jpg"), ctx.fmt, "crop")
        a = M.prep_image(after, ctx.p("a.jpg"), ctx.fmt, "crop")
        clip = ai_clip(ctx, b, with_real(j.get("prompt") or TRASFORMA), "trasforma.mp4", last=a)
        ctx.stage("Genero la trasformazione AI", 0.15)
        ctx.engine.wan([clip], 0.15, 0.8)
        sm = smooth(ctx, clip["out"])
        if ai_sec:
            sm = M.fit_duration(sm, ctx.p("trasforma_durata.mp4"), ai_sec)
        parts.append(sm)
    if mode in ("tendina", "entrambi"):
        ctx.stage("Creo l'effetto tendina", 0.82)
        parts.append(M.before_after_slider(before, after, ctx.p("tendina.mp4"), ctx.fmt,
                                           (max(3.0, body - ai_sec + (TRANS if ai_sec else 0)) if body
                                            else float(j.get("seconds", 7))), labels))
    voice = prepare_voice(ctx, ctx.engine.avatar(j["avatar"]) if j.get("avatar") else None)
    parts = intro_outro(ctx, parts, background=after)
    montage = M.concat_xfade(parts, ctx.p("montaggio.mp4"), ctx.fmt)
    return deliver(ctx, montage, voice=voice, subs=subtitles_for(ctx, voice))


# ---------------------------------------------------------------- 5. timelapse di cantiere
def timelapse(ctx: Ctx) -> str:
    j = ctx.job
    imgs = [ctx.file(p) for p in j.get("images", [])]
    if len(imgs) < 2:
        raise RuntimeError("Servono almeno 2 foto, in ordine cronologico.")
    labels = j.get("labels") or []
    tgt = target_seconds(ctx)
    body = body_budget(ctx, tgt) if tgt else None
    if j.get("mode") == "ai":
        prepped = [M.prep_image(p, ctx.p(f"t{i}.jpg"), ctx.fmt, "crop") for i, p in enumerate(imgs)]
        npass = len(prepped) - 1
        fr = 49
        if body:  # passaggi più lunghi o più corti per stare nella durata (da 2 a 5 s ciascuno)
            fr = int(max(33, min(81, ((body + 0.3 * (npass - 1)) / npass) * 16)))
        clips = [ai_clip(ctx, prepped[i], with_real(TRASFORMA), f"tl{i}.mp4", last=prepped[i + 1], frames=fr, seed=7 + i)
                 for i in range(npass)]
        ctx.stage(f"Genero {len(clips)} passaggi AI", 0.15)
        ctx.engine.wan(clips, 0.15, 0.85)
        parts = enhance_all(ctx, [c["out"] for c in clips], p0=0.85, p1=0.92)
        video = M.concat_xfade(parts, ctx.p("corpo.mp4"), ctx.fmt, trans=0.3)
        if body:
            video = M.fit_duration(video, ctx.p("corpo_durata.mp4"), body)
    else:
        ctx.stage("Creo il timelapse", 0.3)
        per_image = (body - 1.0) / len(imgs) if body else float(j.get("per_image", 2.2))
        video = M.crossfade_sequence(imgs, ctx.p("corpo.mp4"), ctx.fmt, max(1.2, per_image), 1.0, labels)
        if body:
            video = M.fit_duration(video, ctx.p("corpo_durata.mp4"), body)
    voice = prepare_voice(ctx, ctx.engine.avatar(j["avatar"]) if j.get("avatar") else None)
    parts = intro_outro(ctx, [video], background=imgs[-1])
    montage = M.concat_xfade(parts, ctx.p("montaggio.mp4"), ctx.fmt)
    return deliver(ctx, montage, voice=voice, subs=subtitles_for(ctx, voice))


PIPELINES = {
    "avatar_parla": avatar_parla,
    "avatar_scena": avatar_scena,
    "render_video": render_video,
    "tour": render_video,
    "prima_dopo": prima_dopo,
    "timelapse": timelapse,
}


def run(job: dict, engine, workdir: str):
    import pipelines_extra
    fn = PIPELINES.get(job.get("type")) or pipelines_extra.PIPELINES.get(job.get("type"))
    if not fn:
        raise RuntimeError(f"Tipo di video sconosciuto: {job.get('type')}")
    os.makedirs(workdir, exist_ok=True)
    return fn(Ctx(job, engine, workdir))
