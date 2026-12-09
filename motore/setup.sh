#!/bin/bash
# Installazione dei componenti del motore (su Kaggle, GPU T4). Ogni parte si installa solo se serve.
#   bash setup.sh base     -> ambiente principale (motore, montaggio, scontorno, trascrizione)
#   bash setup.sh wan      -> modello video Wan 2.2 (circa 21 GB da scaricare)
#   bash setup.sh tts      -> voce clonata Chatterbox
#   bash setup.sh lipsync  -> sincronizzazione labbra LatentSync 1.5
#   bash setup.sh enhance  -> rifinitura dei clip AI (RIFE + Real-ESRGAN)
set -euo pipefail
COMP="${1:-base}"
ROOT="${SABV_ROOT:-/tmp/sabv}"
HERE="$(cd "$(dirname "$0")" && pwd)"
export UV_CACHE_DIR="$ROOT/uvcache" HF_HOME="$ROOT/hf" UV_LINK_MODE=copy HF_XET_HIGH_PERFORMANCE=1
mkdir -p "$ROOT/models" "$ROOT/hf"
command -v uv >/dev/null 2>&1 || python3 -m pip install -q uv
command -v ffmpeg >/dev/null 2>&1 || (apt-get -qq update && apt-get -qq install -y ffmpeg) >/dev/null

UVP="uv pip install -q"

case "$COMP" in
base)
  if [ ! -x "$ROOT/venv-wan/bin/python" ]; then
    uv venv -q --system-site-packages "$ROOT/venv-wan"
  fi
  $UVP -p "$ROOT/venv-wan/bin/python" "diffusers>=0.36" "transformers>=4.57,<5" "accelerate>=1.8" "peft>=0.17" \
      "gguf>=0.10" "huggingface_hub>=0.34" ftfy sentencepiece protobuf imageio imageio-ffmpeg \
      faster-whisper "rembg[gpu]" pillow numpy soundfile torchsde "opencv-python-headless<5"
  # controllo: torchvision deve corrispondere a torch, altrimenti alcuni modelli non si caricano
  "$ROOT/venv-wan/bin/python" - <<'EOF' || true
import subprocess, sys
try:
    import torchvision  # noqa: F401
    from torchvision.ops import nms  # noqa: F401
    print("torchvision ok")
except Exception as e:
    import torch
    major, minor = (int(x) for x in torch.__version__.split("+")[0].split(".")[:2])
    tv = f"0.{minor + 15}.*" if major == 2 else None
    cu = (torch.version.cuda or "").replace(".", "")
    print(f"torchvision non compatibile ({type(e).__name__}): installo torchvision {tv} per torch {torch.__version__}")
    if tv:
        cmd = ["uv", "pip", "install", "-q", "-p", sys.executable, f"torchvision=={tv}", "--no-deps"]
        if cu:
            cmd += ["--index-url", f"https://download.pytorch.org/whl/cu{cu}"]
        subprocess.run(cmd, check=False)
EOF
  # caratteri (licenza OFL) per titoli e sottotitoli
  mkdir -p "$HERE/fonts"
  [ -f "$HERE/fonts/Montserrat-SemiBold.ttf" ] || curl -sSfL -o "$HERE/fonts/Montserrat-SemiBold.ttf" \
      https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-SemiBold.ttf
  [ -f "$HERE/fonts/Montserrat-Light.ttf" ] || curl -sSfL -o "$HERE/fonts/Montserrat-Light.ttf" \
      https://raw.githubusercontent.com/JulietaUla/Montserrat/master/fonts/ttf/Montserrat-Light.ttf
  [ -f "$HERE/fonts/CormorantGaramond-SemiBold.ttf" ] || curl -sSfL -o "$HERE/fonts/CormorantGaramond-SemiBold.ttf" \
      https://raw.githubusercontent.com/CatharsisFonts/Cormorant/master/fonts/ttf/CormorantGaramond-SemiBold.ttf
  ;;
wan)
  "$ROOT/venv-wan/bin/python" - <<'EOF'
import os
from huggingface_hub import hf_hub_download, snapshot_download
M = os.path.join(os.environ.get("SABV_ROOT", "/tmp/sabv"), "models")
q = os.environ.get("SABV_WAN_QUANT", "Q5_K_M")
snapshot_download("Wan-AI/Wan2.2-I2V-A14B-Diffusers", local_dir=f"{M}/wan22-i2v",
                  allow_patterns=["model_index.json", "scheduler/*", "tokenizer/*", "text_encoder/*", "vae/*",
                                  "transformer/config.json", "transformer_2/config.json", "image_processor/*"])
for part in ("HighNoise", "LowNoise"):
    hf_hub_download("QuantStack/Wan2.2-I2V-A14B-GGUF", f"{part}/Wan2.2-I2V-A14B-{part}-{q}.gguf",
                    local_dir=f"{M}/wan22-gguf")
snapshot_download("lightx2v/Wan2.2-Lightning", local_dir=f"{M}/wan22-lightning",
                  allow_patterns=["Wan2.2-I2V-A14B-4steps-lora-rank64-Seko-V1/*.safetensors"])
