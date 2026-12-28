#!/bin/bash
set -euo pipefail

# Configurable via environment variables (also exposed as Colab form fields in run.ipynb)
MODEL_PROFILE="${MODEL_PROFILE:-wan21_1.3b}"          # wan21_1.3b | wan22_ti2v_5b_gguf | both
TEXT_ENCODER="${TEXT_ENCODER:-gguf_q5}"               # gguf_q5 | gguf_q4 | fp8
WAN22_QUANT="${WAN22_QUANT:-Q4_K_M}"                  # Q4_K_M (3.43 GB) | Q6_K (4.21 GB)
CACHE_MODELS_DRIVE="${CACHE_MODELS_DRIVE:-0}"         # 1 = cache models in Google Drive (copies to local SSD)
INSTALL_PERSIAN_FONT="${INSTALL_PERSIAN_FONT:-1}"     # 1 = install Vazirmatn TTF for ASS RTL captions
ALLOW_CPU="${ALLOW_CPU:-0}"                           # 1 = skip GPU fail-fast check (testing only)

COMFY_DIR="/content/ComfyUI"
DRIVE_CACHE="/content/drive/MyDrive/Colab_Model_Cache"
REPO_DIR="${REPO_DIR:-/content/repo}"

# Validate configuration immediately before GPU checks or multi-GB downloads.
case "$MODEL_PROFILE" in
    wan21_1.3b|wan22_ti2v_5b_gguf|both) ;;
    *)
        echo "ERROR: Invalid MODEL_PROFILE='$MODEL_PROFILE' (use wan21_1.3b | wan22_ti2v_5b_gguf | both)"
        exit 1
        ;;
esac
case "$TEXT_ENCODER" in
    gguf_q5|gguf_q4|fp8) ;;
    *)
        echo "ERROR: Invalid TEXT_ENCODER='$TEXT_ENCODER' (use gguf_q5 | gguf_q4 | fp8)"
        exit 1
        ;;
esac
if [ "$MODEL_PROFILE" = "wan22_ti2v_5b_gguf" ] || [ "$MODEL_PROFILE" = "both" ]; then
    case "$WAN22_QUANT" in
        Q4_K_M|Q6_K) ;;
        *)
            echo "ERROR: Invalid WAN22_QUANT='$WAN22_QUANT' (use Q4_K_M | Q6_K)"
            exit 1
            ;;
    esac
fi

echo "=== 0. بررسی GPU و محیط اجرا ==="
if command -v nvidia-smi >/dev/null 2>&1 && nvidia-smi >/dev/null 2>&1; then
    nvidia-smi --query-gpu=name,memory.total,compute_cap --format=csv,noheader
else
    echo "WARNING: No NVIDIA GPU detected."
    if [ "$ALLOW_CPU" != "1" ]; then
        echo "لطفاً در کولب از منوی Runtime > Change runtime type گزینه T4 GPU را انتخاب کنید."
        exit 1
    fi
fi

echo "پروفایل مدل: $MODEL_PROFILE | تکست‌انکودر: $TEXT_ENCODER | کش درایو: $CACHE_MODELS_DRIVE"

echo "=== 1. نصب پیش‌نیازهای سیستمی (aria2, ffmpeg, unzip, fontconfig) ==="
apt-get update -qq
apt-get install -y -qq aria2 git wget ffmpeg unzip fontconfig >/dev/null

# Fast Python installer (uv) while keeping Colab's CUDA PyTorch intact
if ! command -v uv >/dev/null 2>&1; then
    pip install -q uv
fi

pip_fast() {
    uv pip install --system --quiet "$@"
}

