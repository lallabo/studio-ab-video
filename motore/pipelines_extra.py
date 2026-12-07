"""Nuove funzioni: studio voce (stile ElevenLabs) e montaggio AI (stile Shorty).

Ogni pipeline restituisce un dizionario:
  {"kind": "video" | "audio" | "testo" | "multi", "main": "nome", "files": {"nome": percorso},
   "library": {"brand/musica/x.mp3": percorso}}   (library = file da aggiungere alla libreria)
"""
from __future__ import annotations

import json
import os
import re
import shutil

import editor as E
import media as M
from pipelines import Ctx, brand, intro_outro

LANGS = {"it": "italiano", "en": "inglese", "fr": "francese", "de": "tedesco", "es": "spagnolo",
         "pt": "portoghese", "nl": "olandese", "ru": "russo", "zh": "cinese", "ar": "arabo", "ja": "giapponese",
         "ko": "coreano", "pl": "polacco", "sv": "svedese", "da": "danese", "no": "norvegese", "fi": "finlandese",
         "el": "greco", "he": "ebraico", "hi": "hindi", "ms": "malese", "sw": "swahili", "tr": "turco"}


def is_video(path: str) -> bool:
    try:
        return any(s.get("codec_type") == "video" and s.get("codec_name") not in ("mjpeg", "png")
                   for s in M.probe(path)["streams"])
    except Exception:  # noqa: BLE001
        return False


def mp3(src: str, dst: str) -> str:
    M.ffmpeg("-i", src, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "44100", "-b:a", "192k", dst)
    return dst


def voice_ref(ctx: Ctx, avatar_id: str | None) -> str | None:
    if not avatar_id:
        return None
    av = ctx.engine.avatar(avatar_id)
    if not av.get("voice"):
        raise RuntimeError(f"L'avatar {av.get('name')} non ha la voce registrata.")
    ref = ctx.p("rif.wav")
    M.ffmpeg("-i", ctx.file(av["voice"]), "-af", "silenceremove=start_periods=1:start_threshold=-45dB,"
             "highpass=f=70,loudnorm", "-ac", "1", "-ar", "24000", "-t", "20", ref)
    return ref


def to_english(ctx: Ctx, text: str, what: str) -> str:
    """Trasforma una descrizione in italiano in un prompt inglese per i modelli audio."""
    if not text.strip():
        return text
    r = ctx.engine.llm([{"id": "p", "max_tokens": 120, "text":
                         f"Rewrite this {what} description as a concise English prompt for an AI audio generator "
                         f"(comma-separated descriptive tags, max 40 words). Reply with the prompt only.\n\n{text}"}])
    out = (r.get("p") or "").strip().strip('"')
    return out or text


# ================================================================= STUDIO VOCE
def voce_testo(ctx: Ctx) -> dict:
    j = ctx.job
    text = (j.get("text") or "").strip()
    if not text:
        raise RuntimeError("Scrivi il testo da leggere.")
    ref = voice_ref(ctx, j.get("avatar"))
    ctx.stage("Genero la voce", 0.2)
    raw = ctx.p("voce.wav")
    ctx.engine.tts([{"text": text, "lang": j.get("lang", "it"), "ref": ref, "out": raw,
                     "exaggeration": float(j.get("expressivity", 0.45)), "cfg_weight": float(j.get("pace", 0.5)),
                     "pause": float(j.get("pause", 0.28))}])
    out = mp3(raw, ctx.p("voce.mp3"))
    return {"kind": "audio", "main": "voce.mp3", "files": {"voce.mp3": out}}


def _split_media(ctx: Ctx, media: str) -> tuple[str, bool]:
    wav = ctx.p("orig.wav")
    M.ffmpeg("-i", media, "-vn", "-ac", "2", "-ar", "44100", wav)
    return wav, is_video(media)


def _mux(video: str, audio: str, dst: str) -> str:
    M.ffmpeg("-i", video, "-i", audio, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
             "-shortest", dst)
    return dst


def cambia_voce(ctx: Ctx) -> dict:
    j = ctx.job
    media = ctx.file(j["media"])
    ref = voice_ref(ctx, j.get("avatar"))
    if not ref:
        raise RuntimeError("Scegli la voce di destinazione (un avatar con la voce registrata).")
    wav, video = _split_media(ctx, media)
    items, voice_in, bg = [], wav, None
    if j.get("keep_background", True):
        voice_in, bg = ctx.p("voce_sep.wav"), ctx.p("fondo.wav")
        items.append({"mode": "separate", "in": wav, "voice_out": voice_in, "bg_out": bg})
    conv = ctx.p("convertita.wav")
    items.append({"mode": "convert", "in": voice_in, "target": ref, "out": conv})
    ctx.stage("Trasformo la voce", 0.2)
    ctx.engine.audio_tools(items)
    mixed = ctx.p("mix.wav")
    if bg:
        M.ffmpeg("-i", conv, "-i", bg, "-filter_complex",
                 "[0:a]aresample=44100,aformat=channel_layouts=stereo[v];[1:a]volume=0.9[b];"
                 "[v][b]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-16[a]", "-map", "[a]", mixed)
    else:
        M.ffmpeg("-i", conv, "-af", "loudnorm=I=-16", "-ar", "44100", mixed)
    if video:
        out = _mux(media, mixed, ctx.p("video.mp4"))
        return {"kind": "video", "main": "video.mp4", "files": {"video.mp4": out, "audio.mp3": mp3(mixed, ctx.p("audio.mp3"))}}
    return {"kind": "audio", "main": "audio.mp3", "files": {"audio.mp3": mp3(mixed, ctx.p("audio.mp3"))}}


