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