if [ "$INSTALL_PERSIAN_FONT" = "1" ] && ! fc-list 2>/dev/null | grep -qi "Vazirmatn"; then
    echo "=== 1b. نصب فونت فارسی Vazirmatn برای زیرنویس RTL ==="
    mkdir -p /usr/local/share/fonts/vazirmatn
    TMP_FONT_ZIP="$(mktemp /tmp/vazirmatn.XXXXXX.zip)"
    if wget -q "https://github.com/rastikerdar/vazirmatn/releases/download/v33.003/vazirmatn-v33.003.zip" -O "$TMP_FONT_ZIP"; then
        if unzip -oq -j "$TMP_FONT_ZIP" "*fonts/ttf/*.ttf" -d /usr/local/share/fonts/vazirmatn; then
            fc-cache -f >/dev/null 2>&1 || true
            if fc-list 2>/dev/null | grep -qi "Vazirmatn"; then
                echo "فونت Vazirmatn با موفقیت نصب شد."
            else
                echo "WARNING: Vazirmatn TTF files extracted, but fontconfig did not register Vazirmatn."
            fi
        else
            echo "WARNING: Failed to extract Vazirmatn TTF files from zip; continuing."
        fi
    else
        echo "WARNING: Failed to download Vazirmatn font; continuing."
    fi
    rm -f "$TMP_FONT_ZIP"
fi

echo "=== 2. نصب یا به‌روزرسانی ComfyUI ==="
if [ ! -d "$COMFY_DIR" ]; then
    git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git "$COMFY_DIR"
fi
cd "$COMFY_DIR"
pip_fast -r requirements.txt

# Sanity check that Colab's CUDA PyTorch was not replaced with a CPU build
ALLOW_CPU="$ALLOW_CPU" python3 - <<'PY'
import os, sys, torch
cuda_ok = torch.cuda.is_available()
print(f"PyTorch: {torch.__version__} | CUDA available: {cuda_ok}")
if cuda_ok:
    print(f"Device: {torch.cuda.get_device_name(0)} | CC: {torch.cuda.get_device_capability(0)}")
elif os.environ.get("ALLOW_CPU") != "1":
    print("ERROR: CUDA PyTorch is unavailable after dependency install!", file=sys.stderr)
    sys.exit(1)
PY

echo "=== 3. نصب نودهای ضروری (ComfyUI-GGUF و ComfyUI-VideoHelperSuite) ==="
mkdir -p custom_nodes
cd custom_nodes

if [ ! -d "ComfyUI-GGUF/.git" ]; then
    rm -rf ComfyUI-GGUF
    git clone --depth 1 https://github.com/city96/ComfyUI-GGUF.git
fi
if [ -f "ComfyUI-GGUF/requirements.txt" ]; then
    pip_fast -r ComfyUI-GGUF/requirements.txt
fi

if [ ! -d "ComfyUI-VideoHelperSuite/.git" ]; then
    rm -rf ComfyUI-VideoHelperSuite
    git clone --depth 1 https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git
fi
if [ -f "ComfyUI-VideoHelperSuite/requirements.txt" ]; then
    pip_fast -r ComfyUI-VideoHelperSuite/requirements.txt
fi

cd "$COMFY_DIR"

echo "=== 4. دانلود / بازیابی مدل‌ها ==="
mkdir -p models/diffusion_models models/unet models/text_encoders models/vae models/loras

atomic_copy() {
    local src="$1"
    local dst="$2"
    local tmp="${dst}.tmp.$$"
    mkdir -p "$(dirname "$dst")"
    if cp -f "$src" "$tmp" && mv -f "$tmp" "$dst"; then
        return 0
    fi
    rm -f "$tmp"
    return 1
}

# Idempotent downloader with optional Drive-to-local-SSD caching.
# Reading weights directly from Google Drive slows inference significantly,
# so cached files are copied atomically once to /content/ComfyUI/models.
download_model() {
    local url="$1"
    local dest_dir="$2"
    local filename="$3"
    local target="${dest_dir}/${filename}"
    local cache_file="${DRIVE_CACHE}/${dest_dir#models/}/${filename}"

    mkdir -p "$dest_dir"

    if [ -s "$target" ] && [ ! -f "${target}.aria2" ]; then
        echo "[SKIP] $filename already present ($(du -h "$target" | cut -f1))"
        return 0
    fi

    if [ "$CACHE_MODELS_DRIVE" = "1" ] && [ -d "/content/drive/MyDrive" ] && [ -s "$cache_file" ]; then
        echo "[CACHE] Copying $filename from Google Drive to local SSD..."
        if atomic_copy "$cache_file" "$target"; then
            return 0
        fi
        echo "WARNING: Failed copying $filename from Drive cache; falling back to download."
    fi

    echo "[DOWN] Downloading $filename..."
    aria2c -x 16 -s 16 -k 1M -c --auto-file-renaming=false \
        --summary-interval=15 --console-log-level=warn \
        "$url" -d "$dest_dir" -o "$filename"

    if [ "$CACHE_MODELS_DRIVE" = "1" ] && [ -d "/content/drive/MyDrive" ]; then
        if [ ! -s "$cache_file" ]; then
            echo "[CACHE] Saving $filename to Google Drive cache..."
            atomic_copy "$target" "$cache_file" || echo "WARNING: Could not copy $filename to Drive (check Drive free space)."
        fi
    fi
}