def pulisci_audio(ctx: Ctx) -> dict:
    j = ctx.job
    media = ctx.file(j["media"])
    wav, video = _split_media(ctx, media)
    voice, bg = ctx.p("voce.wav"), ctx.p("fondo.wav")
    ctx.stage("Separo la voce dai rumori", 0.2)
    ctx.engine.audio_tools([{"mode": "separate", "in": wav, "voice_out": voice, "bg_out": bg}])
    clean = ctx.p("pulita.wav")
    M.ffmpeg("-i", voice, "-af", "highpass=f=70,lowpass=f=14000,afftdn=nf=-30,loudnorm=I=-16:TP=-1.5", "-ar", "44100", clean)
    files = {"voce_pulita.mp3": mp3(clean, ctx.p("voce_pulita.mp3")), "solo_fondo.mp3": mp3(bg, ctx.p("solo_fondo.mp3"))}
    if video:
        files = {"video.mp4": _mux(media, clean, ctx.p("video.mp4")), **files}
        return {"kind": "video", "main": "video.mp4", "files": files}
    return {"kind": "audio", "main": "voce_pulita.mp3", "files": files}


def trascrizione(ctx: Ctx) -> dict:
    j = ctx.job
    media = ctx.file(j["media"])
    wav = ctx.p("audio.wav")
    M.ffmpeg("-i", media, "-vn", "-ac", "1", "-ar", "16000", wav)
    ctx.stage("Trascrivo", 0.2)
    tr = ctx.engine.whisper_full(wav, j.get("lang", "auto"), "large")
    segs = tr["segments"]
    srt = E.words_to_srt(segs, ctx.p("sottotitoli.srt"))
    vtt = E.srt_to_vtt(srt, ctx.p("sottotitoli.vtt"))
    txt = ctx.p("testo.txt")
    paragraphs, cur = [], []
    for s in segs:  # a capo sulle pause lunghe
        if cur and s["start"] - cur[-1]["end"] > 1.5:
            paragraphs.append(" ".join(x["text"] for x in cur))
            cur = []
        cur.append(s)
    if cur:
        paragraphs.append(" ".join(x["text"] for x in cur))
    open(txt, "w", encoding="utf-8").write("\n\n".join(paragraphs) + "\n")
    files = {"testo.txt": txt, "sottotitoli.srt": srt, "sottotitoli.vtt": vtt}
    if j.get("summary"):
        ctx.stage("Preparo il riassunto", 0.7)
        r = ctx.engine.llm([{"id": "s", "max_tokens": 700, "text":
                             "Scrivi in italiano un riassunto chiaro di questa trascrizione: 5 righe di sintesi e "
                             "poi i punti chiave in elenco puntato.\n\n" + "\n".join(paragraphs)[:12000]}])
        summ = ctx.p("riassunto.txt")
        open(summ, "w", encoding="utf-8").write(r.get("s", ""))
        files["riassunto.txt"] = summ
    return {"kind": "testo", "main": "testo.txt", "files": files, "language": tr.get("language")}


def _sentences(segs: list[dict], max_len: float = 12.0) -> list[dict]:
    out = []
    for s in segs:
        if out and (s["start"] - out[-1]["end"] < 0.35) and (s["end"] - out[-1]["start"] < max_len) \
                and not out[-1]["text"].rstrip().endswith((".", "!", "?")):
            out[-1]["end"] = s["end"]
            out[-1]["text"] += " " + s["text"]
        else:
            out.append(dict(s))
    return out


def translate(ctx: Ctx, sents: list[dict], target: str) -> list[str]:
    lang = LANGS.get(target, target)
    items = [{"i": i, "testo": s["text"], "secondi": round(s["end"] - s["start"], 1)} for i, s in enumerate(sents)]
    reqs = []
    for k in range(0, len(items), 25):  # a blocchi, per non superare la lunghezza del contesto
        reqs.append({"id": f"b{k}", "max_tokens": 2500, "system":
                     "Sei un traduttore professionista per il doppiaggio di video immobiliari.", "text":
                     f"Traduci in {lang} ogni frase. Ogni traduzione deve poter essere letta nello stesso numero di "
                     f"secondi indicato: se serve, accorcia mantenendo il senso. Rispondi SOLO con un array JSON di "
                     f"oggetti {{\"i\": numero, \"t\": \"traduzione\"}}.\n\n"
                     + json.dumps(items[k:k + 25], ensure_ascii=False)})
    res = ctx.engine.llm(reqs)
    out = {}
    for r in reqs:
        data = E.parse_json(res.get(r["id"], "")) or []
        for d in data if isinstance(data, list) else []:
            if isinstance(d, dict) and "i" in d and d.get("t"):
                out[int(d["i"])] = str(d["t"])
    missing = [i for i in range(len(sents)) if i not in out]
    if missing:  # frasi saltate: le traduco una per una
        res2 = ctx.engine.llm([{"id": str(i), "max_tokens": 300, "text":
                                f"Traduci in {lang}. Rispondi solo con la traduzione.\n\n{sents[i]['text']}"}
                               for i in missing])
        for i in missing:
            out[i] = (res2.get(str(i)) or sents[i]["text"]).strip()
    return [out[i] for i in range(len(sents))]


