# Colab Video Generator + MCP

این ریپوزیتوری برای اجرای بهینه و تک‌کلیکه **ComfyUI** با مدل‌های سبک **Wan 2.1 T2V (1.3B FP16)** و پروفایل اختیاری **Wan 2.2 TI2V-5B GGUF** (پشتیبانی همزمان از **T2V + I2V**) روی پلن رایگان گوگل کولب (**Tesla T4**)، ذخیره‌سازی خودکار خروجی‌ها در **Google Drive** و اتصال به ایجنت از طریق **Cloudflare Tunnel + MCP** ساخته شده است.

## شروع سریع

روی دکمه زیر کلیک کنید، در سلول اول پروفایل مدل دلخواه را انتخاب کنید و سپس **Runtime > Run all** را بزنید:

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hossein858685/colab-video-mcp/blob/main/run.ipynb)

### قابلیت‌های کلیدی نسخه بهینه‌شده
- **پشتیبانی از دو پروفایل مدل** از طریق فرم سلول ۱ نوت‌بوک یا متغیر `MODEL_PROFILE`:
  - `wan21_1.3b` *(پیش‌فرض)* — سریع‌ترین و ایمن‌ترین گزینه T2V روی T4 رایگان
  - `wan22_ti2v_5b_gguf` — مدل ترکیبی **Text-to-Video + Image-to-Video** (`Q4_K_M` با حجم **3.43 GB** یا `Q6_K` با حجم 4.21 GB)
  - `both` — نصب همزمان هر دو پروفایل
- **بهینه‌سازی حافظه رم ۱۲ گیگ کولب و GPU T4 (Turing `sm_75`):** استفاده پیش‌فرض از `umt5-xxl-encoder-Q5_K_M.gguf` به‌جای FP8 (۶.۷۴ GB)، تنظیم `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` و `--vram-headroom` (سازگار با DynamicVRAM جدید ComfyUI).
- **بدون Deadlock و با Health Check واقعی:** لاگ‌های ComfyUI و `cloudflared` مستقیم در `/content/comfyui.log` و `/content/cloudflared.log` نوشته می‌شوند و اسکریپت به‌جای `sleep` ثابت، `/system_stats` را بررسی می‌کند.
- **کش اختیاری در Google Drive (`CACHE_MODELS_DRIVE=True`):** فایل‌های مدل یک‌بار از درایو به SSD محلی `/content` کپی می‌شوند تا سرعت رندر افت نکند.
- **نصب خودکار `ffmpeg` و فونت فارسی `Vazirmatn v33.003`** برای زیرنویس‌های RTL.

## تنظیمات MCP برای اتصال به ایجنت

پس از اجرای سلول سوم، لینک `trycloudflare.com` چاپ شده را در یکی از سرورهای MCP زیر قرار دهید *(این لینک عمومی و بدون رمز است؛ فقط نزد خودتان نگه دارید)*:

### گزینه ۱ — `artokun/comfyui-mcp` (پرامکانات، npm)
```json
{
  "mcpServers": {
    "comfyui": {
      "command": "npx",
      "args": ["-y", "comfyui-mcp@latest", "--comfyui-url", "https://PASTE-YOUR-LINK-HERE.trycloudflare.com"]
    }
  }
}
```
*(اگر Tool Search در ایجنت خاموش است، فلگ `"--compact"` را برای کاهش شدید مصرف توکن اضافه کنید.)*

### گزینه ۲ — `Comfy-Org/comfy-mcp` (سرور رسمی، نیازمند `comfy-cli>=1.14.0`)
```json
{
  "mcpServers": {
    "comfy-mcp": {
      "command": "comfy-mcp",
      "env": {
        "COMFYUI_URL": "https://PASTE-YOUR-LINK-HERE.trycloudflare.com",
        "COMFY_LOCAL_URL": "https://PASTE-YOUR-LINK-HERE.trycloudflare.com"
      }
    }
  }
}
```
*(مقداردهی **هر دو** متغیر `COMFYUI_URL` و `COMFY_LOCAL_URL` ضروری است تا ابزارهای بررسی نود مثل `/object_info` هم از طریق تانل کار کنند.)*

## پوشه `workflows/`

۳ ورک‌فلو آماده (API Format) در ریپو قرار دارد و به‌صورت خودکار در ComfyUI کپی می‌شوند. جزئیات و قوانین جفت‌سازی VAE در [`workflows/README.md`](workflows/README.md) موجود است:

- [`wan21_t2v_1.3b_gguf_api.json`](workflows/wan21_t2v_1.3b_gguf_api.json) — پیش‌فرض T2V
- [`wan22_ti2v_5b_gguf_t2v_api.json`](workflows/wan22_ti2v_5b_gguf_t2v_api.json) — Wan 2.2 TI2V-5B در حالت T2V
- [`wan22_ti2v_5b_gguf_i2v_api.json`](workflows/wan22_ti2v_5b_gguf_i2v_api.json) — Wan 2.2 TI2V-5B در حالت I2V واقعی