# --- Shared Text Encoder (Turing T4 favors GGUF Q5_K_M / Q4_K_M to stay safe inside 12 GB RAM) ---
case "$TEXT_ENCODER" in
    gguf_q5)
        download_model \
            "https://huggingface.co/city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q5_K_M.gguf" \
            "models/text_encoders" "umt5-xxl-encoder-Q5_K_M.gguf"
        ;;
    gguf_q4)
        download_model \
            "https://huggingface.co/city96/umt5-xxl-encoder-gguf/resolve/main/umt5-xxl-encoder-Q4_K_M.gguf" \
            "models/text_encoders" "umt5-xxl-encoder-Q4_K_M.gguf"
        ;;
    fp8)
        download_model \
            "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" \
            "models/text_encoders" "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
        ;;
esac

# --- Profile A: Wan 2.1 T2V 1.3B FP16 (default, fastest & safest on T4) ---
if [ "$MODEL_PROFILE" = "wan21_1.3b" ] || [ "$MODEL_PROFILE" = "both" ]; then
    download_model \
        "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/diffusion_models/wan2.1_t2v_1.3B_fp16.safetensors" \
        "models/diffusion_models" "wan2.1_t2v_1.3B_fp16.safetensors"
    download_model \
        "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/vae/wan_2.1_vae.safetensors" \
        "models/vae" "wan_2.1_vae.safetensors"
fi

# --- Profile B: Wan 2.2 TI2V-5B GGUF (hybrid T2V + I2V in one model) ---
if [ "$MODEL_PROFILE" = "wan22_ti2v_5b_gguf" ] || [ "$MODEL_PROFILE" = "both" ]; then
    WAN22_FILE="Wan2.2-TI2V-5B-${WAN22_QUANT}.gguf"
    # Place GGUF UNET in models/unet/ for universal ComfyUI-GGUF compatibility.
    download_model \
        "https://huggingface.co/QuantStack/Wan2.2-TI2V-5B-GGUF/resolve/main/${WAN22_FILE}" \
        "models/unet" "$WAN22_FILE"
    # TI2V-5B requires the 48-channel wan2.2_vae (do NOT swap with wan_2.1_vae!).
    download_model \
        "https://huggingface.co/Comfy-Org/Wan_2.2_ComfyUI_Repackaged/resolve/main/split_files/vae/wan2.2_vae.safetensors" \
        "models/vae" "wan2.2_vae.safetensors"
fi

echo "=== 5. کپی کردن ورک‌فلوهای آماده از ریپو ==="
mkdir -p user/default/workflows
if [ -d "${REPO_DIR}/workflows" ]; then
    cp -f "${REPO_DIR}/workflows/"*.json user/default/workflows/ 2>/dev/null || true
    echo "ورک‌فلوها کپی شدند:"
    ls -1 user/default/workflows/ || true
fi

echo "=== 6. دانلود Cloudflare Tunnel ==="
if [ ! -s "/content/cloudflared" ] || ! /content/cloudflared --version >/dev/null 2>&1; then
    TMP_CF="/content/cloudflared.tmp.$$"
    wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O "$TMP_CF"
    chmod +x "$TMP_CF"
    "$TMP_CF" --version >/dev/null
    mv -f "$TMP_CF" /content/cloudflared
fi
/content/cloudflared --version | head -n 1

echo "=== فضای مصرفی دیسک ==="
df -h /content | tail -n 1
echo "=== نصب با موفقیت کامل شد! ==="