def doppiaggio(ctx: Ctx) -> dict:
    j = ctx.job
    media = ctx.file(j["media"])
    target = j.get("target_lang", "en")
    wav, video = _split_media(ctx, media)
    voice, bg = ctx.p("voce.wav"), ctx.p("fondo.wav")
    ctx.stage("Separo la voce dal sottofondo", 0.08)
    ctx.engine.audio_tools([{"mode": "separate", "in": wav, "voice_out": voice, "bg_out": bg}])
    ctx.stage("Trascrivo l'originale", 0.18)
    tr = ctx.engine.whisper_full(voice, j.get("source_lang", "auto"), "large")
    sents = _sentences(tr["segments"])
    if not sents:
        raise RuntimeError("Nel file non si sente nessuna voce da doppiare.")
    ctx.stage(f"Traduco in {LANGS.get(target, target)}", 0.3)
    texts = translate(ctx, sents, target)
    # voce: quella originale clonata (dai primi 20 s di parlato) o quella di un avatar
    if j.get("avatar"):
        ref = voice_ref(ctx, j["avatar"])
    else:
        ref = ctx.p("rif.wav")
        sel = "+".join(f"between(t,{s['start']:.2f},{s['end']:.2f})" for s in sents[:8])
        M.ffmpeg("-i", voice, "-af", f"aselect='{sel}',asetpts=N/SR/TB,loudnorm", "-ac", "1", "-ar", "24000",
                 "-t", "20", ref)
    ctx.stage("Genero la voce tradotta", 0.45)
    items = [{"text": t, "lang": target, "ref": ref, "out": ctx.p(f"d{i}.wav"), "pause": 0.1}
             for i, t in enumerate(texts)]
    ctx.engine.tts(items)
    placed = []
    for i, s in enumerate(sents):
        nxt = sents[i + 1]["start"] if i + 1 < len(sents) else s["end"] + 2.0
        placed.append((s["start"], E.fit_audio(items[i]["out"], ctx.p(f"f{i}.wav"), nxt - s["start"] - 0.05)))
    total = M.duration(wav)
    dub = E.place_on_timeline(placed, ctx.p("doppiata.wav"), total)
    mixed = ctx.p("mix.wav")
    M.ffmpeg("-i", dub, "-i", bg, "-filter_complex",
             f"[0:a]aresample=44100,aformat=channel_layouts=stereo[v];[1:a]volume={float(j.get('bg_volume', 0.9))}[b];"
             "[v][b]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-16:TP=-1.5[a]", "-map", "[a]", mixed)
    tsegs = [{"start": s["start"], "end": s["end"], "text": texts[i]} for i, s in enumerate(sents)]
    srt = E.words_to_srt(tsegs, ctx.p(f"sottotitoli_{target}.srt"))
    files = {f"audio_{target}.mp3": mp3(mixed, ctx.p(f"audio_{target}.mp3")), f"sottotitoli_{target}.srt": srt}
    if not video:
        return {"kind": "audio", "main": f"audio_{target}.mp3", "files": files}
    out = ctx.p("doppiato.mp4")
    dur = M.duration(mixed)
    base = media
    if dur > M.duration(media) + 0.2:  # la versione tradotta è più lunga: allungo l'ultima immagine
        base = M.extend_last_frame(media, ctx.p("esteso.mp4"), dur)
    if j.get("lipsync"):
        ctx.stage("Sincronizzo le labbra", 0.7)
        try:
            v25 = ctx.p("v25.mp4")
            M.ffmpeg("-i", base, "-an", "-vf", "fps=25", *M.ENC, v25)
            ls = ctx.p("lipsync.mp4")
            ctx.engine.lipsync(v25, dub, ls)
            base = ls
        except Exception as e:  # noqa: BLE001
            print(f"[doppiaggio] labbra non sincronizzate ({e}); consegno il video senza", flush=True)
    if j.get("subtitles"):
        w, h = M.video_size(base)
        ass = M.write_ass([M.Seg(s["start"], s["end"], s["text"]) for s in tsegs], ctx.p("sub.ass"), w, h)
        subbed = ctx.p("sub.mp4")
        esc = ass.replace(":", "\\:")
        M.ffmpeg("-i", base, "-an", "-vf", f"subtitles='{esc}':fontsdir='{M.FONT_DIR}'", *M.ENC, subbed)
        base = subbed
    M.ffmpeg("-i", base, "-i", mixed, "-map", "0:v", "-map", "1:a", *M.ENC, "-c:a", "aac", "-b:a", "192k",
             "-t", f"{dur:.3f}", out)
    return {"kind": "video", "main": "doppiato.mp4", "files": {"doppiato.mp4": out, **files}}


def effetti_sonori(ctx: Ctx) -> dict:
    j = ctx.job
    desc = (j.get("prompt") or "").strip()
    if not desc:
        raise RuntimeError("Descrivi il suono che vuoi.")
    ctx.stage("Preparo la descrizione", 0.08)
    prompt = to_english(ctx, desc, "sound effect / ambience") if j.get("translate", True) else desc
    n = max(1, min(3, int(j.get("variants", 2))))
    items = [{"prompt": prompt, "seconds": float(j.get("seconds", 10)), "out": ctx.p(f"sfx{i}.wav"), "seed": 11 + i}
             for i in range(n)]
    ctx.stage("Genero gli effetti", 0.25)
    ctx.engine.sfx(items)
    files = {f"effetto_{i + 1}.mp3": mp3(it["out"], ctx.p(f"effetto_{i + 1}.mp3")) for i, it in enumerate(items)}
    if j.get("video"):
        vid = ctx.file(j["video"])
        out = ctx.p("video_con_effetto.mp4")
        vol = float(j.get("sfx_volume", 0.8))
        if M.has_audio(vid):
            fc = f"[1:a]volume={vol},apad[s];[0:a][s]amix=inputs=2:duration=first:normalize=0[a]"
        else:
            fc = f"[1:a]volume={vol},apad[a]"
        M.ffmpeg("-i", vid, "-i", items[0]["out"], "-filter_complex", fc, "-map", "0:v", "-map", "[a]",
                 "-c:v", "copy", "-c:a", "aac", "-shortest", out)
        files = {"video_con_effetto.mp4": out, **files}
        return {"kind": "video", "main": "video_con_effetto.mp4", "files": files, "prompt": prompt}
    return {"kind": "audio", "main": "effetto_1.mp3", "files": files, "prompt": prompt}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "brano"


