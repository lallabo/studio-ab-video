"""Crea il notebook Kaggle autosufficiente con tutto il codice del motore dentro.

Uso: python tools/build_notebook.py
Produce: motore/Motore-Studio-AB-Video.ipynb  e  app/public/motore.ipynb (usato dal tasto "Avvia motore").
"""
import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "motore")
FILES = ["worker.py", "pipelines.py", "pipelines_extra.py", "editor.py", "hub.py", "media.py", "compose.py",
         "setup.sh", "ai/run_wan.py", "ai/run_tts.py", "ai/run_whisper.py", "ai/run_llm.py", "ai/run_audio.py",
         "ai/run_sfx.py", "ai/run_music.py", "ai/run_enhance.py", "ai/rife_net.py"]


def cell(kind, src):
    c = {"cell_type": kind, "metadata": {}, "source": src}
    if kind == "code":
        c.update(execution_count=None, outputs=[])
    return c


def main():
    payload = {f: base64.b64encode(open(os.path.join(SRC, f), "rb").read()).decode() for f in FILES}
    md = (
        "# Motore Studio AB Video\n"
        "Genera i video richiesti dall'app **Studio AB Video** con modelli open-source gratuiti "
        "(Wan 2.2, Chatterbox, LatentSync, Qwen2.5-VL, Demucs, ACE-Step, Stable Audio Open).\n\n"
        "**Impostazioni del notebook:** Accelerator = *GPU T4 x2*, Internet = *On*.\n\n"
        "**Segreti (Add-ons → Secrets):** `HF_TOKEN`, `HF_REPO`, `NTFY_TOPIC` "
        "(in alternativa l'app li inserisce qui sotto quando premi *Avvia motore*).\n\n"
        "Per avviarlo a mano: **Save Version → Save & Run All (Commit)**. "
        "Si spegne da solo quando la coda resta vuota."
    )
    config = (
        "# Configurazione (l'app la compila da sola quando avvia il motore)\n"
        "CONFIG = {\"HF_REPO\": \"\", \"HF_TOKEN\": \"\", \"NTFY_TOPIC\": \"\", \"IDLE_MIN\": \"20\", \"QUALITY\": \"alta\"}  # SABV_CONFIG\n"
        "import os\n"
        "try:\n"
        "    from kaggle_secrets import UserSecretsClient\n"
        "    _s = UserSecretsClient()\n"
        "    for _k in (\"HF_TOKEN\", \"HF_REPO\", \"NTFY_TOPIC\"):\n"
        "        if not CONFIG.get(_k):\n"
        "            try:\n"
        "                CONFIG[_k] = _s.get_secret(_k)\n"
        "            except Exception:\n"
        "                pass\n"
        "except Exception:\n"
        "    pass\n"
        "assert CONFIG[\"HF_REPO\"] and CONFIG[\"HF_TOKEN\"], \"Mancano HF_REPO e HF_TOKEN (segreti Kaggle o CONFIG)\"\n"
        "print('Archivio:', CONFIG['HF_REPO'])\n"
    )
    write = (
        "# Scrive il codice del motore\n"
        "import base64, os\n"
        f"FILES = {json.dumps(payload)}\n"
        "CODE = '/tmp/sabv/code'\n"
        "for name, data in FILES.items():\n"
        "    path = os.path.join(CODE, name)\n"
        "    os.makedirs(os.path.dirname(path), exist_ok=True)\n"
        "    open(path, 'wb').write(base64.b64decode(data))\n"
        "print('codice incorporato:', len(FILES), 'file')\n"
        "# Usa sempre l'ultima versione pubblicata su GitHub, qualunque sia la versione dell'app\n"
        "import io, json as _json, shutil, urllib.request, zipfile\n"
        "os.environ['SABV_CODE'] = 'incorporato'\n"
        "try:\n"
        "    REPO = 'lallabo/studio-ab-video'\n"
        "    sha = _json.load(urllib.request.urlopen(f'https://api.github.com/repos/{REPO}/commits/main', timeout=30))['sha']\n"
        "    data = None\n"
        "    for url in (f'https://codeload.github.com/{REPO}/zip/{sha}', f'https://github.com/{REPO}/archive/{sha}.zip'):\n"
        "        try:\n"
        "            data = urllib.request.urlopen(url, timeout=120).read()\n"
        "            break\n"
        "        except Exception as e2:\n"
        "            print('download non riuscito da', url, e2)\n"
        "    z = zipfile.ZipFile(io.BytesIO(data))\n"
        "    n = 0\n"
        "    for info in z.infolist():\n"
        "        parts = info.filename.split('/', 2)\n"
        "        if len(parts) == 3 and parts[1] == 'motore' and parts[2] and not info.is_dir():\n"
        "            dest = os.path.join(CODE, parts[2])\n"
        "            os.makedirs(os.path.dirname(dest), exist_ok=True)\n"
        "            with z.open(info) as src, open(dest, 'wb') as out:\n"
        "                shutil.copyfileobj(src, out)\n"
        "            n += 1\n"
        "    os.environ['SABV_CODE'] = sha[:7]\n"
        "    print(f'codice aggiornato da GitHub: versione {sha[:7]} ({n} file)')\n"
        "except Exception as e:\n"
        "    print('GitHub non raggiungibile, uso il codice incorporato:', e)\n"
    )
    run = (
        "# Installa l'essenziale e avvia il motore (i modelli AI si scaricano solo quando servono)\n"
        "import subprocess, os, sys\n"
        "env = dict(os.environ, SABV_ROOT='/tmp/sabv', HF_REPO=CONFIG['HF_REPO'], HF_TOKEN=CONFIG['HF_TOKEN'],\n"
        "           NTFY_TOPIC=CONFIG.get('NTFY_TOPIC') or '', SABV_IDLE_MIN=str(CONFIG.get('IDLE_MIN') or '20'),\n"
        "           SABV_WAN_QUANT={'veloce': 'Q4_K_M', 'massima': 'Q6_K'}.get(CONFIG.get('QUALITY'), 'Q5_K_M'),\n"
        "           SABV_CODE=os.environ.get('SABV_CODE', 'incorporato'))\n"
        "subprocess.run(['nvidia-smi'])\n"
        "subprocess.run(['df', '-h', '/tmp'])\n"
        "subprocess.run(['bash', '/tmp/sabv/code/setup.sh', 'base'], env=env, check=True)\n"
        "p = subprocess.Popen(['/tmp/sabv/venv-wan/bin/python', '/tmp/sabv/code/worker.py'], env=env,\n"
        "                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)\n"
        "for line in p.stdout:\n"
        "    print(line, end='')\n"
        "print('motore terminato, codice', p.wait())\n"
    )
    nb = {
        "cells": [cell("markdown", md), cell("code", config), cell("code", write), cell("code", run)],
        "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                     "language_info": {"name": "python"},
                     "kaggle": {"accelerator": "nvidiaTeslaT4", "isInternetEnabled": True, "isGpuEnabled": True}},
        "nbformat": 4, "nbformat_minor": 4,
    }
    for out in (os.path.join(SRC, "Motore-Studio-AB-Video.ipynb"), os.path.join(ROOT, "app", "public", "motore.ipynb")):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        json.dump(nb, open(out, "w"), ensure_ascii=False)
        print("scritto", out, os.path.getsize(out) // 1024, "KB")


if __name__ == "__main__":
    main()
