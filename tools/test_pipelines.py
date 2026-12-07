"""Prova di tutte le pipeline senza GPU: i modelli AI sono sostituiti da simulazioni.

Verifica orchestrazione, montaggio, formati, sottotitoli, logo, musica.
Uso: python tools/test_pipelines.py <cartella con prima.jpg dopo.jpg terzo.jpg logo.png>
"""
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "motore"))
import media as M  # noqa: E402
import pipelines  # noqa: E402

ASSETS = sys.argv[1] if len(sys.argv) > 1 else "/tmp/t"
OUT = "/tmp/pipetest"


class FakeEngine:
    def __init__(self):
        self.calls = []

    def fetch(self, path):
        return os.path.join(ASSETS, os.path.basename(path))

    def avatar(self, aid):
        return {"id": aid, "genere": "donna", "photos": ["avatars/a1/persona.jpg"], "voice": "avatars/a1/voce.wav"}

    def report(self, jid, msg, p, force=False):
        print(f"   {int(p * 100):3d}% {msg}")

    def check_cancel(self, jid):
        pass

    def wan(self, clips, p0=0.2, p1=0.85):
        self.calls.append(("wan", len(clips)))
        for c in clips:
            # simula 5 s a 16 fps partendo dall'immagine
            tmp = c["out"] + ".tmp.mp4"
            M.still_clip(c["image"], tmp, "9:16" if M.load_rgb(c["image"]).height > M.load_rgb(c["image"]).width
                         else "16:9", (c.get("frames", 81) - 1) / 16 * int(c.get("segments", 1)))
            M.ffmpeg("-i", tmp, "-vf", "scale=480:-2,fps=16", *M.ENC, c["out"])

    def enhance(self, items, p0=None, p1=None):
        self.calls.append(("enhance", len(items)))
        for it in items:
            M.ffmpeg("-i", it["src"], "-vf", f"scale=iw*2:ih*2:flags=lanczos,fps={it['fps']}", *M.ENC, it["dst"])

    def tts(self, items):
        self.calls.append(("tts", len(items)))
        for it in items:
            n = max(3, len(it["text"]) // 14)
            M.ffmpeg("-f", "lavfi", "-i", f"sine=f=180:d={n}", "-ar", "24000", it["out"])

    def whisper(self, audio, lang):
        raise RuntimeError("niente whisper nel test")

    def lipsync(self, video, audio, out):
        self.calls.append(("lipsync", 1))
        M.ffmpeg("-i", video, "-i", audio, "-map", "0:v", "-map", "1:a", "-shortest", *M.ENC, "-c:a", "aac", out)


BRAND = {"logo": "brand/logo.png", "logo_pos": "tr", "outro": True,
         "contacts": ["Studio AB · info@studioabadvisory.it", "www.studioabadvisory.it · 351 398 5413"]}
TEXT = "Benvenuti a Residenze a Corte. Un progetto esclusivo nel cuore di Porta Romana, con giardini privati."
JOBS = [
    {"type": "avatar_parla", "format": "9:16", "avatar": "a1", "background": "render", "render": "x/dopo.jpg",
     "voice": {"mode": "tts", "text": TEXT, "lang": "it"}, "subtitles": True, "brand": BRAND,
     "intro": {"title": "Residenze a Corte", "subtitle": "Milano · Porta Romana"}, "music": "x/music.mp3"},
    {"type": "avatar_scena", "format": "16:9", "avatar": "a1", "scene": "x/dopo.jpg", "action": "indica",
     "voice": {"mode": "audio", "audio": "x/voice.wav", "lang": "it"}, "subtitles": False, "brand": BRAND},
    {"type": "render_video", "format": "9:16", "scenes": [
        {"image": "x/dopo.jpg", "move": "drone_avanti", "caption": "Facciata principale"},
        {"image": "x/terzo.jpg", "move": "giorno_notte", "caption": "Al tramonto"}],
     "brand": BRAND, "music": "x/music.mp3", "intro": {"title": "Le Falde", "subtitle": "Nuove residenze"}},
    {"type": "prima_dopo", "format": "1:1", "before": "x/prima.jpg", "after": "x/dopo.jpg", "mode": "entrambi",
     "brand": {"logo": "brand/logo.png"}},
    {"type": "timelapse", "format": "16:9", "images": ["x/prima.jpg", "x/terzo.jpg", "x/dopo.jpg"],
     "labels": ["Gennaio", "Aprile", "Settembre"], "mode": "classico", "brand": BRAND},
    {"type": "timelapse", "format": "9:16", "images": ["x/prima.jpg", "x/dopo.jpg"], "mode": "ai"},
    # durata scelta dall'utente (5–30 s) nei quattro formati HD
    {"type": "render_video", "format": "16:9", "duration": 30, "scenes": [
        {"image": "x/dopo.jpg", "move": "drone_orbita"}, {"image": "x/terzo.jpg", "move": "dolly_in"}],
     "brand": BRAND, "intro": {"title": "Le Falde", "subtitle": "Nuove residenze"}},
    {"type": "tour", "format": "4:3", "duration": 20, "scenes": [
        {"image": "x/dopo.jpg"}, {"image": "x/terzo.jpg"}, {"image": "x/prima.jpg"}],
     "brand": BRAND, "intro": {"title": "Tour", "subtitle": "Prova"}},
    {"type": "avatar_scena", "format": "1:1", "duration": 15, "avatar": "a1", "scene": "x/dopo.jpg",
     "action": "benvenuto", "brand": BRAND},
    {"type": "prima_dopo", "format": "9:16", "duration": 10, "before": "x/prima.jpg", "after": "x/dopo.jpg",
     "mode": "entrambi", "brand": BRAND},
    {"type": "timelapse", "format": "16:9", "duration": 25, "images": ["x/prima.jpg", "x/terzo.jpg", "x/dopo.jpg"],
     "mode": "classico", "brand": BRAND},
    {"type": "timelapse", "format": "9:16", "duration": 5, "images": ["x/prima.jpg", "x/dopo.jpg"], "mode": "ai",
     "brand": {"outro": False}},
]


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    # persona di prova (già "foto") e voce di riferimento
    if not os.path.exists(os.path.join(ASSETS, "persona.jpg")):
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (900, 1200), (230, 226, 220))
        d = ImageDraw.Draw(im)
        d.ellipse((330, 150, 570, 420), fill=(222, 186, 158))
        d.rounded_rectangle((220, 420, 680, 1200), 90, fill=(40, 52, 84))
        im.save(os.path.join(ASSETS, "persona.jpg"))
    M.ffmpeg("-f", "lavfi", "-i", "sine=f=200:d=6", "-ar", "48000", os.path.join(ASSETS, "voce.wav"))
    os.environ.setdefault("SABV_CUTOUT_MODEL", "u2net_human_seg")
    eng = FakeEngine()
    ok = 0
    only = os.environ.get("SOLO_DURATA") == "1"
    for i, job in enumerate(JOBS):
        if only and not job.get("duration"):
            continue
        job = {**job, "id": f"test{i}", "title": job["type"]}
        t = time.time()
        print(f"== {job['type']} ({job['format']})")
        try:
            final = pipelines.run(job, eng, os.path.join(OUT, job["id"]))
            dst = os.path.join(OUT, f"{i}_{job['type']}.mp4")
            shutil.copy(final, dst)
            d = M.duration(dst)
            want = job.get("duration")
            print(f"   OK {M.video_size(dst)} {d:.1f}s" + (f" (richiesti {want}s)" if want else "")
                  + f" audio={M.has_audio(dst)} in {time.time() - t:.0f}s")
            if want and abs(d - want) > 1.0:
                raise RuntimeError(f"durata {d:.1f}s diversa da {want}s")
            ok += 1
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("   ERRORE", e)
    print(f"\n{ok}/{len(JOBS)} pipeline riuscite; chiamate AI simulate: {eng.calls}")


if __name__ == "__main__":
    main()
