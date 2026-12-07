"""Prova senza GPU delle nuove funzioni (studio voce e montaggio AI) con modelli simulati."""
import json
import os
import shutil
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "motore"))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import media as M  # noqa: E402
import pipelines  # noqa: E402
from test_pipelines import FakeEngine as Base  # noqa: E402

A = "/tmp/t"
OUT = "/tmp/extratest"


class FakeEngine(Base):
    def fetch(self, path):
        return os.path.join(A, os.path.basename(path))

    def whisper_full(self, audio, lang="auto", size="small"):
        d = M.duration(audio)
        words, segs, t = [], [], 0.3
        frase = "ehm Questo appartamento ha una vista meravigliosa sul parco e finiture di pregio.".split()
        while t < d - 1.5:
            ws = []
            for w in frase:
                if t > d - 0.5:
                    break
                ws.append({"start": t, "end": t + 0.28, "word": " " + w})
                t += 0.32
            words += ws
            if ws:
                segs.append({"start": ws[0]["start"], "end": ws[-1]["end"], "text": " ".join(x["word"].strip() for x in ws)})
            t += 1.2  # pausa
        return {"language": "it", "words": words, "segments": segs}

    def llm(self, reqs):
        out = {}
        for r in reqs:
            if r["id"] == "plan":
                ids = [ln.split(" | ")[0] for ln in r["text"].splitlines() if " | " in ln and "qualità" in ln]
                out["plan"] = "```json\n" + json.dumps({"titolo": "Vivere a Porta Romana", "sequenza": [
                    {"id": i} for i in ids[:5]], "musica": "elegant piano", "look": "lusso",
                    "transizioni": "netti"}) + "\n```"
            elif r["id"] == "m":
                out["m"] = json.dumps([{"inizio": 0.3, "fine": 12, "titolo": "La vista che cercavi"},
                                       {"inizio": 12, "fine": 26, "titolo": "Finiture di pregio"}])
            elif r["id"].startswith("b"):
                n = r["text"].count('"i":')
                out[r["id"]] = json.dumps([{"i": i, "t": "This apartment has a wonderful view of the park."}
                                           for i in range(n)])
            elif r["id"] in ("p",):
                out["p"] = "soft rain on a window, distant thunder"
            else:
                out[r["id"]] = "Facciata moderna con giardino al tramonto | 8"
        return out

    def read_project(self, prev):
        return json.load(open(os.path.join(OUT, prev, "progetto.json")))

    def audio_tools(self, items):
        self.calls.append(("audio", len(items)))
        for it in items:
            if it["mode"] == "separate":
                shutil.copy(it["in"], it["voice_out"])
                M.ffmpeg("-f", "lavfi", "-i", "anoisesrc=a=0.02:d=%.2f" % M.duration(it["in"]), "-ar", "44100",
                         it["bg_out"])
            else:
                shutil.copy(it["in"], it["out"])

    def sfx(self, items):
        self.calls.append(("sfx", len(items)))
        for it in items:
            M.ffmpeg("-f", "lavfi", "-i", f"anoisesrc=d={it['seconds']}:c=pink:a=0.2", "-ar", "44100", it["out"])

    def music(self, items):
        self.calls.append(("music", len(items)))
        out = []
        for it in items:
            os.makedirs(it["out_dir"], exist_ok=True)
            for v in range(it.get("variants", 1)):
                p = os.path.join(it["out_dir"], f"m{v}.mp3")
                M.ffmpeg("-f", "lavfi", "-i", f"sine=f={330 + 40 * v}:d={it['seconds']:.1f}", p)
                out.append(p)
        return out