def musica(ctx: Ctx) -> dict:
    j = ctx.job
    desc = (j.get("description") or "").strip()
    if not desc:
        raise RuntimeError("Descrivi la musica che vuoi.")
    ctx.stage("Preparo la descrizione", 0.08)
    caption = to_english(ctx, desc, "music") if j.get("translate", True) else desc
    lyrics = (j.get("lyrics") or "").strip()
    ctx.stage("Compongo la musica", 0.25)
    paths = ctx.engine.music([{"caption": caption, "lyrics": lyrics, "instrumental": not lyrics,
                               "seconds": float(j.get("seconds", 60)), "language": j.get("lang", "it"),
                               "variants": max(1, min(3, int(j.get("variants", 2)))), "out_dir": ctx.p("musica")}])
    files, library = {}, {}
    name = slug(j.get("name") or desc)
    for i, p in enumerate(paths):
        f = mp3(p, ctx.p(f"brano_{i + 1}.mp3"))
        files[f"brano_{i + 1}.mp3"] = f
        if j.get("library", True):
            library[f"brand/musica/{name}-{ctx.job['id'][-4:]}-{i + 1}.mp3"] = f
    return {"kind": "audio", "main": "brano_1.mp3", "files": files, "library": library, "prompt": caption}


# ================================================================= MONTAGGIO AI (stile Shorty)
def analyse_clips(ctx: Ctx, clips: list[str], p0: float, p1: float) -> tuple[list[E.Shot], dict]:
    """Inquadrature di tutte le clip, con parlato (trascrizione) e descrizione visiva."""
    shots: list[E.Shot] = []
    words_by_clip: dict[str, list] = {}
    for ci, clip in enumerate(clips):
        ctx.stage(f"Analizzo la clip {ci + 1} di {len(clips)}", p0 + (p1 - p0) * 0.3 * ci / max(1, len(clips)))
        words, segs = [], []
        if M.has_audio(clip):
            wav = ctx.p(f"c{ci}.wav")
            M.ffmpeg("-i", clip, "-vn", "-ac", "1", "-ar", "16000", wav)
            try:
                tr = ctx.engine.whisper_full(wav, ctx.job.get("lang", "auto"), "small")
                words, segs = tr["words"], tr["segments"]
            except Exception as e:  # noqa: BLE001
                print(f"[montaggio] trascrizione clip {ci}: {e}", flush=True)
        words_by_clip[clip] = words
        if len(words) > 6:  # clip parlata: le inquadrature seguono le frasi
            for s in _sentences(segs, 14.0):
                shots.append(E.Shot(f"c{ci}s{len(shots)}", clip, max(0, s["start"] - 0.15), s["end"] + 0.2,
                                    speech=s["text"]))
        else:
            shots += E.shots_of(clip, f"c{ci}")
    # descrizione visiva (al massimo 40 inquadrature)
    pick = shots if len(shots) <= 40 else [shots[int(i * len(shots) / 40)] for i in range(40)]
    reqs = []
    for s in pick:
        kf = E.keyframe(s.clip, s.start + s.dur / 2, ctx.p(f"kf_{s.id}.jpg"))
        reqs.append({"id": s.id, "images": [kf], "max_tokens": 80, "text":
                     "Descrivi questa inquadratura in massimo 14 parole e dai un voto di qualità visiva da 1 a 10 "
                     "(nitidezza, luce, composizione). Formato: descrizione | voto"})
    ctx.stage("Guardo le inquadrature", p0 + (p1 - p0) * 0.5)
    res = ctx.engine.llm(reqs)
    for s in pick:
        txt = res.get(s.id, "")
        m = re.search(r"\|\s*(\d+(?:[\.,]\d)?)", txt)
        s.desc = txt.split("|")[0].strip()
        s.quality = float(m.group(1).replace(",", ".")) if m else 5.0
    return shots, words_by_clip


def reference_style(ctx: Ctx, ref: str | None) -> str:
    if not ref:
        return ""
    pc = E.pacing(ref)
    d = pc["duration"]
    frames = [E.keyframe(ref, d * k / 5, ctx.p(f"ref{k}.jpg")) for k in range(1, 5)]
    r = ctx.engine.llm([{"id": "r", "images": frames, "max_tokens": 200, "text":
                         "Questi sono 4 fotogrammi di un video di riferimento. Descrivi in italiano, in 3 righe, lo "
                         "stile di montaggio: ritmo, testi a schermo, colori e atmosfera."}])
    return (f"Video di riferimento: durata {d}s, {pc['shots']} inquadrature, durata media {pc['avg_shot']}s, "
            f"formato {pc['aspect']}. Stile: {r.get('r', '')}")


STYLES = {  # stili predefiniti (come i riferimenti già pronti di Shorty)
    "dinamico": {"avg": 1.4, "transitions": "netti", "look": "luminoso", "captions": "dinamici",
                 "hint": "ritmo serrato, inquadrature brevi (circa 1–1,5 s), energia da reel"},
    "lusso": {"avg": 3.5, "transitions": "dissolvenze", "look": "lusso", "captions": "classici",
              "hint": "ritmo lento ed elegante, inquadrature lunghe (3–4 s), atmosfera esclusiva"},
    "cinematico": {"avg": 2.8, "transitions": "dissolvenze", "look": "cinematico", "captions": "classici",
                   "hint": "racconto cinematografico, movimenti fluidi, apertura d'atmosfera"},
    "naturale": {"avg": 2.2, "transitions": "netti", "look": "naturale", "captions": "dinamici",
                 "hint": "montaggio pulito e naturale"},
}

