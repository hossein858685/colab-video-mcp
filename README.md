# Colab Video Generator + MCP

این ریپوزیتوری برای اجرای تک‌کلیکه **ComfyUI** با مدل سبک **Wan 2.1 (1.3B)** روی پلن رایگان گوگل کولب (T4)، ذخیره‌ی خودکار خروجی‌ها در **Google Drive** و اتصال به ایجنت از طریق **Cloudflare Tunnel + MCP** ساخته شده است.

## شروع سریع

برای شروع هر سشن جدید در گوگل کولب، روی دکمه زیر کلیک کنید و سپس از منوی بالا **Runtime > Run all** را بزنید:

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/hossein858685/colab-video-mcp/blob/main/run.ipynb)

## تنظیمات MCP برای اتصال به ایجنت

پس از اجرای سلول سوم، لینک `trycloudflare.com` چاپ شده را در فایل تنظیمات MCP ایجنت خود قرار دهید:

```json
{
  "mcpServers": {
    "comfyui": {
      "command": "uvx",
      "args": ["comfyui-mcp-server"],
      "env": {
        "COMFYUI_URL": "https://PASTE-YOUR-LINK-HERE.trycloudflare.com"
      }
    }
  }
}
```

## پوشه `workflows`
فایل‌های JSON ورک‌فلوهای ComfyUI خودتان را در پوشه `workflows/` قرار دهید تا در هر سشن به صورت خودکار داخل ComfyUI کپی شوند.

## مهارت‌های ایجنت (`.agents/skills/`)

این ریپازیتوری شامل یک کتابخانه کامل از مهارت‌های تخصصی (Antigravity Skills) و راهنمای `AGENTS.md` است که به محض باز کردن ریپازیتوری به صورت خودکار شناسایی می‌شوند:

| ترتیب | مهارت | کاربرد |
| :---: | :--- | :--- |
| ۱ | [`short-form-hook-director`](.agents/skills/short-form-hook-director/SKILL.md) | طراحی قلاب ۳ ثانیه اول (Hook)، ساختار بیت‌ها، نرخ کلمات نریشن (`۲–۳ کلمه/ثانیه`) و مناطق امن عمودی 9:16 |
| ۲ | [`reference-style-analyzer`](.agents/skills/reference-style-analyzer/SKILL.md) | آنالیز ویدیو و تصاویر رفرنس و استخراج `style_bible.md` (پالت رنگ، نور، لنز، ریتم تدوین و حرکت دوربین) |
| ۳ | [`audio-to-shotlist`](.agents/skills/audio-to-shotlist/SKILL.md) | آنالیز صدا، محاسبه دقیق مدت‌زمان هر شات و تعداد فریم مجاز Wan 2.1 (`4n + 1` در 16fps) + اسکریپت `analyze_audio.py` |
| ۴ | [`first-frame-and-i2v-prompts`](.agents/skills/first-frame-and-i2v-prompts/SKILL.md) | نوشتن پرامپت تصویر فریم اول (Stage A)، پرامپت حرکت I2V (Stage B)، نسخه T2V (Stage C) و کنترل حرفه‌ای دوربین در Wan 2.1 |
| ۵ | [`colab-video-operator`](.agents/skills/colab-video-operator/SKILL.md) | کار با همین ویدیوساز (Colab T4 + ComfyUI + Wan 2.1 + MCP)، جلوگیری از OOM، نکات بهینه‌سازی سرعت (TeaCache/SageAttention) و عیب‌یابی |
| ۶ | [`video-continuity-and-assembly`](.agents/skills/video-continuity-and-assembly/SKILL.md) | ساخت تکه‌تکه و یکپارچه ویدیو، حفظ پیوستگی تصویر/رنگ/جهت حرکت، زنجیره‌سازی فریم آخر به اول و کنترل کیفیت (QA) |
| ۷ | [`sound-design-and-sfx`](.agents/skills/sound-design-and-sfx/SKILL.md) | طراحی صدا، لایه‌بندی آمبیانس، افکت‌های whoosh/riser/impact، ادیت J-cut/L-cut و میکس دقیق زمانی با `ffmpeg` |
| ۸ | [`captions-and-rtl-subtitles`](.agents/skills/captions-and-rtl-subtitles/SKILL.md) | استایل و سوزاندن زیرنویس حرفه‌ای و کارائوکه (ASS) در منطقه امن 9:16 با پشتیبانی صحیح از فارسی و راست‌به‌چپ (RTL) |
| ۹ | [`final-render-mastering`](.agents/skills/final-render-mastering/SKILL.md) | نرمال‌سازی، اتصال کلیپ‌ها با `ffmpeg`، اصلاح رنگ و گرین یکپارچه، مسترینگ صدا (`-14 LUFS`) و خروجی نهایی 1080p |
| ۱۰ | [`telegram-video-delivery`](.agents/skills/telegram-video-delivery/SKILL.md) | ارسال خروجی نهایی از طریق ربات تلگرام (تا ۵۰ مگابایت روی `api.telegram.org` و تا **۲ گیگابایت** با Local Bot API Server / `TELEGRAM_API_BASE`) + اسکریپت `send_telegram_video.py` |

### نکته مهم درباره اسکریپت آنالیز صدا
```bash
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py path/to/audio.mp3 \
  --aspect 9:16 --output shotlist_draft.json
```

