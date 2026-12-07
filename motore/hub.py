"""Archivio e coda su un dataset privato Hugging Face (gratuito).

Struttura del dataset:
  jobs/<id>.json        lavoro richiesto dall'app
  inputs/<id>/...       foto, audio, musica caricati dall'app
  status/<id>.json      stato scritto dal motore
  outputs/<id>/...      video finito e anteprima
  avatars/<aid>/...     foto, voce e scheda dell'avatar
  brand/...             logo e musiche
  engine/heartbeat.json il motore è acceso?
  cancel/<id>.json      richiesta di annullamento dall'app
"""
from __future__ import annotations

import io
import json
import os
import time
from datetime import datetime, timezone

from huggingface_hub import CommitOperationAdd, HfApi, hf_hub_download
from huggingface_hub.utils import EntryNotFoundError


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Hub:
    def __init__(self, repo: str, token: str, cache: str):
        self.repo = repo
        self.token = token
        self.cache = cache
        self.api = HfApi(token=token)
        self._last_status: dict[str, float] = {}
        os.makedirs(cache, exist_ok=True)

    # ------------------------------------------------------------ lettura
    def ls(self, folder: str) -> list[str]:
        try:
            return [e.path for e in self.api.list_repo_tree(self.repo, path_in_repo=folder, repo_type="dataset")
                    if getattr(e, "size", None) is not None]
        except Exception as e:  # cartella inesistente
            if "404" in str(e) or "not found" in str(e).lower():
                return []
            raise

    def download(self, path: str, fresh: bool = False) -> str:
        return hf_hub_download(self.repo, path, repo_type="dataset", token=self.token,
                               cache_dir=self.cache, force_download=fresh)

    def read_json(self, path: str, fresh: bool = True) -> dict | None:
        try:
            with open(self.download(path, fresh=fresh), encoding="utf-8") as f:
                return json.load(f)
        except EntryNotFoundError:
            return None
        except Exception as e:  # noqa: BLE001
            if "404" in str(e):
                return None
            raise

    # ------------------------------------------------------------ scrittura
    def _commit(self, ops, msg, tries=4):
        for k in range(tries):
            try:
                return self.api.create_commit(self.repo, operations=ops, commit_message=msg, repo_type="dataset")
            except Exception as e:  # noqa: BLE001
                if k == tries - 1:
                    raise
                wait = 20 * (k + 1)
                print(f"[hub] commit non riuscito ({e}); riprovo tra {wait}s", flush=True)
                time.sleep(wait)

    def write_json(self, path: str, data: dict, msg: str) -> None:
        buf = io.BytesIO(json.dumps(data, ensure_ascii=False, indent=1).encode("utf-8"))
        self._commit([CommitOperationAdd(path_in_repo=path, path_or_fileobj=buf)], msg)

    def status(self, job_id: str, data: dict, force: bool = False, min_gap: float = 45.0) -> None:
        """Aggiorna lo stato di un lavoro (al massimo ~1 commit ogni 45 s, salvo eventi finali)."""
        t = time.time()
        if not force and t - self._last_status.get(job_id, 0) < min_gap:
            return
        self._last_status[job_id] = t
        data = {**data, "id": job_id, "updated": now_iso()}
        try:
            self.write_json(f"status/{job_id}.json", data, f"stato {job_id}: {data.get('state')}")
        except Exception as e:  # noqa: BLE001
            print(f"[hub] stato non scritto: {e}", flush=True)

    def upload_files(self, mapping: dict[str, str], msg: str) -> None:
        ops = [CommitOperationAdd(path_in_repo=dst, path_or_fileobj=src) for dst, src in mapping.items()]
        self._commit(ops, msg)