PLAN_FORMAT = (
    'Rispondi SOLO con JSON:\n'
    '{"titolo": "frase di aggancio per i primi secondi, max 6 parole", '
    '"titoli_alternativi": ["altre 2 frasi di aggancio diverse"], '
    '"sequenza": [{"id": "...", "da": 0.0, "a": 3.5}], '
    '"musica": "descrizione in inglese della musica adatta", '
    '"look": "naturale|caldo|freddo|cinematico|luminoso|lusso", "transizioni": "netti|dissolvenze"}\n'
    '"da" e "a" sono secondi dall\'inizio dell\'inquadratura (facoltativi).')


def inventory(shots: list[E.Shot]) -> str:
    return "\n".join(f"{s.id} | {s.dur:.1f}s | {s.desc or '-'} | qualità {s.quality:.0f}"
                     + (f" | parlato: \"{s.speech[:160]}\"" if s.speech else "") for s in shots)


def plan_edit(ctx: Ctx, shots: list[E.Shot], brief: str, style: str, target: float,
              previous: dict | None = None, revision: str = "") -> dict:
    if previous is not None:  # revisione a istruzioni di un montaggio già fatto
        prompt = (f"Sei un montatore esperto. Questo è il montaggio attuale (JSON):\n{json.dumps(previous, ensure_ascii=False)}\n\n"
                  f"Inquadrature disponibili (id | durata | contenuto | qualità | parlato):\n{inventory(shots)}\n\n"
                  f"Il cliente chiede queste modifiche: {revision}\n"
                  f"Applica le modifiche cambiando il meno possibile il resto. Durata obiettivo circa {target:.0f} s. "
                  + PLAN_FORMAT)
    else:
        prompt = (f"Sei un montatore esperto di video immobiliari per social. Durata obiettivo: circa {target:.0f} secondi.\n"
                  f"Richiesta del cliente: {brief or 'video promozionale elegante e coinvolgente'}\n{style}\n\n"
                  f"Inquadrature disponibili (id | durata | contenuto | qualità | parlato):\n{inventory(shots)}\n\n"
                  "Scegli e ordina le inquadrature migliori. Le frasi parlate vanno tenute intere e in un ordine che "
                  "abbia senso. Scarta quelle mosse o di scarsa qualità. " + PLAN_FORMAT)
    r = ctx.engine.llm([{"id": "plan", "max_tokens": 1600, "text": prompt}])
    plan = E.parse_json(r.get("plan", "")) or {}
    return plan if isinstance(plan, dict) else {}


def fallback_plan(shots: list[E.Shot], target: float) -> dict:
    ranked = sorted(shots, key=lambda s: (-(s.speech != ""), -s.quality))
    chosen, tot = [], 0.0
    for s in ranked:
        if tot >= target:
            break
        chosen.append(s)
        tot += min(s.dur, 15 if s.speech else 4)
    order = {s.id: i for i, s in enumerate(shots)}
    chosen.sort(key=lambda s: order[s.id])
    return {"sequenza": [{"id": s.id} for s in chosen]}


def listing_lines(lst: dict) -> list[str]:
    """Righe informative di un annuncio immobiliare (sovrimpressioni)."""
    out = []
    a = " · ".join(x for x in [f"{lst['mq']} m²" if lst.get("mq") else "", f"{lst['locali']} locali" if lst.get("locali") else "",
                               f"{lst['bagni']} bagni" if lst.get("bagni") else ""] if x)
    if a:
        out.append(a)
    if lst.get("classe"):
        out.append(f"Classe energetica {lst['classe']}")
    for x in (lst.get("extra") or "").split("\n"):
        if x.strip():
            out.append(x.strip())
    if lst.get("prezzo"):
        out.append(str(lst["prezzo"]))
    return out


def save_project(ctx: Ctx, shots: list[E.Shot], words: dict, plan: dict, repo_of: dict) -> str:
    """Salva inquadrature e piano: servono alle revisioni senza rifare l'analisi."""
    data = {"plan": plan,
            "shots": [{"id": s.id, "clip": repo_of.get(s.clip, s.clip), "start": s.start, "end": s.end, "kind": s.kind,
                       "desc": s.desc, "quality": s.quality, "speech": s.speech} for s in shots],
            "words": {repo_of.get(k, k): v for k, v in words.items()}}
    path = ctx.p("progetto.json")
    json.dump(data, open(path, "w"), ensure_ascii=False)
    return path


def load_project(ctx: Ctx, prev_id: str):
    data = ctx.engine.hub.read_json(f"outputs/{prev_id}/progetto.json", fresh=True) if hasattr(ctx.engine, "hub") \
        else ctx.engine.read_project(prev_id)
    if not data:
        raise RuntimeError("Non trovo il montaggio da modificare (forse è stato eliminato).")
    local = {}
    shots = []
    for x in data["shots"]:
        if x["clip"] not in local:
            local[x["clip"]] = ctx.file(x["clip"])
        shots.append(E.Shot(x["id"], local[x["clip"]], x["start"], x["end"], x.get("kind", "video"), x.get("desc", ""),
                            x.get("quality", 5), x.get("speech", "")))
    words = {local.get(k, k): v for k, v in data.get("words", {}).items()}
    return shots, words, data.get("plan", {}), {v: k for k, v in local.items()}


