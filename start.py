"""
start.py — نقطه ورود Railway
دو سرویس را کنار هم اجرا و در صورت کرش خودکار ری‌استارت می‌کند:
  • bot.py     → ربات فروش/مدیریت (و اجرای سلف‌ها)
  • helper.py  → ربات پنل اینلاین
"""
import os
import signal
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
os.chdir(ROOT)

import config  # noqa: E402  (اگر متغیری کم باشد همین‌جا با پیام واضح خارج می‌شود)

DATA_DIR = config.DATA_DIR
DB_DIRS = ("database_users", "database_channels", "database_products")
SERVICES = {"manager": "bot.py", "helper": "helper.py"}
LOG_LIMIT = 10 * 1024 * 1024  # 10MB


def prepare_storage():
    """پوشه‌های دیتابیس را روی Volume نگه می‌دارد (symlink) تا با هر دیپلوی پاک نشوند."""
    if os.path.abspath(DATA_DIR) != ROOT:
        for name in DB_DIRS:
            target = os.path.join(DATA_DIR, name)
            link = os.path.join(ROOT, name)
            os.makedirs(target, exist_ok=True)
            if os.path.islink(link):
                if os.path.realpath(link) == os.path.realpath(target):
                    continue
                os.remove(link)
            elif os.path.isdir(link):
                # پوشه واقعی (احتمالاً خالی) را جایگزین کن؛ اگر داده داشت منتقلش کن
                for item in os.listdir(link):
                    dst = os.path.join(target, item)
                    if not os.path.exists(dst):
                        os.replace(os.path.join(link, item), dst)
                try:
                    os.rmdir(link)
                except OSError:
                    pass
            os.symlink(target, link)
    else:
        for name in DB_DIRS:
            os.makedirs(os.path.join(ROOT, name), exist_ok=True)

    # لاگ سلف‌ها بی‌نهایت بزرگ نشود
    log_path = os.path.join(DATA_DIR, "self_debug.log")
    try:
        if os.path.getsize(log_path) > LOG_LIMIT:
            open(log_path, "w").close()
    except OSError:
        pass

    if os.getenv("RAILWAY_ENVIRONMENT") and not os.path.ismount(DATA_DIR):
        print(
            "⚠️  هشدار: DATA_DIR روی Volume نیست! دیتابیس‌ها و سشن‌ها با هر دیپلوی پاک می‌شوند.\n"
            f"    یک Volume بساز و Mount Path را روی {DATA_DIR} بگذار.",
            flush=True,
        )


def main():
    prepare_storage()
    procs = {}
    state = {name: {"fails": 0, "started": 0.0, "next": 0.0} for name in SERVICES}
    stopping = False

    def shutdown(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)

    print(f"🚀 Nova Self starting — data dir: {DATA_DIR}", flush=True)

    while not stopping:
        now = time.time()
        for name, script in SERVICES.items():
            proc = procs.get(name)
            st = state[name]
            if proc is None:
                if now >= st["next"]:
                    print(f"▶️  starting {name} ({script})", flush=True)
                    procs[name] = subprocess.Popen([sys.executable, "-u", script], cwd=ROOT)
                    st["started"] = now
            elif proc.poll() is not None:
                ran = now - st["started"]
                st["fails"] = 0 if ran > 120 else st["fails"] + 1
                delay = min(60, 2 ** st["fails"])
                st["next"] = now + delay
                print(f"💥 {name} exited with code {proc.returncode} — restart in {delay}s", flush=True)
                procs[name] = None
        time.sleep(2)

    print("🛑 shutting down...", flush=True)
    for proc in procs.values():
        if proc and proc.poll() is None:
            proc.terminate()
    deadline = time.time() + 10
    for proc in procs.values():
        if proc:
            try:
                proc.wait(timeout=max(0.1, deadline - time.time()))
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