def make_media():
    # clip "parlata": video + toni intervallati da silenzi (per provare il taglio delle pause)
    tone = "aevalsrc='if(lt(mod(t\\,4)\\,2.8)\\,0.3*sin(2*PI*220*t)\\,0)':s=48000:d=20"
    M.ffmpeg("-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30", "-f", "lavfi", "-i", tone, "-t", "20",
             "-map", "0:v", "-map", "1:a", *M.ENC, "-c:a", "aac", f"{A}/parlato.mp4")
    M.ffmpeg("-f", "lavfi", "-i", "mandelbrot=s=1280x720:r=30", "-t", "8", "-an", *M.ENC, f"{A}/drone.mp4")
    M.ffmpeg("-f", "lavfi", "-i", "testsrc=s=720x1280:r=30", "-t", "6", *M.ENC, f"{A}/riferimento.mp4")
    M.ffmpeg("-i", f"{A}/parlato.mp4", "-vn", "-c:a", "libmp3lame", f"{A}/vocale.mp3")


BRAND = {"logo": "brand/logo.png", "outro": True, "contacts": ["Studio AB", "info@studioabadvisory.it"]}
JOBS = [
    {"type": "voce_testo", "text": "Benvenuti. Questa è una prova della voce.", "lang": "it", "avatar": "a1"},
    {"type": "cambia_voce", "media": "x/parlato.mp4", "avatar": "a1", "keep_background": True},
    {"type": "pulisci_audio", "media": "x/vocale.mp3"},
    {"type": "trascrizione", "media": "x/parlato.mp4", "summary": True},
    {"type": "doppiaggio", "media": "x/parlato.mp4", "target_lang": "en", "subtitles": True, "lipsync": True},
    {"type": "effetti_sonori", "prompt": "pioggia leggera sulla finestra", "seconds": 5, "variants": 2,
     "video": "x/drone.mp4"},
    {"type": "musica", "description": "pianoforte elegante per video di lusso", "seconds": 20, "variants": 2},
    {"type": "montaggio_ai", "format": "9:16", "clips": ["x/parlato.mp4", "x/drone.mp4"], "photos": ["x/dopo.jpg"],
     "reference": "x/riferimento.mp4", "brief": "reel elegante per Le Falde", "seconds": 25, "music": "riferimento",
     "style": "lusso", "variants": 2, "extra_formats": ["16:9"], "captions": "classici",
     "listing": {"titolo": "Attico con terrazza", "zona": "Porta Romana", "mq": 140, "locali": 4, "bagni": 2,
                 "classe": "A", "prezzo": "€ 1.250.000", "extra": "Terrazza di 60 m²"},
     "brand": BRAND, "intro": {"title": "Le Falde", "subtitle": "Porta Romana"}},
    {"type": "montaggio_ai", "format": "9:16", "revise_of": "x7", "revision": "più veloce, apri con il drone",
     "seconds": 20, "music": "auto", "captions": "dinamici", "brand": {"logo": "brand/logo.png"}},
    {"type": "taglia_pause", "format": "9:16", "video": "x/parlato.mp4", "captions": "dinamici",
     "brand": {"logo": "brand/logo.png"}},
    {"type": "shorts", "format": "9:16", "video": "x/parlato.mp4", "count": 2, "seconds": 15,
     "brand": {"logo": "brand/logo.png"}},
]


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    make_media()
    eng = FakeEngine()
    ok = 0
    for i, job in enumerate(JOBS):
        job = {**job, "id": f"x{i}", "title": job["type"]}
        t = time.time()
        print(f"== {job['type']}")
        try:
            res = pipelines.run(job, eng, os.path.join(OUT, job["id"]))
            for name, p in res["files"].items():
                dst = os.path.join(OUT, f"{i}_{name}")
                shutil.copy(p, dst)
                info = f"{M.duration(dst):.1f}s" if name.endswith((".mp4", ".mp3")) else f"{os.path.getsize(dst)} B"
                if name.endswith(".mp4"):
                    info += f" {M.video_size(dst)} audio={M.has_audio(dst)}"
                print(f"   {name}: {info}")
            print(f"   OK [{res['kind']}] in {time.time() - t:.0f}s" + (f" lib={list(res['library'])}" if res.get("library") else ""))
            ok += 1
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            print("   ERRORE", e)
    print(f"\n{ok}/{len(JOBS)} riuscite; chiamate: {eng.calls}")


if __name__ == "__main__":
    main()