def render_edit(ctx: Ctx, shots: list[E.Shot], words: dict, plan: dict, fmt: str, *, hook: str,
                info: list[str], music: str | None, tag: str, swap_open: bool = False) -> str:
    """Dal piano al video finito in un formato (taglio, inquadratura, colore, sottotitoli, musica)."""
    j = ctx.job
    W, H = M.FORMATS.get(fmt, M.FORMATS["9:16"])
    target = float(j.get("seconds", 30))
    by_id = {s.id: s for s in shots}
    seq = [x for x in plan.get("sequenza", []) if isinstance(x, dict) and x.get("id") in by_id]
    items = []
    for x in seq:
        s = by_id[x["id"]]
        a = s.start + max(0.0, float(x.get("da") or 0))
        b = s.start + float(x.get("a") or s.dur)
        items.append([s, a, min(s.end, max(a + 1.0, b))])
    if swap_open and len(items) > 2:  # variante: apertura con un'altra inquadratura
        k = next((i for i in range(1, len(items)) if not items[i][0].speech), None)
        if k:
            items[0], items[k] = items[k], items[0]
    total = sum(b - a for _, a, b in items)
    if total > target * 1.2:
        k = target / total
        for it in items:
            if not it[0].speech:  # le frasi parlate non si tagliano
                it[2] = it[1] + max(1.0, (it[2] - it[1]) * k)
    look = j.get("look") or plan.get("look") or "naturale"
    trans = 0.35 if str(j.get("_transitions") or plan.get("transizioni", "netti")).startswith("dissolv") else 0.0
    pieces, all_words, t = [], [], 0.0
    sil_cache: dict[str, list] = {}
    for n, (s, a, b) in enumerate(items):
        segs = [(a, b)]
        if s.kind != "foto" and j.get("remove_silences", True) and s.speech:
            sil_cache.setdefault(s.clip, E.silences(s.clip))
            segs = E.keep_ranges(a, b, sil_cache[s.clip], words.get(s.clip)) or [(a, b)]
        center = E.face_center(s.clip, a, b) if s.kind != "foto" else None
        for k, (x, y) in enumerate(segs):
            out = ctx.p(f"{tag}_p{n}_{k}.mp4")
            E.render_piece(s.clip, x, y, out, W, H, center=center, look=look, is_photo=s.kind == "foto")
            pieces.append(out)
            if s.kind != "foto":
                all_words += E.remap_words(words.get(s.clip, []), [(x, y)], [t])
            t += M.duration(out) - trans
    montage = E.concat_av(pieces, ctx.p(f"{tag}_montaggio.mp4"), trans)
    dur = M.duration(montage)
    overlays = [{"start": 0.2, "end": min(3.2, dur), "text": hook}] if hook else []
    if info:  # dati dell'annuncio distribuiti lungo il video
        span = max(1.0, (dur - 3.5) / len(info))
        for i, line in enumerate(info):
            st = 3.4 + i * span
            overlays.append({"start": st, "end": min(dur - 0.2, st + min(3.0, span - 0.2)), "text": line, "info": True})
    intro = j.get("intro") or {}
    outro = (j.get("brand") or {}).get("outro")
    shift = 0.0
    if intro.get("title") or outro:
        parts = []
        main_fmt, ctx.fmt = ctx.fmt, fmt  # cartelli disegnati nel formato di questa versione
        try:
            cards = intro_outro(ctx, [montage])
        finally:
            ctx.fmt = main_fmt
        for p in cards:
            if not M.has_audio(p):
                q = p.replace(".mp4", f"_{tag}_a.mp4")
                M.ffmpeg("-i", p, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-map", "0:v", "-map", "1:a",
                         "-c:v", "copy", "-c:a", "aac", "-shortest", q)
                p = q
            parts.append(p)
        if intro.get("title"):
            shift = M.duration(parts[0])
        montage = E.concat_av(parts, ctx.p(f"{tag}_completo.mp4"), 0.0)
    all_words = [{**w, "start": w["start"] + shift, "end": w["end"] + shift} for w in all_words]
    overlays = [{**o, "start": o["start"] + shift, "end": o["end"] + shift} for o in overlays]
    mode = j.get("captions", "dinamici")
    subs = None
    if mode == "dinamici" and (all_words or overlays):
        subs = E.write_dynamic_ass(all_words, ctx.p(f"{tag}.ass"), W, H, overlays=overlays)
    elif mode == "classici" and all_words:
        subs = M.write_ass(M.segments_from_words(all_words), ctx.p(f"{tag}.ass"), W, H)
        if overlays:
            subs = E.append_overlays(subs, overlays, W, H)
    elif overlays:
        subs = E.overlays_ass(overlays, ctx.p(f"{tag}.ass"), W, H)
    orig = E.extract_audio(montage, ctx.p(f"{tag}_audio.wav"))
    b, logo = brand(ctx)
    final = ctx.p(f"{tag}_finale.mp4")
    M.finalize(montage, final, fmt, fit="crop", logo=logo if b.get("watermark", True) else None,
               logo_pos=b.get("logo_pos", "tr"), subs=subs, voice=orig, music=music,
               music_vol=float(j.get("music_volume", 0.18)))
    return final