print("modelli Wan pronti")
EOF
  ;;
tts)
  if [ ! -x "$ROOT/venv-tts/bin/python" ]; then
    uv venv -q -p 3.11 "$ROOT/venv-tts"
    $UVP -p "$ROOT/venv-tts/bin/python" "chatterbox-tts @ git+https://github.com/resemble-ai/chatterbox.git"
  fi
  ;;
lipsync)
  if [ ! -x "$ROOT/venv-lipsync/bin/python" ]; then
    [ -d "$ROOT/LatentSync" ] || git clone -q --depth 1 https://github.com/bytedance/LatentSync.git "$ROOT/LatentSync"
    uv venv -q -p 3.10 "$ROOT/venv-lipsync"
    PY="$ROOT/venv-lipsync/bin/python"
    grep -v -E "^(gradio|--extra-index-url)" "$ROOT/LatentSync/requirements.txt" > "$ROOT/ls_req.txt"
    $UVP -p "$PY" "numpy==1.26.4" cython setuptools wheel
    $UVP -p "$PY" --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu121 \
        "torch==2.5.1" "torchvision==0.20.1"
    $UVP -p "$PY" --no-build-isolation "insightface==0.7.3"
    $UVP -p "$PY" --index-strategy unsafe-best-match --extra-index-url https://download.pytorch.org/whl/cu121 \
        -r "$ROOT/ls_req.txt"
    apt-get -qq install -y libgl1 >/dev/null 2>&1 || true
    "$PY" - <<'EOF'
import os
from huggingface_hub import hf_hub_download
d = os.path.join(os.environ.get("SABV_ROOT", "/tmp/sabv"), "LatentSync", "checkpoints")
for f in ("latentsync_unet.pt", "whisper/tiny.pt"):
    hf_hub_download("ByteDance/LatentSync-1.5", f, local_dir=d)
print("LatentSync 1.5 pronto")
EOF
  fi
  ;;
enhance)
  # rifinitura dei clip AI: RIFE 4.25 (fluidità) + Real-ESRGAN general x4v3 (dettagli), circa 30 MB.
  # Si scaricano solo i pesi, controllati con l'impronta SHA-256; il codice è già nel motore (ai/rife_net.py).
  $UVP -p "$ROOT/venv-wan/bin/python" "spandrel>=0.4"
  "$ROOT/venv-wan/bin/python" - <<'EOF'
import hashlib, os, urllib.request, zipfile
from huggingface_hub import hf_hub_download
M = os.path.join(os.environ.get("SABV_ROOT", "/tmp/sabv"), "models")
os.makedirs(M, exist_ok=True)
def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()
ESR = os.path.join(M, "realesr-general-x4v3.pth")
ESR_SHA = "8dc7edb9ac80ccdc30c3a5dca6616509367f05fbc184ad95b731f05bece96292"
if not os.path.isfile(ESR) or sha(ESR) != ESR_SHA:
    urllib.request.urlretrieve("https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/"
                               "realesr-general-x4v3.pth", ESR)
    if sha(ESR) != ESR_SHA:
        os.remove(ESR)
        raise SystemExit("impronta Real-ESRGAN diversa da quella attesa: file scartato")
RIFE = os.path.join(M, "rife425_flownet.pkl")
RIFE_SHA = "6615790efd627772917205db291f51cd392528a157ecbb2ecaeec3bff8eb6de2"
if not os.path.isfile(RIFE) or sha(RIFE) != RIFE_SHA:
    z = hf_hub_download("Bash2X/RIFE-Models", "RIFE_v4.25.zip", local_dir=os.path.join(M, "rife_zip"))
    with zipfile.ZipFile(z) as zf:
        name = next(n for n in zf.namelist() if n.endswith("flownet.pkl"))
        with zf.open(name) as src, open(RIFE, "wb") as dst:
            dst.write(src.read())
    if sha(RIFE) != RIFE_SHA:
        os.remove(RIFE)
        raise SystemExit("impronta RIFE diversa da quella attesa: file scartato")
print("rifinitura pronta (RIFE 4.25 + Real-ESRGAN)")
EOF
  ;;
llm)
  # Qwen2.5-VL-7B-Instruct in 4 bit (si scarica al primo uso, circa 16 GB)
  $UVP -p "$ROOT/venv-wan/bin/python" "bitsandbytes>=0.45" "transformers>=4.57,<5" "accelerate>=1.8"
  ;;
audio)
  # Demucs (separazione voce/fondo) nello stesso ambiente della voce clonata
  $UVP -p "$ROOT/venv-tts/bin/python" demucs librosa soundfile
  ;;
music)
  if [ ! -x "$ROOT/ACE-Step-1.5/.venv/bin/python" ]; then
    [ -d "$ROOT/ACE-Step-1.5" ] || git clone -q --depth 1 https://github.com/ACE-Step/ACE-Step-1.5.git "$ROOT/ACE-Step-1.5"
    (cd "$ROOT/ACE-Step-1.5" && uv sync -q)
  fi
  ;;
*) echo "componente sconosciuto: $COMP"; exit 1 ;;
esac
echo "OK $COMP"
