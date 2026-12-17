# config.py — تنظیمات از طریق متغیرهای محیطی (Environment Variables)
# هیچ توکن یا کلید محرمانه‌ای داخل کد نگه‌داری نمی‌شود.
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))


def _required(name):
    value = (os.getenv(name) or "").strip()
    if not value:
        print(f"[config] ❌ متغیر محیطی {name} تنظیم نشده است.", file=sys.stderr)
        sys.exit(1)
    return value


def _admin_ids(raw):
    ids = []
    for part in raw.replace(" ", "").split(","):
        if part.isdigit():
            ids.append(int(part))
    if not ids:
        print("[config] ❌ ADMIN_IDS باید شامل حداقل یک آیدی عددی باشد.", file=sys.stderr)
        sys.exit(1)
    return ids


# ---------- Telegram API (از my.telegram.org) ----------
API_ID = int(_required("API_ID"))
API_HASH = _required("API_HASH")

# ---------- ربات‌ها ----------
MANAGER_BOT_TOKEN = _required("MANAGER_BOT_TOKEN")   # ربات فروش/مدیریت (bot.py)
HELPER_BOT_TOKEN = _required("HELPER_BOT_TOKEN")     # ربات پنل اینلاین (helper.py)
BOT_USERNAME = "@" + _required("HELPER_BOT_USERNAME").lstrip("@")

# ---------- ادمین‌ها ----------
ADMIN_IDS = _admin_ids(_required("ADMIN_IDS"))

# ---------- هوش مصنوعی (اختیاری؛ از پنل ادمین هم قابل تنظیم است) ----------
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()

# ---------- ذخیره‌سازی دائمی ----------
# روی Railway یک Volume روی /data مونت کن. محلی: پیش‌فرض همین پوشه پروژه.
DATA_DIR = os.path.abspath(os.getenv("DATA_DIR", ROOT))
os.makedirs(DATA_DIR, exist_ok=True)

CONFIG_FILE = os.path.join(DATA_DIR, "config_data.json")