def montaggio_ai(ctx: Ctx) -> dict:
    j = ctx.job
    style = STYLES.get(j.get("style") or "", None)
    if style:  # lo stile predefinito riempie le scelte lasciate all'AI
        j.setdefault("captions", style["captions"])
        if not j.get("look"):
            j["look"] = style["look"]
    tr = j.get("transitions", "auto")
    j["_transitions"] = (style or {}).get("transitions") if tr == "auto" and style else (None if tr == "auto" else tr)
    target = float(j.get("seconds", 30))
    lst = j.get("listing") or {}
    brief = j.get("brief", "")
    if lst:
        brief = (f"Annuncio immobiliare: {lst.get('titolo', '')} {lst.get('zona', '')}. Mostra prima l'esterno o la vista "
                 f"migliore, poi gli ambienti principali, chiudi con il dettaglio più bello. {brief}")
    if j.get("revise_of"):
        ctx.stage("Riapro il montaggio da modificare", 0.05)
        shots, words, prev_plan, repo_of = load_project(ctx, j["revise_of"])
        ctx.stage("Applico le modifiche richieste", 0.35)
        plan = plan_edit(ctx, shots, brief, "", target, previous=prev_plan, revision=j.get("revision", ""))
        if not plan.get("sequenza"):
            plan = prev_plan
    else:
        clips = [ctx.file(p) for p in j.get("clips", [])]
        photos = [ctx.file(p) for p in j.get("photos", [])]
        if not clips and not photos:
            raise RuntimeError("Carica almeno una clip o una foto.")
        repo_of = {ctx.file(p): p for p in j.get("clips", []) + j.get("photos", [])}
        shots, words = analyse_clips(ctx, clips, 0.05, 0.45) if clips else ([], {})
        for pi, ph in enumerate(photos):
            shots.append(E.Shot(f"f{pi}", ph, 0, float((style or {}).get("avg", 2.5)) + 0.5, kind="foto",
                                desc="foto o render", quality=7))
        ref_txt = reference_style(ctx, ctx.file(j["reference"]) if j.get("reference") else None)
        if style:
            ref_txt += f"\nStile richiesto: {style['hint']}."
        ctx.stage("Decido il montaggio", 0.5)
        plan = plan_edit(ctx, shots, brief, ref_txt, target)
    by_id = {s.id: s for s in shots}
    if not [x for x in plan.get("sequenza", []) if isinstance(x, dict) and x.get("id") in by_id]:
        plan = {**plan, **fallback_plan(shots, target)}
    # musica: libreria, file, presa dal riferimento (solo voci tolte) o composta apposta
    music = None
    mv = j.get("music")
    if mv == "riferimento" and j.get("reference") and not M.has_audio(ctx.file(j["reference"])):
        print("[montaggio] il video di riferimento non ha audio: niente musica", flush=True)
    elif mv == "riferimento" and j.get("reference"):
        ctx.stage("Prendo la musica dal video di riferimento", 0.55)
        ref_wav = ctx.p("ref.wav")
        M.ffmpeg("-i", ctx.file(j["reference"]), "-vn", "-ac", "2", "-ar", "44100", ref_wav)
        try:
            ctx.engine.audio_tools([{"mode": "separate", "in": ref_wav, "voice_out": ctx.p("ref_v.wav"),
                                     "bg_out": ctx.p("ref_m.wav")}])
            music = ctx.p("ref_m.wav")
        except Exception as e:  # noqa: BLE001
            print(f"[montaggio] separazione non riuscita ({e}): uso l'audio intero", flush=True)
            music = ref_wav
    elif mv == "auto":
        ctx.stage("Compongo la musica", 0.55)
        try:
            ps = ctx.engine.music([{"caption": plan.get("musica") or "elegant modern background music, warm piano "
                                    "and soft strings", "instrumental": True, "seconds": target + 12, "variants": 1,
                                    "out_dir": ctx.p("mus")}])
            music = ps[0] if ps else None
        except Exception as e:  # noqa: BLE001
            print(f"[montaggio] musica non generata: {e}", flush=True)
    elif mv:
        music = ctx.file(mv)
    # aggancio e varianti
    hooks = []
    if j.get("hook_title", True):
        main_hook = (j.get("hook") or "").strip() or (f"{lst.get('titolo', '')}".strip() if lst else "") \
            or str(plan.get("titolo") or "").strip()
        hooks = [main_hook] + [str(x).strip() for x in (plan.get("titoli_alternativi") or []) if str(x).strip()]
    n_var = max(1, min(3, int(j.get("variants", 1))))
    formats = [ctx.fmt] + [f for f in (j.get("extra_formats") or []) if f != ctx.fmt and f in M.FORMATS]
    info = listing_lines(lst) if lst else []
    files = {}
    total_jobs = n_var * len(formats)
    done = 0
    for v in range(n_var):
        hook = hooks[v % len(hooks)] if hooks else ""
        for f in formats:
            ctx.stage(f"Monto la versione {done + 1} di {total_jobs}", 0.6 + 0.33 * done / total_jobs)
            tag = f"v{v + 1}_{f.replace(':', 'x')}"
            out = render_edit(ctx, shots, words, plan, f, hook=hook, info=info, music=music, tag=tag,
                              swap_open=v > 0)
            name = "video.mp4" if total_jobs == 1 else f"versione{v + 1}_{f.replace(':', 'x')}.mp4"
            files[name] = out
            done += 1
    files["progetto.json"] = save_project(ctx, shots, words, plan, repo_of)
    main = next(iter(files))
    return {"kind": "video" if total_jobs == 1 else "multi", "main": main, "files": files}


