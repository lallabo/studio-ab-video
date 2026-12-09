"""Motore Studio AB Video: prende i lavori dalla coda, li esegue, consegna il video.

Avvio (lo fa il notebook Kaggle):  python worker.py
Configurazione tramite variabili d'ambiente:
  HF_TOKEN, HF_REPO (es. "tuonome/studioab-video"), NTFY_TOPIC (facoltativo),
  SABV_ROOT (cartella di lavoro), SABV_IDLE_MIN (minuti senza lavori prima di spegnersi)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import media as M  # noqa: E402
import pipelines  # noqa: E402
from hub import Hub, now_iso  # noqa: E402

VERSION = "1.3.2-" + os.environ.get("SABV_CODE", "locale")
ROOT = os.environ.get("SABV_ROOT", "/tmp/sabv")
IDLE_MIN = float(os.environ.get("SABV_IDLE_MIN", "20"))
MAX_HOURS = float(os.environ.get("SABV_MAX_HOURS", "11.3"))  # Kaggle chiude a 12 h
POLL = 30


class Cancelled(Exception):
    pass


def notify(title: str, msg: str, tags: str = "movie_camera") -> None:
    topic = os.environ.get("NTFY_TOPIC")
    if not topic:
        return
    try:
        req = urllib.request.Request(f"https://ntfy.sh/{topic}", data=msg.encode("utf-8"), method="POST")
        req.add_header("Title", title.encode("utf-8").decode("latin-1", "ignore"))
        req.add_header("Tags", tags)
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as e:  # noqa: BLE001
        print(f"[notifica] non inviata: {e}", flush=True)


class Engine:
    def __init__(self):
        self.hub = Hub(os.environ["HF_REPO"], os.environ["HF_TOKEN"], os.path.join(ROOT, "hubcache"))
        self.ready: set[str] = set()
        self.job_id: str | None = None
        self.job_title = ""
        self.progress = 0.0
        self.stage_msg = ""
        self.started = time.time()
        self.start_iso = now_iso()
        self.boot = f"{int(time.time())}-{os.getpid()}"
        self.last_beat = 0.0
        self.avatars: dict[str, dict] = {}
        self.timings: list[float] = []

    # ---------------------------------------------------------------- servizi per le pipeline
    def fetch(self, path: str) -> str:
        return self.hub.download(path)

    def avatar(self, aid: str) -> dict:
        if aid not in self.avatars:
            meta = self.hub.read_json(f"avatars/{aid}/meta.json", fresh=True)
            if not meta:
                raise RuntimeError("Avatar non trovato: forse è stato cancellato.")
            self.avatars[aid] = meta
        return self.avatars[aid]

    def report(self, job_id: str, msg: str, progress: float, force: bool = False) -> None:
        self.stage_msg, self.progress = msg, progress
        print(f"[{job_id}] {int(progress * 100):3d}%  {msg}", flush=True)
        self.hub.status(job_id, {"state": "running", "stage": msg, "progress": round(progress, 3),
                                 "started": self._job_started}, force=force)
        self.beat()

    def check_cancel(self, job_id: str) -> None:
        if self.hub.read_json(f"cancel/{job_id}.json", fresh=True):
            raise Cancelled()

    # ---------------------------------------------------------------- installazione su richiesta
    def ensure(self, comp: str) -> None:
        if comp in self.ready:
            return
        self.stage_msg = f"Preparo {comp} (solo la prima volta)"
        if self.job_id:
            self.hub.status(self.job_id, {"state": "running", "stage": self.stage_msg,
                                          "progress": self.progress, "started": self._job_started}, force=True)
        t = time.time()
        self._stream(["bash", os.path.join(HERE, "setup.sh"), comp], None)
        print(f"[setup] {comp} pronto in {time.time() - t:.0f}s", flush=True)
        self.ready.add(comp)

    def _py(self, venv: str) -> str:
        return os.path.join(ROOT, venv, "bin", "python")

    def _stream(self, cmd, prog: tuple[float, float] | None, cwd: str | None = None, keep: bool = False):
        """Esegue un processo mostrando l'output e convertendo 'PROGRESS a/b' in percentuale."""
        env = {**os.environ, "SABV_ROOT": ROOT, "SABV_MODELS": os.path.join(ROOT, "models"),
               "HF_HOME": os.path.join(ROOT, "hf"), "PYTHONUNBUFFERED": "1"}
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=cwd, env=env)
        tail: list[str] = []
        kept: list[str] = []
        for line in p.stdout:
            line = line.rstrip()
            tail = (tail + [line])[-40:]
            if keep:
                kept.append(line)
            m = re.match(r"PROGRESS (\d+)/(\d+)", line)
            if m and prog and self.job_id:
                a, b = int(m.group(1)), int(m.group(2))
                self.report(self.job_id, self.stage_msg, prog[0] + (prog[1] - prog[0]) * a / max(1, b))
            elif "%|" not in line:
                print("   " + line, flush=True)
        if p.wait() != 0:
            raise RuntimeError("Errore nel modello AI:\n" + "\n".join(tail[-15:]))
        return kept

    def _spec(self, data: dict) -> str:
        path = os.path.join(ROOT, f"spec_{int(time.time() * 1000)}.json")
        json.dump(data, open(path, "w"))
        return path

    def wan(self, clips: list[dict], p0: float = 0.2, p1: float = 0.85) -> None:
        self.ensure("wan")
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_wan.py"),
                      self._spec({"clips": clips, "max_area": int(os.environ.get("SABV_MAX_AREA", 480 * 832))})],
                     (p0, p1))

    def enhance(self, items: list[dict], p0: float | None = None, p1: float | None = None) -> None:
        """Fluidità RIFE + dettagli Real-ESRGAN + grana leggera sui clip AI (vedi ai/run_enhance.py)."""
        self.ensure("enhance")
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_enhance.py"),
                      self._spec({"items": items})], (p0, p1) if p0 is not None else None)

    def tts(self, items: list[dict]) -> None:
        self.ensure("tts")
        self._stream([self._py("venv-tts"), os.path.join(HERE, "ai", "run_tts.py"), self._spec({"items": items})],
                     None)

    def whisper(self, audio: str, lang: str) -> list[dict]:
        out = os.path.join(ROOT, f"words_{int(time.time())}.json")
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_whisper.py"), audio, lang, out], None)
        return json.load(open(out))["words"]

    def whisper_full(self, audio: str, lang: str = "auto", size: str = "small") -> dict:
        out = os.path.join(ROOT, f"tr_{int(time.time() * 1000)}.json")
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_whisper.py"), audio, lang or "auto", out,
                      size], None)
        return json.load(open(out))

    def llm(self, requests: list[dict]) -> dict:
        if not requests:
            return {}
        self.ensure("llm")
        out = os.path.join(ROOT, f"llm_{int(time.time() * 1000)}.json")
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_llm.py"),
                      self._spec({"requests": requests, "out": out})], None)
        return json.load(open(out))["results"]

    def audio_tools(self, items: list[dict]) -> None:
        self.ensure("tts")
        self.ensure("audio")
        self._stream([self._py("venv-tts"), os.path.join(HERE, "ai", "run_audio.py"), self._spec({"items": items})],
                     None)

    def sfx(self, items: list[dict]) -> None:
        self._stream([self._py("venv-wan"), os.path.join(HERE, "ai", "run_sfx.py"), self._spec({"items": items})],
                     (0.25, 0.85))

    def music(self, items: list[dict]) -> list[str]:
        self.ensure("music")
        ace = os.path.join(ROOT, "ACE-Step-1.5")
        lines = self._stream([os.path.join(ace, ".venv", "bin", "python"), os.path.join(HERE, "ai", "run_music.py"),
                              self._spec({"items": items})], None, cwd=ace, keep=True)
        return [ln[4:].strip() for ln in lines if ln.startswith("OUT ")]

    def lipsync(self, video: str, audio: str, out: str) -> None:
        self.ensure("lipsync")
        ls = os.path.join(ROOT, "LatentSync")
        self._stream([self._py("venv-lipsync"), "-m", "scripts.inference",
                      "--unet_config_path", "configs/unet/stage2.yaml",
                      "--inference_ckpt_path", "checkpoints/latentsync_unet.pt",
                      "--inference_steps", os.environ.get("SABV_LIPSYNC_STEPS", "20"),
                      "--guidance_scale", "1.5", "--enable_deepcache",
                      "--video_path", video, "--audio_path", audio, "--video_out_path", out,
                      "--temp_dir", os.path.join(ROOT, "ls_temp")], None, cwd=ls)

    # ---------------------------------------------------------------- battito e coda
    def beat(self, state: str = "acceso", force: bool = False) -> None:
        if not force and time.time() - self.last_beat < 240:
            return
        self.last_beat = time.time()
        gpu = ""
        try:
            gpu = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                                 stdout=subprocess.PIPE, text=True).stdout.strip().replace("\n", " + ")
        except Exception:  # noqa: BLE001
            pass
        data = {"state": state, "ts": now_iso(), "version": VERSION, "gpu": gpu,
                "boot": self.boot, "started": self.start_iso,
                "job": self.job_id, "job_title": self.job_title, "stage": self.stage_msg,
                "progress": self.progress, "uptime_min": round((time.time() - self.started) / 60),
                "avg_job_min": round(sum(self.timings) / len(self.timings) / 60, 1) if self.timings else None}
        try:
            self.hub.write_json("engine/heartbeat.json", data, f"motore {state}")
        except Exception as e:  # noqa: BLE001
            print(f"[battito] {e}", flush=True)

    def pending(self) -> list[str]:
        jobs = {os.path.basename(p)[:-5] for p in self.hub.ls("jobs") if p.endswith(".json")}
        done = set()
        for p in self.hub.ls("status"):
            jid = os.path.basename(p)[:-5]
            if jid in jobs:
                st = self.hub.read_json(p, fresh=False) or {}
                # lo stato in cache può essere vecchio: rileggo solo se risulta in corso
                if st.get("state") in ("done", "error", "cancelled"):
                    done.add(jid)
                elif st.get("state") == "running":
                    st = self.hub.read_json(p, fresh=True) or {}
                    if st.get("state") in ("done", "error", "cancelled"):
                        done.add(jid)
        cancelled = {os.path.basename(p)[:-5] for p in self.hub.ls("cancel")}
        for jid in sorted(jobs & cancelled - done):
            self.hub.status(jid, {"state": "cancelled", "stage": "Annullato"}, force=True)
            done.add(jid)
        return sorted(jobs - done)  # gli id iniziano con data e ora: ordine di arrivo

    def process(self, jid: str) -> None:
        job = self.hub.read_json(f"jobs/{jid}.json", fresh=True)
        if not job:
            return
        self.job_id, self.job_title = jid, job.get("title") or job.get("type")
        self._job_started = now_iso()
        self.progress, self.stage_msg = 0.0, "Inizio"
        t0 = time.time()
        workdir = os.path.join(ROOT, "jobs", jid)
        shutil.rmtree(workdir, ignore_errors=True)
        self.report(jid, "Scarico i file", 0.03, force=True)
        self.beat(force=True)
        try:
            res = pipelines.run(job, self, workdir)
            if isinstance(res, str):
                res = {"kind": "video", "main": "video.mp4", "files": {"video.mp4": res}}
            upload = {f"outputs/{jid}/{name}": path for name, path in res["files"].items()}
            main_local = res["files"][res["main"]]
            outputs = {"kind": res["kind"], "main": f"outputs/{jid}/{res['main']}",
                       "files": [{"name": n, "path": f"outputs/{jid}/{n}"} for n in res["files"]]}
            secs = M.duration(main_local) if res["kind"] in ("video", "audio", "multi") else 0
            if res["kind"] in ("video", "multi"):
                thumb = M.thumbnail(main_local, os.path.join(workdir, "thumb.jpg"))
                upload[f"outputs/{jid}/thumb.jpg"] = thumb
                outputs.update(video=outputs["main"], thumb=f"outputs/{jid}/thumb.jpg")
            upload.update(res.get("library") or {})
            self.report(jid, "Carico il risultato", 0.97, force=True)
            self.hub.upload_files(upload, f"risultato {jid}")
            took = time.time() - t0
            self.timings.append(took)
            extra = {k: res[k] for k in ("prompt", "language") if k in res}
            self.hub.status(jid, {"state": "done", "stage": "Pronto", "progress": 1.0, "started": self._job_started,
                                  "finished": now_iso(), "minutes": round(took / 60, 1), "seconds": round(secs, 1),
                                  "outputs": outputs, **extra}, force=True)
            what = {"audio": "L'audio", "testo": "La trascrizione", "multi": "I video"}.get(res["kind"], "Il video")
            notify("Pronto", f"{what} «{self.job_title}» è pronto nell'app.", "white_check_mark")
        except Cancelled:
            self.hub.status(jid, {"state": "cancelled", "stage": "Annullato"}, force=True)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            msg = str(e).strip().splitlines()[0][:300] if str(e).strip() else type(e).__name__
            self.hub.status(jid, {"state": "error", "stage": "Errore", "error": msg,
                                  "detail": traceback.format_exc()[-3000:], "started": self._job_started,
                                  "finished": now_iso()}, force=True)
            notify("Video non riuscito", f"{self.job_title}: {msg}", "warning")
        finally:
            self.job_id, self.job_title, self.stage_msg, self.progress = None, "", "", 0.0
            shutil.rmtree(workdir, ignore_errors=True)
            self.beat(force=True)

    def loop(self) -> None:
        print(f"Motore Studio AB Video {VERSION} acceso. Archivio: {self.hub.repo}", flush=True)
        self.beat(force=True)
        notify("Motore acceso", "Il motore video è pronto a lavorare.", "rocket")
        idle_since = time.time()
        while True:
            if (time.time() - self.started) / 3600 > MAX_HOURS:
                print("Limite di 12 ore di Kaggle vicino: mi spengo.", flush=True)
                notify("Motore spento", "Sessione Kaggle quasi al limite di 12 ore. Riavvialo dall'app.", "zzz")
                break
            stop = self.hub.read_json("engine/stop.json", fresh=True) or {}
            if stop.get("ts", "") >= self.start_iso:
                print("Spegnimento richiesto dall'app.", flush=True)
                break
            # se nel frattempo è partito un motore più nuovo, lascio a lui il lavoro (evita codice vecchio)
            hb = self.hub.read_json("engine/heartbeat.json", fresh=True) or {}
            if hb.get("boot") and hb.get("boot") != self.boot and hb.get("started", "") > self.start_iso:
                print(f"È partito un motore più nuovo ({hb.get('version')}): mi spengo.", flush=True)
                return
            try:
                todo = self.pending()
            except Exception as e:  # noqa: BLE001
                print(f"[coda] {e}", flush=True)
                todo = []
            if todo:
                for jid in todo:
                    self.process(jid)
                idle_since = time.time()
                continue
            if (time.time() - idle_since) / 60 > IDLE_MIN:
                print(f"Nessun lavoro da {IDLE_MIN:.0f} minuti: mi spengo per non consumare ore GPU.", flush=True)
                notify("Motore spento", f"Coda vuota da {IDLE_MIN:.0f} minuti: spento per risparmiare ore GPU.", "zzz")
                break
            self.beat()
            time.sleep(POLL)
        self.beat("spento", force=True)

    _job_started = ""


if __name__ == "__main__":
    os.makedirs(ROOT, exist_ok=True)
    Engine().loop()