## مهارت‌های ایجنت (`.agents/skills/`)

این ریپازیتوری شامل ۱۰ مهارت تخصصی (Antigravity Skills) و راهنمای [`AGENTS.md`](AGENTS.md) است:

| ترتیب | مهارت | کاربرد |
| :---: | :--- | :--- |
| ۱ | [`short-form-hook-director`](.agents/skills/short-form-hook-director/SKILL.md) | طراحی قلاب ۳ ثانیه اول با ۱۰ محرک روانشناختی، قاعده Stop-Scroll + Retention و کتابخانه ۳۰ فرمول EN/FA در [`references/hook-formulas.md`](.agents/skills/short-form-hook-director/references/hook-formulas.md) |
| ۲ | [`reference-style-analyzer`](.agents/skills/reference-style-analyzer/SKILL.md) | آنالیز ویدیو و تصاویر رفرنس و استخراج `style_bible.md` (پالت رنگ، نور، لنز، ریتم تدوین و حرکت دوربین) |
| ۳ | [`audio-to-shotlist`](.agents/skills/audio-to-shotlist/SKILL.md) | آنالیز صدا (`--mode auto\|silence\|music` و `--highpass 80`)، محاسبه مدت شات و فریم‌های مجاز Wan (`4n + 1`) + اسکریپت `analyze_audio.py` |
| ۴ | [`first-frame-and-i2v-prompts`](.agents/skills/first-frame-and-i2v-prompts/SKILL.md) | پرامپت فریم اول (Stage A)، مسیر حرکت کوتاه ۲۰–۵۰ کلمه‌ای I2V با قفل جهت (Stage B) و نسخه T2V (Stage C) |
| ۵ | [`colab-video-operator`](.agents/skills/colab-video-operator/SKILL.md) | اجرای امن روی Colab T4 (`sm_75`)، DynamicVRAM، بازیابی صف (`/interrupt`/`/free`)، خطاهای ساختاریافته و امنیت تانل/MCP |
| ۶ | [`video-continuity-and-assembly`](.agents/skills/video-continuity-and-assembly/SKILL.md) | معماری Scene/Segment، منع `extracted` برای صحنه‌های کاراکتر، Contact Sheet و چک‌لیست QA |
| ۷ | [`sound-design-and-sfx`](.agents/skills/sound-design-and-sfx/SKILL.md) | ساخت افکت بدون کپی‌رایت با `make_sfx.py`، تراز اوج (`peak_offset_ms`)، کالیبراسیون صدا و J/L-cut |
| ۸ | [`captions-and-rtl-subtitles`](.agents/skills/captions-and-rtl-subtitles/SKILL.md) | استاندارد خوانایی موبایل (`≤17 cps`)، اعتبارسنج `check_captions.py`، فارسی RTL و fallback بدون `libass` |
| ۹ | [`final-render-mastering`](.agents/skills/final-render-mastering/SKILL.md) | نرمال‌سازی، Two-Pass `loudnorm` (`-14 LUFS`) و گیت QA خودکار + Contact Sheet ۴×۳ با `qa_video.py` |
| ۱۰ | [`telegram-video-delivery`](.agents/skills/telegram-video-delivery/SKILL.md) | ارسال خروجی نهایی از طریق ربات تلگرام (تا ۵۰ MB روی `api.telegram.org` و تا **۲ گیگابایت** با Local Bot API Server؛ توکن مخفی از طریق stdin) |

### ۵ اسکریپت آماده (بدون نیاز به پکیج اضافه و بدون API Key)
```bash
# ۱) تبدیل صدا به شات‌لیست Wan (4n+1)
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py audio.mp3 --mode auto --aspect 9:16 --output shotlist.json

# ۲) ساخت افکت‌های صوتی بدون کپی‌رایت + sfx-manifest.json (peak_offset_ms)
python3 .agents/skills/sound-design-and-sfx/scripts/make_sfx.py all --out-dir sfx

# ۳) بررسی خوانایی و RTL زیرنویس قبل از سوزاندن
python3 .agents/skills/captions-and-rtl-subtitles/scripts/check_captions.py captions.ass --fps 30

# ۴) گیت QA نهایی (فریم سیاه/منجمد/سکوت، LUFS/dBTP و Contact Sheet 4x3)
python3 .agents/skills/final-render-mastering/scripts/qa_video.py final/master_1080p.mp4 --contact-sheet final/qa_grid.jpg

# ۵) ارسال امن ویدیوی نهایی با ربات تلگرام
python3 .agents/skills/telegram-video-delivery/scripts/send_telegram_video.py final/master_1080p.mp4 --auto-thumb
```