def taglia_pause(ctx: Ctx) -> dict:
    """Video parlato: toglie silenzi ed esitazioni, inquadra sul volto e aggiunge i sottotitoli."""
    j = ctx.job
    src = ctx.file(j["video"])
    fmt = ctx.fmt if j.get("format") else "orig"
    if fmt == "orig":
        w0, h0 = M.video_size(src)
        W, H = M.even(w0), M.even(h0)
    else:
        W, H = M.FORMATS[fmt]
    wav = ctx.p("audio.wav")
    M.ffmpeg("-i", src, "-vn", "-ac", "1", "-ar", "16000", wav)
    ctx.stage("Trascrivo", 0.15)
    tr = ctx.engine.whisper_full(wav, j.get("lang", "auto"), "small")
    words = tr["words"]
    d = M.duration(src)
    ctx.stage("Tolgo pause ed esitazioni", 0.4)
    rngs = E.keep_ranges(0.0, d, E.silences(src, min_sil=float(j.get("min_pause", 0.5))),
                         words if j.get("fillers", True) else None) or [(0.0, d)]
    center = E.face_center(src, 0, d, samples=9) if fmt != "orig" else None
    pieces, offs, t = [], [], 0.0
    for i, (x, y) in enumerate(rngs):
        pc = E.render_piece(src, x, y, ctx.p(f"p{i}.mp4"), W, H, center=center, look=j.get("look", ""))
        pieces.append(pc)
        offs.append(t)
        t += M.duration(pc)
    cut = E.concat_av(pieces, ctx.p("tagliato.mp4"), 0.0)
    ws = E.remap_words(words, rngs, offs)
    subs = None
    if j.get("captions", "dinamici") == "dinamici" and ws:
        subs = E.write_dynamic_ass(ws, ctx.p("sub.ass"), W, H)
    elif j.get("captions") == "classici" and ws:
        subs = M.write_ass(M.segments_from_words(ws), ctx.p("sub.ass"), W, H)
    b, logo = brand(ctx)
    final = ctx.p("finale.mp4")
    if fmt == "orig":
        M.FORMATS["orig"] = (W, H)
    M.finalize(cut, final, fmt, logo=logo, logo_pos=b.get("logo_pos", "tr"), subs=subs,
               voice=E.extract_audio(cut, ctx.p("a.wav")), music=ctx.file(j["music"]) if j.get("music") else None,
               music_vol=float(j.get("music_volume", 0.12)))
    saved = d - M.duration(cut)
    return {"kind": "video", "main": "video.mp4", "files": {"video.mp4": final},
            "prompt": f"Tolti {saved:.0f} secondi di pause ed esitazioni su {d:.0f}."}


def shorts(ctx: Ctx) -> dict:
    j = ctx.job
    fmt = ctx.fmt
    W, H = M.FORMATS.get(fmt, M.FORMATS["9:16"])
    src = ctx.file(j["video"])
    n = max(1, min(5, int(j.get("count", 3))))
    length = float(j.get("seconds", 45))
    wav = ctx.p("audio.wav")
    M.ffmpeg("-i", src, "-vn", "-ac", "1", "-ar", "16000", wav)
    ctx.stage("Trascrivo il video", 0.08)
    tr = ctx.engine.whisper_full(wav, j.get("lang", "auto"), "large")
    segs, words = tr["segments"], tr["words"]
    if not segs:
        raise RuntimeError("Nel video non c'è parlato da cui scegliere i momenti.")
    listing = "\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in segs)[:24000]
    ctx.stage("Scelgo i momenti migliori", 0.25)
    r = ctx.engine.llm([{"id": "m", "max_tokens": 900, "text":
                         f"Da questa trascrizione con tempi in secondi scegli i {n} momenti migliori per dei reel di "
                         f"circa {length:.0f} secondi ciascuno: devono avere senso da soli, iniziare con una frase che "
                         f"aggancia e finire a fine frase. {j.get('brief', '')}\nRispondi SOLO con JSON: "
                         '[{"inizio": 12.3, "fine": 55.0, "titolo": "titolo di aggancio max 6 parole"}]\n\n' + listing}])
    picks = E.parse_json(r.get("m", "")) or []
    moments = []
    for p in picks if isinstance(picks, list) else []:
        try:
            a, b = float(p["inizio"]), float(p["fine"])
            if b - a >= 8:
                moments.append((a, b, str(p.get("titolo", ""))))
        except (KeyError, TypeError, ValueError):
            continue
    if not moments:  # ripiego: finestre regolari allineate alle frasi
        total = segs[-1]["end"]
        for k in range(n):
            a0 = total * k / n
            a = min(segs, key=lambda s: abs(s["start"] - a0))["start"]
            b = max([s["end"] for s in segs if s["end"] <= a + length] or [a + length])
            moments.append((a, b, ""))
    moments = moments[:n]
    files = {}
    for k, (a, b, title) in enumerate(moments):
        ctx.stage(f"Creo lo short {k + 1} di {len(moments)}", 0.35 + 0.55 * k / len(moments))
        rngs = E.keep_ranges(a, b, E.silences(src), words) if j.get("remove_silences", True) else [(a, b)]
        rngs = rngs or [(a, b)]
        center = E.face_center(src, a, b, samples=7)
        pieces, offs, t = [], [], 0.0
        for i, (x, y) in enumerate(rngs):
            pc = E.render_piece(src, x, y, ctx.p(f"s{k}_{i}.mp4"), W, H, center=center, look=j.get("look", ""))
            pieces.append(pc)
            offs.append(t)
            t += M.duration(pc)
        cut = E.concat_av(pieces, ctx.p(f"short{k}.mp4"), 0.0)
        ws = E.remap_words(words, rngs, offs)
        ov = [{"start": 0.15, "end": min(3.0, t), "text": title}] if title and j.get("hook_title", True) else []
        subs = E.write_dynamic_ass(ws, ctx.p(f"sub{k}.ass"), W, H, overlays=ov) if j.get("captions", "dinamici") == "dinamici" \
            else (M.write_ass(M.segments_from_words(ws), ctx.p(f"sub{k}.ass"), W, H) if ws else None)
        b_, logo = brand(ctx)
        out = ctx.p(f"short_{k + 1}.mp4")
        M.finalize(cut, out, fmt, logo=logo, logo_pos=b_.get("logo_pos", "tr"), subs=subs,
                   voice=E.extract_audio(cut, ctx.p(f"a{k}.wav")),
                   music=ctx.file(j["music"]) if j.get("music") else None, music_vol=0.12)
        files[f"short_{k + 1}.mp4"] = out
    return {"kind": "multi", "main": "short_1.mp4", "files": files}


PIPELINES = {
    "voce_testo": voce_testo, "cambia_voce": cambia_voce, "pulisci_audio": pulisci_audio,
    "trascrizione": trascrizione, "doppiaggio": doppiaggio, "effetti_sonori": effetti_sonori, "musica": musica,
    "montaggio_ai": montaggio_ai, "shorts": shorts, "taglia_pause": taglia_pause,
}
