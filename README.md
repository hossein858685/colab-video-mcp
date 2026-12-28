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
| ۱ | [`reference-style-analyzer`](.agents/skills/reference-style-analyzer/SKILL.md) | آنالیز ویدیو و تصاویر رفرنس و استخراج `style_bible.md` (پالت رنگ، نور، لنز، ریتم تدوین و حرکت دوربین) |
| ۲ | [`audio-to-shotlist`](.agents/skills/audio-to-shotlist/SKILL.md) | آنالیز صدا، محاسبه دقیق مدت‌زمان هر شات و تعداد فریم مجاز Wan 2.1 (`4n + 1` در 16fps) + اسکریپت `analyze_audio.py` |
| ۳ | [`first-frame-and-i2v-prompts`](.agents/skills/first-frame-and-i2v-prompts/SKILL.md) | نوشتن پرامپت تصویر فریم اول (Stage A)، پرامپت حرکت I2V (Stage B) و نسخه سازگار با T2V پیش‌فرض (Stage C) |
| ۴ | [`colab-video-operator`](.agents/skills/colab-video-operator/SKILL.md) | کار با همین ویدیوساز (Colab T4 + ComfyUI + Wan 2.1 + MCP)، جلوگیری از OOM، مدیریت صف و عیب‌یابی |
| ۵ | [`video-continuity-and-assembly`](.agents/skills/video-continuity-and-assembly/SKILL.md) | ساخت تکه‌تکه و یکپارچه ویدیو، حفظ پیوستگی تصویر/رنگ/جهت حرکت، زنجیره‌سازی فریم آخر به اول و کنترل کیفیت (QA) |
| ۶ | [`final-render-mastering`](.agents/skills/final-render-mastering/SKILL.md) | نرمال‌سازی، اتصال کلیپ‌ها با `ffmpeg`، اصلاح رنگ و گرین یکپارچه، مسترینگ صدا (`-14 LUFS`) و خروجی نهایی 1080p |
| ۷ | [`telegram-video-delivery`](.agents/skills/telegram-video-delivery/SKILL.md) | ارسال خروجی نهایی از طریق ربات تلگرام (تا ۵۰ مگابایت روی `api.telegram.org` و تا **۲ گیگابایت** با Local Bot API Server / `TELEGRAM_API_BASE`) + اسکریپت `send_telegram_video.py` |

### نکته مهم درباره اسکریپت آنالیز صدا
```bash
python3 .agents/skills/audio-to-shotlist/scripts/analyze_audio.py path/to/audio.mp3 \
  --aspect 9:16 --output shotlist_draft.json
```

