#!/bin/bash
set -e

echo "=== 1. نصب پیش‌نیازها و ابزار دانلود سریع ==="
apt-get update -qq
apt-get install -y -qq aria2 git wget

echo "=== 2. نصب ComfyUI ==="
if [ ! -d "/content/ComfyUI" ]; then
    git clone --depth 1 https://github.com/comfyanonymous/ComfyUI.git /content/ComfyUI
fi
cd /content/ComfyUI
pip install -q -r requirements.txt

echo "=== 3. نصب نودهای ضروری (GGUF و VideoHelperSuite برای خروجی MP4) ==="
mkdir -p custom_nodes
cd custom_nodes

if [ ! -d "ComfyUI-GGUF" ]; then
    git clone --depth 1 https://github.com/city96/ComfyUI-GGUF.git
    pip install -q -r ComfyUI-GGUF/requirements.txt
fi

if [ ! -d "ComfyUI-VideoHelperSuite" ]; then
    git clone --depth 1 https://github.com/Kosinkadink/ComfyUI-VideoHelperSuite.git
    pip install -q -r ComfyUI-VideoHelperSuite/requirements.txt
fi

cd /content/ComfyUI

echo "=== 4. دانلود مدل Wan 2.1 1.3B (بهینه برای 15GB VRAM و 12GB RAM) ==="
mkdir -p models/diffusion_models models/text_encoders models/vae

# مدل اصلی ویدیو (FP16 سبک - حدود 2.8 گیگ)
aria2c -x 16 -s 16 -k 1M -c \
  "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/diffusion_models/wan2.1_t2v_1.3B_fp16.safetensors" \
  -d models/diffusion_models -o wan2.1_t2v_1.3B_fp16.safetensors

# تکست انکودر فشرده (FP8 برای جلوگیری از کرش رم 12 گیگی کولب)
aria2c -x 16 -s 16 -k 1M -c \
  "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/text_encoders/umt5_xxl_fp8_e4m3fn_scaled.safetensors" \
  -d models/text_encoders -o umt5_xxl_fp8_e4m3fn_scaled.safetensors

# فایل VAE
aria2c -x 16 -s 16 -k 1M -c \
  "https://huggingface.co/Comfy-Org/Wan_2.1_ComfyUI_repackaged/resolve/main/split_files/vae/wan_2.1_vae.safetensors" \
  -d models/vae -o wan_2.1_vae.safetensors

echo "=== 5. کپی کردن ورک‌فلوهای اختصاصی شما از ریپو ==="
mkdir -p user/default/workflows
if [ -d "/content/repo/workflows" ]; then
    cp -r /content/repo/workflows/* user/default/workflows/ 2>/dev/null || true
fi

echo "=== 6. دانلود Cloudflare Tunnel ==="
if [ ! -f "/content/cloudflared" ]; then
    wget -q https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64 -O /content/cloudflared
    chmod +x /content/cloudflared
fi

echo "=== نصب با موفقیت کامل شد! ==="
