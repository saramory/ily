"""backup_restore.py — بکاپ و بازیابی کامل Nova Self

محتوای بکاپ (یک فایل zip):
  • database_users/      → دیتابیس هر کاربر: موجودی، سلف فعال، سشن‌ها، تنظیمات ادمین (کلید/مدل/پرامپت هوش مصنوعی، کارت و...)
  • database_channels/   → ادمین‌ها و کانال‌های جوین اجباری
  • database_products/   → محصولات
  • config_data.json     → تنظیمات همهٔ سلف‌ها (ساعت، منشی، ریکت، لیست‌ها، بنرها و...)
"""
import json
import os
import shutil
import sqlite3
import tempfile
import time
import zipfile

import config

DATA_DIR = config.DATA_DIR
BACKUP_DIRS = ("database_users", "database_channels", "database_products")
CONFIG_NAME = os.path.basename(config.CONFIG_FILE)  # config_data.json
MANIFEST = "manifest.json"
MARKER = "nova-self-backup"
MAX_UNCOMPRESSED = 500 * 1024 * 1024  # 500MB
PRE_RESTORE_DIR = os.path.join(DATA_DIR, "backups_pre_restore")


class BackupError(Exception):
    pass


def _snapshot_db(src, dst):
    """کپی سازگار یک دیتابیس sqlite (حتی وقتی سلف‌ها دارند روی آن می‌نویسند)."""
    try:
        s = sqlite3.connect(src, timeout=30)
        d = sqlite3.connect(dst)
        with d:
            s.backup(d)
        d.close()
        s.close()
    except sqlite3.Error:
        shutil.copy2(src, dst)


def create_backup(out_path):
    """بکاپ می‌سازد و خلاصهٔ محتوا را برمی‌گرداند."""
    counts = {name: 0 for name in BACKUP_DIRS}
    has_config = False
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for name in BACKUP_DIRS:
                folder = os.path.join(DATA_DIR, name)
                if not os.path.isdir(folder):
                    continue
                for fn in sorted(os.listdir(folder)):
                    src = os.path.join(folder, fn)
                    if not os.path.isfile(src) or fn.endswith(("-wal", "-shm", "-journal")):
                        continue
                    if fn.endswith(".db"):
                        snap = os.path.join(tmp, f"{name}__{fn}")
                        _snapshot_db(src, snap)
                        zf.write(snap, f"{name}/{fn}")
                    else:
                        zf.write(src, f"{name}/{fn}")
                    counts[name] += 1
            cfg = os.path.join(DATA_DIR, CONFIG_NAME)
            if os.path.isfile(cfg):
                zf.write(cfg, CONFIG_NAME)
                has_config = True
            zf.writestr(MANIFEST, json.dumps({
                "type": MARKER,
                "version": 1,
                "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                "counts": counts,
                "has_config": has_config,
            }, ensure_ascii=False, indent=2))
    return {"counts": counts, "has_config": has_config}


def _safe_name(name):
    if name.startswith("/") or "\\" in name or ".." in name.split("/"):
        return False
    return name == CONFIG_NAME or name == MANIFEST or any(name.startswith(d + "/") for d in BACKUP_DIRS)


def validate_backup(zip_path):
    """فایل را بررسی می‌کند؛ در صورت مشکل BackupError می‌دهد."""
    if not zipfile.is_zipfile(zip_path):
        raise BackupError("فایل ارسالی zip معتبر نیست.")
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        if MANIFEST not in names:
            raise BackupError("این فایل بکاپ Nova Self نیست (manifest پیدا نشد).")
        try:
            manifest = json.loads(zf.read(MANIFEST).decode("utf-8"))
        except Exception:
            raise BackupError("manifest بکاپ خراب است.")
        if manifest.get("type") != MARKER:
            raise BackupError("این فایل بکاپ Nova Self نیست.")
        total = 0
        for info in zf.infolist():
            if info.is_dir():
                continue
            if not _safe_name(info.filename):
                raise BackupError(f"مسیر غیرمجاز داخل بکاپ: {info.filename}")
            total += info.file_size
        if total > MAX_UNCOMPRESSED:
            raise BackupError("حجم بکاپ بیش از حد مجاز است.")
        if not any(n.startswith("database_users/") for n in names) and CONFIG_NAME not in names:
            raise BackupError("بکاپ خالی است.")
    return manifest


def restore_backup(zip_path):
    """بکاپ را جایگزین دیتای فعلی می‌کند. قبل از آن از وضعیت فعلی یک بکاپ ایمنی می‌گیرد."""
    manifest = validate_backup(zip_path)

    os.makedirs(PRE_RESTORE_DIR, exist_ok=True)
    safety = os.path.join(PRE_RESTORE_DIR, f"before_restore_{time.strftime('%Y%m%d_%H%M%S')}.zip")
    create_backup(safety)
    # فقط ۵ بکاپ ایمنی آخر نگه داشته شود
    old = sorted(f for f in os.listdir(PRE_RESTORE_DIR) if f.endswith(".zip"))
    for f in old[:-5]:
        try:
            os.remove(os.path.join(PRE_RESTORE_DIR, f))
        except OSError:
            pass

    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(zip_path) as zf:
            for info in zf.infolist():
                if info.is_dir() or info.filename == MANIFEST:
                    continue
                dest = os.path.join(tmp, info.filename)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with zf.open(info) as s, open(dest, "wb") as d:
                    shutil.copyfileobj(s, d)

        restored = {}
        for name in BACKUP_DIRS:
            src = os.path.join(tmp, name)
            if not os.path.isdir(src):
                continue
            target = os.path.join(DATA_DIR, name)
            os.makedirs(target, exist_ok=True)
            for fn in os.listdir(target):
                p = os.path.join(target, fn)
                if os.path.isfile(p):
                    os.remove(p)
            n = 0
            for fn in os.listdir(src):
                shutil.move(os.path.join(src, fn), os.path.join(target, fn))
                n += 1
            restored[name] = n

        cfg_src = os.path.join(tmp, CONFIG_NAME)
        cfg_restored = False
        if os.path.isfile(cfg_src):
            tmp_target = os.path.join(DATA_DIR, CONFIG_NAME + ".restore.tmp")
            shutil.copy2(cfg_src, tmp_target)
            os.replace(tmp_target, os.path.join(DATA_DIR, CONFIG_NAME))
            cfg_restored = True

    return {"created": manifest.get("created", "?"), "restored": restored, "config": cfg_restored, "safety": safety}
