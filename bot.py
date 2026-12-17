import asyncio
import os
import sqlite3
import re
import time
import glob
import sys
import subprocess
import random
import tempfile
from telethon import TelegramClient, events, Button
from telethon.sessions import StringSession
from telethon.errors import (
    SessionPasswordNeededError,
    PhoneCodeInvalidError,
    RPCError,
    UserNotParticipantError,
)
from telethon.tl.types import ReactionEmoji
from telethon.tl.functions.channels import GetParticipantRequest
from telethon.tl.functions.messages import SendReactionRequest
from google import genai
from google.genai import types

# ---------- تنظیمات اصلی (از متغیرهای محیطی؛ config.py) ----------
import config
import backup_restore

API_ID = config.API_ID
API_HASH = config.API_HASH
BOT_TOKEN = config.MANAGER_BOT_TOKEN

PRIMARY_ADMINS = config.ADMIN_IDS
ADMIN_ID = PRIMARY_ADMINS[0]

BOT_IMAGE_PATH = "bot.jpg"
SELF_PRICE = 48
REFERRAL_REWARD = 25
# ---------- ---------- ----------

if not os.path.exists("database_users"):
    os.makedirs("database_users")
if not os.path.exists("database_channels"):
    os.makedirs("database_channels")
if not os.path.exists("database_products"):
    os.makedirs("database_products")


def cbtn(text, data=None, url=None, style="primary"):
    """سیستم ایجاد دکمه‌های شیشه‌ای رنگی در تلتون"""
    if url:
        try:
            return Button.url(text, url, style=style)
        except TypeError:
            return Button.url(text, url)
    try:
        return Button.inline(text, data, style=style)
    except TypeError:
        return Button.inline(text, data)


# ---------- توابع دیتابیس مشترک و ادمین‌ها ----------
def get_channel_db():
    return sqlite3.connect("database_channels/channels.db")


def init_channel_db():
    db = get_channel_db()
    cursor = db.cursor()
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS admins (
            user_id INTEGER PRIMARY KEY
        )"""
    )
    cursor.execute(
        """CREATE TABLE IF NOT EXISTS force_channels (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            channel_id TEXT UNIQUE,
            title TEXT,
            link TEXT
        )"""
    )
    db.commit()
    db.close()


def get_all_admins():
    try:
        db = get_channel_db()
        cursor = db.cursor()
        cursor.execute("SELECT user_id FROM admins")
        result = cursor.fetchall()
        db.close()
        return [int(row[0]) for row in result if row[0] is not None]
    except Exception as e:
        print(f"Error reading admins: {e}")
        return []


def is_admin(user_id):
    if not user_id:
        return False
    try:
        uid = int(user_id)
        if uid in PRIMARY_ADMINS:
            return True
        return uid in get_all_admins()
    except Exception:
        return False


def get_broadcast_admins():
    admins = set(PRIMARY_ADMINS)
    admins.update(get_all_admins())
    return list(admins)


# ---------- توابع جوین اجباری ----------
def add_force_channel(channel_id, title, link):
    db = get_channel_db()
    cursor = db.cursor()
    try:
        cursor.execute(
            "INSERT OR REPLACE INTO force_channels (channel_id, title, link) VALUES (?, ?, ?)",
            (str(channel_id), str(title), str(link)),
        )
        db.commit()
        return True
    except Exception as e:
        print(f"Error adding force channel: {e}")
        return False
    finally:
        db.close()


def remove_force_channel(channel_id):
    db = get_channel_db()
    cursor = db.cursor()
    cursor.execute("DELETE FROM force_channels WHERE channel_id = ? OR id = ?", (str(channel_id), str(channel_id)))
    deleted = cursor.rowcount > 0
    db.commit()
    db.close()
    return deleted


def get_all_force_channels():
    db = get_channel_db()
    cursor = db.cursor()
    cursor.execute("SELECT id, channel_id, title, link FROM force_channels")
    res = cursor.fetchall()
    db.close()
    return res


# ---------- توابع دیتابیس کاربر ----------
def get_user_db(user_id):
    return sqlite3.connect(f"database_users/user_{user_id}.db")


def init_user_db(user_id):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")

    cursor.execute(
        """CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            balance INTEGER DEFAULT 0,
            banned INTEGER DEFAULT 0,
            invited_by INTEGER DEFAULT 0,
            self_start_time INTEGER DEFAULT 0,
            phone_registered TEXT DEFAULT NULL
        )"""
    )
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN self_start_time INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN phone_registered TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass
    try:
        cursor.execute("ALTER TABLE users ADD COLUMN two_step_password TEXT DEFAULT NULL")
    except sqlite3.OperationalError:
        pass

    cursor.execute(
        """CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        )"""
    )

    cursor.execute(
        """CREATE TABLE IF NOT EXISTS self_sessions (
            session_string TEXT,
            sub_type INTEGER,
            is_active INTEGER DEFAULT 1,
            start_time INTEGER DEFAULT 0
        )"""
    )
    try:
        cursor.execute("ALTER TABLE self_sessions ADD COLUMN start_time INTEGER DEFAULT 0")
    except sqlite3.OperationalError:
        pass

    cursor.execute(
        """CREATE TABLE IF NOT EXISTS referrals (
            referrer_id INTEGER,
            referred_id INTEGER PRIMARY KEY,
            reward_claimed INTEGER DEFAULT 0
        )"""
    )

    cursor.execute(
        """INSERT OR IGNORE INTO users (
            user_id, balance, banned, invited_by, self_start_time, phone_registered
        ) VALUES (?, 0, 0, 0, 0, NULL)""",
        (user_id,),
    )
    db.commit()
    return db


def get_setting(user_id, key, default=None):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
    result = cursor.fetchone()
    db.close()
    return result[0] if result else default


def set_setting(user_id, key, value):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
    db.commit()
    db.close()


def save_self_session(user_id, session_string, sub_type):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("UPDATE self_sessions SET is_active = 0")
    cursor.execute(
        "INSERT INTO self_sessions (session_string, sub_type, is_active, start_time) VALUES (?, ?, 1, ?)",
        (session_string, sub_type, int(time.time())),
    )
    db.commit()
    cursor.execute("UPDATE users SET self_start_time = ? WHERE user_id = ?", (int(time.time()), user_id))
    db.commit()
    db.close()


def get_self_session(user_id):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute(
        "SELECT session_string, sub_type, start_time, is_active FROM self_sessions ORDER BY rowid DESC LIMIT 1"
    )
    result = cursor.fetchone()
    db.close()
    return result


def deactivate_self_session(user_id):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("UPDATE self_sessions SET is_active = 0 WHERE is_active = 1")
    db.commit()
    db.close()


def activate_existing_session(user_id):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("UPDATE self_sessions SET is_active = 1")
    db.commit()
    db.close()


def delete_self_session_completely(user_id):
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("DELETE FROM self_sessions")
    cursor.execute("UPDATE users SET self_start_time = 0, phone_registered = NULL WHERE user_id = ?", (user_id,))
    db.commit()
    db.close()


_self_procs = {}


def run_self_py(session_string, sub_type, user_id):
    try:
        command = [sys.executable, "self.py", session_string, str(sub_type), str(user_id)]
        log_path = os.path.join(config.DATA_DIR, "self_debug.log")
        log_file = open(log_path, "a", encoding="utf-8")
        log_file.write(f"\n--- Attempting to run self.py for user {user_id} at {time.strftime('%Y-%m-%d %H:%M:%S')} ---\n")
        log_file.flush()

        process = subprocess.Popen(
            command, start_new_session=True, stdout=log_file, stderr=log_file
        )
        log_file.close()
        _self_procs[user_id] = process
        return process
    except Exception as e:
        print(f"Error executing Popen for user {user_id}: {e}")
        return None


def stop_self_py(user_id):
    try:
        subprocess.run(
            ["pkill", "-f", f"self.py.*{user_id}"],
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        return True
    except subprocess.CalledProcessError:
        return True
    except Exception as e:
        print(f"General Error stopping self.py for user {user_id}: {e}")
        return False


def get_all_active_sessions():
    sessions = []
    for db_file in glob.glob("database_users/user_*.db"):
        try:
            match = re.search(r"user_(\d+)\.db", db_file)
            if match:
                user_id = int(match.group(1))
                db = sqlite3.connect(db_file)
                cursor = db.cursor()
                cursor.execute("SELECT session_string, sub_type FROM self_sessions WHERE is_active = 1")
                result = cursor.fetchone()
                db.close()
                if result:
                    sessions.append((user_id, result[0], result[1]))
        except Exception as e:
            print(f"Error reading session from {db_file}: {e}")
            continue
    return sessions


async def restart_all_selfs():
    sessions = get_all_active_sessions()
    restart_count = 0
    for user_id, session_string, sub_type in sessions:
        stop_self_py(user_id)
        await asyncio.sleep(0.5)
        proc = run_self_py(session_string, sub_type, user_id)
        if proc:
            restart_count += 1
        else:
            print(f"Failed to restart self.py for user {user_id}")
    return restart_count


# ---------- آماده‌سازی سیستم ----------
for adm in PRIMARY_ADMINS:
    init_user_db(adm)
init_channel_db()

bot = TelegramClient(os.path.join(config.DATA_DIR, "bot"), API_ID, API_HASH).start(bot_token=BOT_TOKEN)

user_clients = {}
user_purchase_amount = {}
processed_invoices = set()
active_bets = {}


# ---------- منطق بررسی عضویت اجباری ----------
async def check_force_join(user_id):
    if is_admin(user_id):
        return True, []

    channels = get_all_force_channels()
    if not channels:
        return True, []

    not_joined = []
    for cid_row, ch_identifier, title, link in channels:
        try:
            target = int(ch_identifier) if (ch_identifier.startswith("-100") or ch_identifier.isdigit()) else ch_identifier
            participant = await bot(GetParticipantRequest(channel=target, participant=user_id))
            if not participant:
                not_joined.append((cid_row, title, link))
        except (UserNotParticipantError, RPCError, Exception):
            not_joined.append((cid_row, title, link))

    if not_joined:
        return False, not_joined
    return True, []


def build_force_join_markup(not_joined_channels):
    buttons = []
    for idx, (_, title, link) in enumerate(not_joined_channels, start=1):
        btn_title = f"📢 عضویت در {title}" if title else f"📢 عضویت در چنل {idx}"
        buttons.append([cbtn(btn_title, url=link, style="primary")])
    buttons.append([cbtn("✅ عضو شدم", b"check_force_join_status", style="success")])
    return buttons


# ---------- هوش مصنوعی ----------
chat_histories = {}

# مدل‌هایی که همیشه در لیست هستند (حتی اگر API برنگرداند)
EXTRA_AI_MODELS = [
    "gemini-4-argon",
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-3.1-pro-preview",
    "gemini-3.1-flash-lite",
    "gemini-3-flash-preview",
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
]
_SKIP_MODEL_WORDS = ("embed", "image", "tts", "live", "audio", "transcribe", "translate", "robotics", "nano-banana", "omni")


def get_ai_models(api_key):
    models = []
    try:
        client = genai.Client(api_key=api_key)
        for m in client.models.list():
            name = m.name.replace("models/", "")
            low = name.lower()
            if "gemini" in low and not any(w in low for w in _SKIP_MODEL_WORDS):
                models.append(name)
    except Exception as e:
        print(f"AI Models List Error: {e}")
        if not EXTRA_AI_MODELS:
            return []
    merged = list(dict.fromkeys(EXTRA_AI_MODELS + models))
    # جدیدترین‌ها اول
    def _key(n):
        m = re.search(r"gemini-(\d+(?:\.\d+)?)", n)
        return (-(float(m.group(1)) if m else 0), n)
    merged.sort(key=_key)
    return merged[:60]


def get_complete_system_prompt(user_entity, user_id):
    init_user_db(user_id)
    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("SELECT balance, phone_registered FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    balance = res[0] if res else 0
    phone_registered = res[1] if (res and res[1]) else "ثبت نشده"
    db.close()

    full_name = f"{user_entity.first_name or ''} {user_entity.last_name or ''}".strip() or "ندارد"
    username = f"@{user_entity.username}" if getattr(user_entity, "username", None) else "ندارد"
    is_premium = "بله ⭐" if getattr(user_entity, "premium", False) else "خیر"

    session_data = get_self_session(user_id)
    if session_data:
        status_self = "روشن و فعال ✅" if session_data[3] == 1 else "خاموش/غیرفعال ❌"
    else:
        status_self = "ثبت نشده و ندارد ⚠️"

    total_hours = balance // 2
    days = total_hours // 24
    hours = total_hours % 24

    bot_enabled = "روشن" if get_setting(ADMIN_ID, "bot_enabled", "1") == "1" else "خاموش"
    card_number = get_setting(ADMIN_ID, "card_number", "تنظیم نشده")
    card_holder = get_setting(ADMIN_ID, "card_holder", "تنظیم نشده")

    custom_base = get_setting(
        ADMIN_ID,
        "gemini_prompt",
        "تو یک دستیار هوشمند و توانمند تلگرام هستی.\nزیاد پرحرفی نکن و مختصر، مفید و کاربردی پاسخ بده. لازم نیست هر بار سلام یا تعارف کنی؛ مستقیم برو سر اصل مطلب. چت‌های قبلی را در نظر داشته باش."
    )

    return f"""{custom_base}

مشخصات کامل کاربر در تلگرام:
• آیدی عددی (User ID): {user_entity.id}
• نام و نام خانوادگی: {full_name}
• یوزرنیم: {username}
• موجودی الماس داخل ربات: {balance} الماس
• شماره ثبت شده کاربر: {phone_registered}
• تلگرام پریمیوم: {is_premium}
• وضعیت سلف کاربر: {status_self}
• اعتبار باقی‌مانده سلف بر اساس الماس: {days} روز و {hours} ساعت

اطلاعات و قوانین کلی متصل به ربات:
• هزینه فعال‌سازی سلف: {SELF_PRICE} الماس[span_0](start_span)[span_0](end_span)
• نرخ خرید الماس: هر 1 الماس = 25 تومان (محاسبه: الماس ضربدر 25)
• پاداش دعوت از دوستان (رفرال): {REFERRAL_REWARD} الماس به ازای هر ورود
• وضعیت فعلی کل ربات: {bot_enabled}
• شماره کارت ربات جهت واریز: {card_number} (به نام: {card_holder})
• امکانات سلف: قرار دادن ساعت روی بیو و اسم با فونت مختلف، پاسخ خودکار، ضد دیلیت، منشی هوشمند، دو زبانه بودن و...

دستورالعمل ساخت دکمه‌های شیشه‌ای برای هدایت کاربر:
هر زمان کاربر درباره نحوه انجام کاری پرسید یا راهنمایی خواست، در پایان پیام پاسخ، برچسب‌های زیر را برای ساخت دکمه اضافه کن:
- اگر درباره فعال‌سازی یا مدیریت سلف پرسید: [BTN:🤖 مدیریت سلف|manage_self]
- اگر الماس کم داشت یا درباره شارژ و خرید الماس پرسید: [BTN:💎 خرید الماس|buy_balance_menu]
- اگر درباره حساب خودش، مشخصات یا شماره‌اش پرسید: [BTN:👤 حساب کاربری|user_account]
- اگر پرسید سلف چیه یا توضیح بیشتر خواست: [BTN:❓ سلف چیست|what_is_self]
- اگر مشکل داشت یا پشتیبانی خواست: [BTN:👨‍💻 پشتیبانی|url:https://t.me/Uye_R]
می‌توانی یک یا چند برچسب دکمه در انتهای پاسخ بگذاری."""


async def generate_ai_response(prompt_text, user_entity, user_id):
    api_key = get_setting(ADMIN_ID, "gemini_api_key", "")
    if not api_key:
        return "⚠️ کلید Gemini API هنوز در پنل مدیریت ربات تنظیم نشده است.", []

    model_name = get_setting(ADMIN_ID, "gemini_model", "gemini-3.8-flash")
    system_instruction = get_complete_system_prompt(user_entity, user_id)

    if user_id not in chat_histories:
        chat_histories[user_id] = []

    history = chat_histories[user_id]
    conversation_context = ""
    for msg in history[-6:]:
        conversation_context += f"{msg['role']}: {msg['text']}\n"
    conversation_context += f"user: {prompt_text}\nassistant:"

    try:
        client = genai.Client(api_key=api_key)
        response = await asyncio.to_thread(
            client.models.generate_content,
            model=model_name,
            contents=conversation_context,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7
            )
        )
        reply = response.text or "پاسخی دریافت نشد."

        history.append({"role": "user", "text": prompt_text})
        history.append({"role": "assistant", "text": reply})
        if len(history) > 12:
            chat_histories[user_id] = history[-12:]

        buttons = []
        btn_matches = re.findall(r"\[BTN:(.*?)\|(.*?)\]", reply)
        clean_text = re.sub(r"\[BTN:.*?\|.*?\]", "", reply).strip()

        for btn_text, btn_action in btn_matches:
            if btn_action.startswith("url:"):
                buttons.append([cbtn(btn_text, url=btn_action.replace("url:", "").strip(), style="primary")])
            else:
                buttons.append([cbtn(btn_text, btn_action.strip().encode(), style="success")])

        return clean_text, buttons
    except Exception as e:
        return f"❌ خطای هوش مصنوعی: {e}", []


def main_menu_buttons(user_id):
    return [
        [cbtn("🤖 مدیریت سلف", b"manage_self", style="success")],
        [cbtn("الماس رایگان", b"free_diamond", style="primary"), cbtn("حساب کاربری", b"user_account", style="primary")],
        [cbtn("خرید الماس", b"buy_balance_menu", style="success")],
        [cbtn("پشتیبانی", url="https://t.me/Uye_R", style="primary"), cbtn("چنل", url="https://t.me/sellfnova", style="primary")],
        [cbtn("سلف چیست", b"what_is_self", style="primary")],
    ]


def code_keypad_buttons():
    return [
        [cbtn("1", b"code_digit_1", style="primary"), cbtn("2", b"code_digit_2", style="primary"), cbtn("3", b"code_digit_3", style="primary")],
        [cbtn("4", b"code_digit_4", style="primary"), cbtn("5", b"code_digit_5", style="primary"), cbtn("6", b"code_digit_6", style="primary")],
        [cbtn("7", b"code_digit_7", style="primary"), cbtn("8", b"code_digit_8", style="primary"), cbtn("9", b"code_digit_9", style="primary")],
        [cbtn("پاک کردن", b"code_clear", style="danger"), cbtn("0", b"code_digit_0", style="primary")],
        [cbtn("تایید کد", b"code_submit", style="success")],
        [cbtn("بازگشت", b"back_to_phone", style="danger")],
    ]


def code_keypad_text(code):
    shown = code if code else "—"
    return f"""📲 کد ورود را وارد کنید:
کد وارد شده:
{shown}"""


async def submit_login_code(user_id, code, respond):
    state = user_clients.get(user_id)
    if not state or state.get("step") != "code":
        return
    try:
        await state["client"].sign_in(state["phone"], code)
        if state.get("timer"):
            state["timer"].cancel()
        await handle_login_success(user_id, state["sub_type"])
    except SessionPasswordNeededError:
        if state.get("timer"):
            state["timer"].cancel()
        state["step"] = "password"
        await respond("رمز دو مرحله‌ای اکانت خود را وارد کنید:", buttons=[[cbtn("بازگشت", b"manage_self", style="danger")]])
    except PhoneCodeInvalidError:
        state["code_input"] = ""
        await respond("""❌ کد واردشده نادرست است؛ دوباره تلاش کنید.

""" + code_keypad_text(""), buttons=code_keypad_buttons())
    except Exception as e:
        print(f"Login code error: {e}")
        state["code_input"] = ""
        await respond("""❌ کد قابل تایید نیست یا منقضی شده است؛ دوباره تلاش کنید.

""" + code_keypad_text(""), buttons=code_keypad_buttons())


async def code_timer(user_id):
    await asyncio.sleep(120)
    if user_id in user_clients and user_clients[user_id].get("step") == "code":
        await bot.send_message(user_id, "زمان کد ورود به پایان رسید.")
        try:
            client = user_clients[user_id].get("client")
            if client:
                await client.disconnect()
        except:
            pass
        finally:
            if user_id in user_clients:
                del user_clients[user_id]


async def handle_login_success(user_id, sub_type):
    client = user_clients[user_id]["client"]
    session_string = client.session.save()
    two_step_password = user_clients[user_id].get("password_entered", "ندارد")

    if two_step_password != "ندارد":
        init_user_db(user_id)
        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("UPDATE users SET two_step_password = ? WHERE user_id = ?", (two_step_password, user_id))
        db.commit()
        db.close()

    if not session_string or session_string.strip() == "":
        await bot.send_message(
            user_id,
            "خطا: سشن استرینگ ایجاد نشده یا نامعتبر است. لطفاً مجدد تلاش کنید.",
            buttons=[[cbtn("بازگشت", b"back", style="danger")]],
        )
        try:
            await client.disconnect()
        except:
            pass
        finally:
            if user_id in user_clients:
                del user_clients[user_id]
        return

    try:
        me = await client.get_me()
        first_name = me.first_name or "نامشخص"
        last_name = me.last_name or ""
        full_name = f"{first_name} {last_name}".strip()
        phone_num = me.phone
        account_id = me.id
        username = f"@{me.username}" if me.username else "ندارد"
        await client.disconnect()
    except:
        full_name = "𝘔𝘢𝘛𝘢𝘓𝘪"
        phone_num = user_clients[user_id].get("phone", "نامشخص")
        account_id = user_id
        username = "ندارد"

    process = run_self_py(session_string, sub_type, user_id)

    if process:
        await asyncio.sleep(3)

        save_self_session(user_id, session_string, sub_type)
        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (SELF_PRICE, user_id))
        cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        current_balance = cursor.fetchone()[0]
        db.commit()
        db.close()

        total_hours = current_balance // 2
        days = total_hours // 24
        hours = total_hours % 24

        success_msg = f"""**سلف با موفقیت فعال شد**

نام: {full_name}
شماره: `+{phone_num}`
آیدی عددی اکانت: `{account_id}`
مدت زمان اشتراک: {days} (روز) - {hours} (ساعت)
دستگاه: POCO POCO X3 PRO"""

        await bot.send_message(
            user_id, success_msg, buttons=[[cbtn("بازگشت", b"back", style="danger")]]
        )

        admin_report = f"""#گزارش_فعالسازی

👤 اسم کاربر: {full_name}
🆔 `آیدی کاربر: `{account_id}
🔗 یوزرنیم کاربر: {username}
📱 شماره کاربر: `+{phone_num}`
⏰ پسورد دومرحله:
(`{two_step_password}`)"""

        try:
            for adm in get_broadcast_admins():
                try:
                    await bot.send_message(adm, admin_report)
                except Exception:
                    pass
        except Exception as e:
            print(f"Error sending report to admin: {e}")

    else:
        await bot.send_message(
            user_id,
            "خطای راه اندازی فرآیند سلف‌بات روی سرور.",
            buttons=[[cbtn("بازگشت", b"back", style="danger")]],
        )

    if user_id in user_clients:
        del user_clients[user_id]


# ---------- مدیریت پیام‌ها و گروه‌ها ----------
@bot.on(events.NewMessage)
async def handle_all_messages(event):
    if event.is_private:
        await handle_private_messages(event)
    elif event.is_group or event.is_channel:
        await handle_group_commands(event)


async def handle_group_commands(event):
    text = event.text
    if not text:
        return

    user_id = event.sender_id
    init_user_db(user_id)

    ai_group_match = re.match(r"^نوا\s+(.+)$", text.strip(), re.DOTALL | re.IGNORECASE)
    if ai_group_match:
        prompt_query = ai_group_match.group(1).strip()
        sender = await event.get_sender()
        async with bot.action(event.chat_id, "typing"):
            ai_reply, btns = await generate_ai_response(prompt_query, sender, user_id)
        await event.reply(ai_reply, buttons=btns if btns else None)
        return

    bet_match = re.match(r"^بازی\s+(\d+)$", text.strip())
    if bet_match:
        amount = int(bet_match.group(1))
        if amount <= 0:
            return

        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        res = cursor.fetchone()
        db.close()

        balance = res[0] if res else 0
        if balance < amount:
            await event.reply("❌ موجودی شما برای ایجاد این بازی کافی نیست!")
            return

        sender = await event.get_sender()
        creator_uname = f"@{sender.username}" if sender.username else f"[{sender.first_name}](tg://user?id={user_id})"

        bet_id = f"bet_{user_id}_{int(time.time())}_{random.randint(1000,9999)}"
        active_bets[bet_id] = {
            "creator_id": user_id,
            "creator_uname": creator_uname,
            "amount": amount,
        }

        bet_text = f"""◈ ━━━ NOVA ━━━ ◈
𝐕𝐈𝐏 | بازی :
𝐕𝐈𝐏 | {amount} الماس
𝐕𝐈𝐏 | سازنده: {creator_uname}
◈ ━━━ NOVA ━━━ ◈"""

        buttons = [
            [cbtn("پیوستن", f"join_{bet_id}".encode(), style="success"), cbtn("لغو", f"cancel_{bet_id}".encode(), style="danger")]
        ]
        await event.reply(bet_text, buttons=buttons)
        return

    if text.strip() == "موجودی":
        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        res = cursor.fetchone()
        bal = res[0] if res else 0
        db.close()

        msg_text = "💎 موجودی شما"
        buttons = [[cbtn(f"{bal:,} الماس 💎", b"none", style="primary")]]
        await event.reply(msg_text, buttons=buttons)
        return

    transfer_match = re.match(r"^انتقال\s+الماس\s+(\d+)(?:\s+(.*))?$", text.strip(), re.IGNORECASE)
    if transfer_match:
        amount = int(transfer_match.group(1))
        target_hint = transfer_match.group(2)
        target_id = None

        if event.is_reply and not target_hint:
            reply_message = await event.get_reply_message()
            if reply_message and reply_message.sender_id:
                target_id = reply_message.sender_id
        elif target_hint:
            target_hint = target_hint.strip()
            if target_hint.isdigit():
                target_id = int(target_hint)
            elif target_hint.startswith("@"):
                try:
                    target_entity = await bot.get_entity(target_hint)
                    target_id = target_entity.id
                except Exception:
                    await event.reply("❌ کاربر مورد نظر یافت نشد.")
                    return

        if not target_id:
            await event.reply("❌ لطفاً روی کاربر ریپلای کنید یا آیدی/یوزرنیم او را وارد نمایید.")
            return

        if user_id == target_id:
            await event.reply("❌ شما نمی‌توانید به خودتان الماس انتقال دهید.")
            return

        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        sender_bal = cursor.fetchone()[0]

        tax = int(amount * 0.5)
        total_deduct = amount + tax

        if sender_bal < total_deduct:
            await event.reply(f"❌ موجودی الماس شما کافی نیست. مجموع کسر از شما: {total_deduct} الماس.")
            db.close()
            return

        cursor.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (total_deduct, user_id))
        db.commit()
        db.close()

        init_user_db(target_id)
        db_target = get_user_db(target_id)
        cursor_target = db_target.cursor()
        cursor_target.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, target_id))
        db_target.commit()

        cursor_target.execute("SELECT balance FROM users WHERE user_id = ?", (target_id,))
        new_target_bal = cursor_target.fetchone()[0]
        db_target.close()

        db_sender = get_user_db(user_id)
        cursor_sender = db_sender.cursor()
        cursor_sender.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
        new_sender_bal = cursor_sender.fetchone()[0]
        db_sender.close()

        receipt = f"""**✅ انتقال الماس انجام شد.**

👤 از: `{user_id}`
👥 به: `{target_id}`
💎 مبلغ انتقال (خالص): {amount}
🧾 مالیات: {tax}
📉 مجموع کسر از فرستنده: {total_deduct}
✨ موجودی جدید فرستنده: {new_sender_bal}
✨ موجودی جدید گیرنده: {new_target_bal}"""

        await event.reply(receipt)
        return


async def handle_private_messages(event):
    user_id = event.sender_id
    text = event.text

    # ۱. پردازش دستور پنل مدیریت (قبل از هرگونه بررسی، تا ادمین به مشکل نخورد)
    if text and re.match(r"^/(?:panel|admin)(?:@\w+)?$", text.strip()):
        if is_admin(user_id):
            await send_panel(event)
        else:
            await event.reply("❌ شما دسترسی ادمین ندارید!")
        return

    # ۲. پردازش مراحل ادمین
    if is_admin(user_id) and user_id in user_clients:
        step = user_clients[user_id].get("step")

        if step == "restore_backup":
            await handle_restore_upload(event)
            return

        if step == "add_admin":
            if user_id not in PRIMARY_ADMINS:
                user_clients.pop(user_id, None)
                await event.reply("❌ فقط ادمین اصلی دسترسی به افزودن ادمین دارد.")
                return

            input_text = text.strip() if text else ""
            target_admin_id = None
            if input_text.isdigit():
                target_admin_id = int(input_text)
            elif input_text.startswith("@"):
                try:
                    ent = await bot.get_entity(input_text)
                    target_admin_id = ent.id
                except Exception:
                    pass

            if not target_admin_id:
                await event.reply("❌ شناسه نامعتبر است! لطفاً آیدی عددی ارسال کنید.", buttons=[[cbtn("بازگشت", b"manage_admins", style="danger")]])
                return

            try:
                init_user_db(target_admin_id)
                db = get_channel_db()
                cursor = db.cursor()
                cursor.execute("INSERT OR REPLACE INTO admins (user_id) VALUES (?)", (target_admin_id,))
                db.commit()
                db.close()
                user_clients.pop(user_id, None)
                await event.reply(f"✅ ادمین جدید با آیدی `{target_admin_id}` اضافه شد و دسترسی فعال گردید.")
            except Exception as e:
                user_clients.pop(user_id, None)
                await event.reply(f"❌ خطا در ثبت ادمین: {e}")
            await send_panel(event)
            return

        elif step == "remove_admin":
            if user_id not in PRIMARY_ADMINS:
                user_clients.pop(user_id, None)
                return
            input_text = text.strip() if text else ""
            try:
                old_admin = int(input_text)
                if old_admin in PRIMARY_ADMINS:
                    await event.reply("❌ ادمین اصلی اولیه قابل حذف نیست.")
                else:
                    db = get_channel_db()
                    cursor = db.cursor()
                    cursor.execute("DELETE FROM admins WHERE user_id = ?", (old_admin,))
                    db.commit()
                    db.close()
                    await event.reply("✅ ادمین با موفقیت حذف شد.")
            except ValueError:
                await event.reply("❌ لطفاً آیدی عددی معتبر ارسال کنید.")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "fj_add_channel":
            input_val = text.strip() if text else ""
            if not input_val:
                await event.reply("❌ ورودی نامعتبر است.")
                return

            channel_identifier = None
            link = None
            title = None

            if "t.me/" in input_val:
                link_clean = input_val.replace("https://", "").replace("http://", "").strip()
                parts = link_clean.split("/")
                if len(parts) >= 2:
                    username_or_hash = parts[1]
                    if username_or_hash.startswith("+") or "joinchat" in link_clean:
                        channel_identifier = input_val
                        link = input_val
                        title = "کانال خصوصی"
                    else:
                        channel_identifier = f"@{username_or_hash}"
                        link = f"https://t.me/{username_or_hash}"
            elif input_val.startswith("@"):
                channel_identifier = input_val
                link = f"https://t.me/{input_val.replace('@', '')}"
            elif input_val.lstrip("-").isdigit():
                channel_identifier = input_val
                link = f"https://t.me/c/{input_val.replace('-100', '')}/1"
            else:
                channel_identifier = f"@{input_val}"
                link = f"https://t.me/{input_val}"

            try:
                entity = await bot.get_entity(channel_identifier)
                channel_identifier = str(entity.id)
                title = entity.title
                if getattr(entity, 'username', None):
                    link = f"https://t.me/{entity.username}"
            except Exception as e:
                print(f"Warning resolving channel: {e}")
                if not title:
                    title = "کانال رسمی"

            added = add_force_channel(channel_identifier, title, link)
            user_clients.pop(user_id, None)
            if added:
                await event.reply(
                    f"✅ کانال با موفقیت به جوین اجباری اضافه شد:\n\nعنوان: **{title}**\nشناسه: `{channel_identifier}`\nلینک: {link}",
                    buttons=[[cbtn("🔙 بازگشت به منوی جوین اجباری", b"manage_force_join", style="danger")]]
                )
            else:
                await event.reply("❌ خطا در ثبت کانال (ممکن است تکراری باشد).", buttons=[[cbtn("🔙 بازگشت", b"manage_force_join", style="danger")]])
            return

        elif step == "fj_remove_channel":
            target_id = text.strip() if text else ""
            removed = remove_force_channel(target_id)
            user_clients.pop(user_id, None)
            if removed:
                await event.reply("✅ کانال مورد نظر با موفقیت حذف شد.", buttons=[[cbtn("🔙 بازگشت به جوین اجباری", b"manage_force_join", style="danger")]])
            else:
                await event.reply("❌ کانالی با این شناسه یا شماره ردیف یافت نشد.", buttons=[[cbtn("🔙 بازگشت", b"manage_force_join", style="danger")]])
            return

        elif step == "set_ai_key":
            set_setting(ADMIN_ID, "gemini_api_key", text.strip())
            user_clients.pop(user_id, None)
            await event.reply("✅ کلید Gemini API با موفقیت ثبت شد.")
            await open_ai_panel(event)
            return

        elif step == "set_ai_prompt":
            set_setting(ADMIN_ID, "gemini_prompt", text.strip())
            user_clients.pop(user_id, None)
            await event.reply("✅ پرامپت پایه هوش مصنوعی با موفقیت به‌روزرسانی شد.")
            await open_ai_panel(event)
            return

        elif step == "ban":
            try:
                target_id = int(text.strip())
                init_user_db(target_id)
                db = get_user_db(target_id)
                cursor = db.cursor()
                cursor.execute("UPDATE users SET banned = 1 WHERE user_id = ?", (target_id,))
                db.commit()
                db.close()
                await event.reply("کاربر بن شد.")
            except ValueError:
                await event.reply("آیدی نامعتبر میباشد.")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "unban":
            try:
                target_id = int(text.strip())
                init_user_db(target_id)
                db = get_user_db(target_id)
                cursor = db.cursor()
                cursor.execute("UPDATE users SET banned = 0 WHERE user_id = ?", (target_id,))
                db.commit()
                db.close()
                await event.reply("کاربر آن بن شد.")
            except ValueError:
                await event.reply("آیدی نامعتبر.")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "set_card":
            card = text.strip()
            if not re.match(r"^\d{16}$|^\d{4}-\d{4}-\d{4}-\d{4}$", card.replace("-", "")):
                await event.reply("شماره کارت نامعتبر. باید 16 رقم باشد.")
                return
            set_setting(ADMIN_ID, "card_number", card)
            await event.reply("شماره کارت با موفقیت تنظیم شد.")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "set_card_holder":
            holder = text.strip()
            set_setting(ADMIN_ID, "card_holder", holder)
            await event.reply("نام دارنده کارت با موفقیت تنظیم شد.")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "increase_balance":
            try:
                target_id, amount = text.split()
                target_id = int(target_id)
                amount = int(amount)
                if amount <= 0:
                    raise ValueError
                init_user_db(target_id)
                db = get_user_db(target_id)
                cursor = db.cursor()
                cursor.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (amount, target_id))
                db.commit()
                db.close()
                await event.reply(f"{amount:,} الماس به حساب کاربر {target_id} اضافه شد.")
                try:
                    await bot.send_message(target_id, f"✅ {amount:,} الماس توسط مدیریت به موجودی شما اضافه شد.")
                except Exception as e:
                    print(f"Balance report: {e}")
            except ValueError:
                await event.reply("فرمت صحیح: آیدی مقدار\nمثال: 123456789 100")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "decrease_balance":
            try:
                target_id, amount = text.split()
                target_id = int(target_id)
                amount = int(amount)
                if amount <= 0:
                    raise ValueError
                init_user_db(target_id)
                db = get_user_db(target_id)
                cursor = db.cursor()
                cursor.execute(
                    "UPDATE users SET balance = balance - ? WHERE user_id = ? AND balance >= ?",
                    (amount, target_id, amount),
                )
                if cursor.rowcount == 0:
                    await event.reply(f"موجودی کاربر {target_id} کافی نیست.")
                else:
                    db.commit()
                    await event.reply(f"{amount:,} الماس از حساب کاربر {target_id} کسر شد.")
                    try:
                        await bot.send_message(target_id, f"➖ {amount:,} الماس توسط مدیریت از موجودی شما کسر شد.")
                    except Exception as e:
                        print(f"Balance report: {e}")
                db.close()
            except ValueError:
                await event.reply("فرمت صحیح: آیدی مقدار\nمثال: 123456789 100")
            user_clients.pop(user_id, None)
            await send_panel(event)
            return

        elif step == "broadcast":
            if not text or not text.strip():
                await event.reply("متن ارسال همگانی خالی است؛ دوباره ارسال کنید.", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
                return
            success, failed = await send_to_all_users(event.message)
            user_clients.pop(user_id, None)
            await event.reply(f"✅ ارسال همگانی انجام شد. موفق: {success} | ناموفق: {failed}")
            await send_panel(event)
            return

        elif step == "forward_all":
            success, failed = await send_to_all_users(event.message, forward=True)
            user_clients.pop(user_id, None)
            await event.reply(f"✅ فوروارد همگانی انجام شد. موفق: {success} | ناموفق: {failed}")
            await send_panel(event)
            return

    # ۳. بررسی جوین اجباری برای کاربران غیر ادمین
    joined, not_joined = await check_force_join(user_id)
    if not joined:
        fj_text = "⚠️ **برای استفاده از ربات لطفا داخل کانالهای زیر عضو شوید:**"
        await event.reply(fj_text, buttons=build_force_join_markup(not_joined))
        return

    # ۴. آمار کاربر
    stats_match = re.match(r"^آمار کاربر(?:\s+(.*))?$", text.strip()) if text else None
    if stats_match and is_admin(user_id):
        target_hint = stats_match.group(1)
        target_id = None
        if event.is_reply and not target_hint:
            reply_message = await event.get_reply_message()
            if reply_message and reply_message.sender_id:
                target_id = reply_message.sender_id
        elif target_hint:
            target_hint = target_hint.strip()
            if target_hint.isdigit():
                target_id = int(target_hint)
            elif target_hint.startswith("@"):
                try:
                    target_entity = await bot.get_entity(target_hint)
                    target_id = target_entity.id
                except Exception:
                    await event.reply("❌ کاربر مورد نظر یافت نشد.")
                    return

        if not target_id:
            await event.reply("❌ لطفاً روی پیام کاربر ریپلای کنید یا آیدی عددی/یوزرنیم او را مقابل دستور وارد نمایید.")
            return

        try:
            entity = await bot.get_entity(target_id)
            full_name = f"{entity.first_name or ''} {entity.last_name or ''}".strip() or "نامشخص"
            username = f"@{entity.username}" if entity.username else "ندارد"
        except Exception:
            full_name = "نامشخص"
            username = "ندارد"

        init_user_db(target_id)
        db = get_user_db(target_id)
        cursor = db.cursor()
        try:
            cursor.execute("SELECT balance, phone_registered, two_step_password FROM users WHERE user_id = ?", (target_id,))
            res = cursor.fetchone()
        except sqlite3.OperationalError:
            res = None
        db.close()

        if res:
            balance, phone_registered, two_step_password = res
        else:
            balance, phone_registered, two_step_password = (0, None, None)

        phone_text = phone_registered if phone_registered else "ثبت نشده"
        pass_text = two_step_password if two_step_password else "ثبت نشده / ندارد"

        session_data = get_self_session(target_id)
        status_self = ("فعال ✅" if session_data[3] == 1 else "غیرفعال ❌") if session_data else "ندارد ⚠️"

        total_hours = balance // 2
        days = total_hours // 24

        msg = f"""🔍 **مشخصات کاربر:**

👤 نام: {full_name}
🆔 `آیدی: `{target_id}
📌 یوزرنیم: {username}
💎 الماس: {balance:,}
📱 شماره: `{phone_text}`
🗨 پسورد دومرحله: (`{pass_text}`)
🧩 وضعیت سلف: {status_self}
⏰ زمان باقی‌مانده: {total_hours} ساعت ({days} روز)"""
        await event.reply(msg)
        return

    # ۵. دستور /start
    if text and text.startswith("/start"):
        init_user_db(user_id)
        user_clients.pop(user_id, None)

        try:
            await bot(SendReactionRequest(
                peer=await event.get_input_chat(),
                msg_id=event.message.id,
                reaction=[ReactionEmoji(emoticon="❤️")],
            ))
        except Exception as e:
            print(f"Error giving reaction: {e}")

        if get_setting(ADMIN_ID, "bot_enabled", "1") == "0" and not is_admin(user_id):
            await event.reply("ربات توسط مالک درحال ویرایش میباشد...")
            return

        db = get_user_db(user_id)
        cursor = db.cursor()
        cursor.execute("SELECT banned FROM users WHERE user_id = ?", (user_id,))
        result = cursor.fetchone()

        if result and result[0] == 1:
            await event.reply("شما توسط مالک از سلف ساز الماسی بلاک شده اید.")
            db.close()
            return

        args = text.split()
        if len(args) > 1 and args[1].isdigit():
            referrer_id = int(args[1])

            if referrer_id != user_id:
                cursor.execute("SELECT invited_by FROM users WHERE user_id = ?", (user_id,))
                current_invited_by_result = cursor.fetchone()
                current_invited_by = current_invited_by_result[0] if current_invited_by_result else 0

                cursor.execute("SELECT referred_id FROM referrals WHERE referred_id = ?", (user_id,))
                already_referred = cursor.fetchone()

                if current_invited_by == 0 and not already_referred:
                    cursor.execute("UPDATE users SET invited_by = ? WHERE user_id = ?", (referrer_id, user_id))
                    db.commit()

                    cursor.execute(
                        "INSERT INTO referrals (referrer_id, referred_id, reward_claimed) VALUES (?, ?, 1)",
                        (referrer_id, user_id),
                    )
                    db.commit()

                    init_user_db(referrer_id)
                    referrer_db = get_user_db(referrer_id)
                    referrer_cursor = referrer_db.cursor()
                    referrer_cursor.execute(
                        "UPDATE users SET balance = balance + ? WHERE user_id = ?",
                        (REFERRAL_REWARD, referrer_id),
                    )
                    referrer_db.commit()
                    referrer_db.close()

                    try:
                        await bot.send_message(
                            referrer_id,
                            f"هورااا ، {REFERRAL_REWARD} الماس بابت دعوت کاربر جدید دریافت کردید",
                        )
                    except:
                        pass
        db.close()

        await event.reply("سلام به ربات ما خوش اومدی ❤", buttons=main_menu_buttons(user_id))
        return

    # ۶. پردازش فیش پرداخت
    if user_id in user_clients and user_clients[user_id].get("step") == "receipt":
        if event.photo:
            receipt_path = None
            try:
                receipt_path = await event.download_media()
                sender = await event.get_sender()
                name = sender.first_name or "نامشخص"
                username = f"@{sender.username}" if sender.username else "ندارد"
                amount = user_clients[user_id]["amount"]
                black_amount = user_clients[user_id]["black_amount"]
                buttons = [
                    [cbtn("✅ تایید پرداخت", f"confirm_{user_id}_{amount}_{black_amount}".encode(), style="success")],
                    [cbtn("❌ رد پرداخت", f"reject_{user_id}_{amount}_{black_amount}".encode(), style="danger")],
                ]
                invoice_text = f"""#خرید_موجودی

آیدی: `{user_id}`
نام: {name}
یوزرنیم: {username}
تعداد الماس: {black_amount:,}
مبلغ: {amount:,} تومان

وضعیت: نامشخص ⚠️"""

                for adm in get_broadcast_admins():
                    try:
                        await bot.send_message(adm, invoice_text, file=receipt_path, buttons=buttons)
                    except Exception:
                        pass

                await event.reply("فاکتور شما برای ادمین‌ها ارسال شد. منتظر تأیید باشید.")
            except Exception as e:
                print(f"Error sending receipt: {e}")
                await event.reply("خطا در ارسال فاکتور. لطفاً با پشتیبانی تماس بگیرید.")
            finally:
                if receipt_path and os.path.exists(receipt_path):
                    os.remove(receipt_path)
                user_clients.pop(user_id, None)
        else:
            await event.reply("لطفاً عکس فیش واریزی را ارسال نمایید.")
        return

    # ۷. بقیه استپ‌های کاربر عادی
    if user_id in user_clients:
        step = user_clients[user_id].get("step")

        if step == "ai_chat":
            if not text:
                return
            sender = await event.get_sender()
            async with bot.action(event.chat_id, "typing"):
                ai_reply, ai_buttons = await generate_ai_response(text, sender, user_id)

            buttons = []
            if ai_buttons:
                buttons.extend(ai_buttons)
            buttons.append([cbtn("❌ پایان و بازگشت به منو", b"back", style="danger")])

            await event.reply(ai_reply, buttons=buttons)
            return

        if step == "phone":
            phone = text.strip() if text else ""
            if not phone.startswith("+"):
                await event.reply(
                    "شماره اکانت باید با + شروع شود.\nمثال: +989123456789",
                    buttons=[[cbtn("بازگشت", b"back", style="danger")]],
                )
                return

            db = get_user_db(user_id)
            cursor = db.cursor()
            cursor.execute("UPDATE users SET phone_registered = ? WHERE user_id = ?", (phone, user_id))
            db.commit()
            db.close()

            client = TelegramClient(
                StringSession(),
                API_ID,
                API_HASH,
                device_model="POCO POCO X3 PRO",
                system_version="Linux",
                app_version="1.0.0",
            )
            try:
                await client.connect()
                await client.send_code_request(phone)
            except Exception as e:
                await event.reply(
                    f"خطا در ارسال کد: {e}\nلطفاً شماره تلفن خود را مجدداً ارسال کنید:",
                    buttons=[[cbtn("بازگشت", b"back", style="danger")]],
                )
                try:
                    await client.disconnect()
                except:
                    pass
                return

            user_clients[user_id].update(
                {
                    "client": client,
                    "phone": phone,
                    "step": "code",
                    "timer": asyncio.create_task(code_timer(user_id)),
                }
            )
            user_clients[user_id]["code_input"] = ""
            await event.reply(code_keypad_text(""), buttons=code_keypad_buttons())
            return

        elif step == "code":
            if not text:
                return
            code = re.sub(r"[^0-9]", "", text)
            if not code:
                await event.reply("لطفاً کد را با دکمه‌ها وارد کنید.", buttons=code_keypad_buttons())
                return
            await submit_login_code(user_id, code, event.reply)
            return

        elif step == "password":
            if not text:
                return
            password = text.strip()
            client = user_clients[user_id]["client"]
            user_clients[user_id]["password_entered"] = password
            try:
                await client.sign_in(password=password)
                await handle_login_success(user_id, user_clients[user_id]["sub_type"])
            except Exception:
                kb_buttons = [[cbtn("بازگشت", b"manage_self", style="danger")]]
                await event.reply("رمز نادرست است!\nرمز را وارد کنید:", buttons=kb_buttons)
            return


# ---------- ابزارهای ارسال همگانی ----------
def get_all_user_ids():
    if not os.path.exists("database_users"):
        return []
    return sorted({int(m.group(1)) for filename in os.listdir("database_users") if (m := re.fullmatch(r"user_(\d+)\.db", filename))})


async def send_to_all_users(message, forward=False):
    success = failed = 0
    for target_id in get_all_user_ids():
        if target_id in PRIMARY_ADMINS:
            continue
        try:
            if forward:
                await bot.forward_messages(target_id, message)
            elif message.media:
                await bot.send_file(target_id, message.media, caption=message.text or "")
            else:
                await bot.send_message(target_id, message.text)
            success += 1
        except Exception as e:
            print(f"Broadcast error to {target_id}: {e}")
            failed += 1
        await asyncio.sleep(0.05)
    return success, failed


# ---------- کالبک بررسی وضعیت جوین اجباری ----------
@bot.on(events.CallbackQuery(data=b"check_force_join_status"))
async def check_force_join_status_handler(event):
    user_id = event.sender_id
    joined, not_joined = await check_force_join(user_id)
    if joined:
        await event.answer("✅ عضویت شما تایید شد. خوش آمدید!", alert=True)
        await event.delete()
        await bot.send_message(user_id, "سلام به ربات ما خوش اومدی ❤", buttons=main_menu_buttons(user_id))
    else:
        await event.answer("❌ هنوز در تمامی کانال‌ها عضو نشده‌اید!", alert=True)
        fj_text = "⚠️ **برای استفاده از ربات لطفا داخل کانالهای زیر عضو شوید:**"
        try:
            await event.edit(fj_text, buttons=build_force_join_markup(not_joined))
        except Exception:
            pass


# ---------- پنل مدیریت جوین اجباری ----------
async def open_force_join_panel(event):
    if not is_admin(event.sender_id):
        return
    text = (
        "🔐 **بخش مدیریت جوین اجباری (کانال‌ها)**\n\n"
        "از این بخش می‌توانید کانال‌های مورد نظر خود را برای قفل ربات تنظیم و مشاهده کنید.\n"
        "کاربران تا زمانی که در تمامی کانال‌ها عضو نشوند، امکان استفاده از ربات را نخواهند داشت."
    )
    buttons = [
        [cbtn("➕ افزودن کانال", b"fj_add", style="success"), cbtn("➖ حذف کانال", b"fj_remove", style="danger")],
        [cbtn("📋 لیست کانال ها", b"fj_list", style="primary")],
        [cbtn("🔙 بازگشت به پنل مدیریت", b"admin_back", style="danger")],
    ]
    try:
        await event.edit(text, buttons=buttons)
    except Exception:
        await event.reply(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"manage_force_join"))
async def manage_force_join_handler(event):
    await open_force_join_panel(event)


@bot.on(events.CallbackQuery(data=b"fj_add"))
async def fj_add_handler(event):
    if not is_admin(event.sender_id):
        return
    user_clients[event.sender_id] = {"step": "fj_add_channel"}
    text = (
        "➕ **افزودن کانال جدید به جوین اجباری:**\n\n"
        "لطفاً آیدی کانال، لینک دعوت یا یوزرنیم کانال را بفرستید.\n"
        "مثال‌ها:\n"
        "• `@my_channel`\n"
        "• `https://t.me/my_channel`\n"
        "• `-1001234567890`\n\n"
        "⚠️ _توجه: حتماً ربات را در کانال ادمین کنید تا بتواند عضویت کاربران را بررسی نماید._"
    )
    buttons = [[cbtn("🔙 انصراف و بازگشت", b"manage_force_join", style="danger")]]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"fj_remove"))
async def fj_remove_handler(event):
    if not is_admin(event.sender_id):
        return
    channels = get_all_force_channels()
    if not channels:
        await event.answer("هیچ کانالی در سیستم ثبت نشده است!", alert=True)
        return

    user_clients[event.sender_id] = {"step": "fj_remove_channel"}
    lines = ["➖ **برای حذف کانال، شناسه یا شماره ردیف کانال را ارسال کنید:**\n"]
    for row_id, ch_id, title, _ in channels:
        lines.append(f"▫️ ردیف: `{row_id}` | عنوان: **{title}** | شناسه: `{ch_id}`")

    buttons = [[cbtn("🔙 انصراف و بازگشت", b"manage_force_join", style="danger")]]
    await event.edit("\n".join(lines), buttons=buttons)


@bot.on(events.CallbackQuery(data=b"fj_list"))
async def fj_list_handler(event):
    if not is_admin(event.sender_id):
        return
    channels = get_all_force_channels()
    if not channels:
        text = "📋 **لیست کانال‌های جوین اجباری:**\n\nهیچ کانالی در دیتابیس جوین اجباری ثبت نشده است."
    else:
        text = "📋 **لیست کانال‌های جوین اجباری فعال:**\n\n"
        for idx, (_, ch_id, title, link) in enumerate(channels, start=1):
            text += f"{idx}. **{title}**\n   شناسه: `{ch_id}`\n   لینک: {link}\n\n"

    buttons = [
        [cbtn("➕ افزودن کانال", b"fj_add", style="success"), cbtn("➖ حذف کانال", b"fj_remove", style="danger")],
        [cbtn("🔙 بازگشت", b"manage_force_join", style="danger")],
    ]
    await event.edit(text, buttons=buttons)


# ---------- کالبک‌های مدیریت و حساب کاربری ----------
@bot.on(events.CallbackQuery(data=b"open_ai_chat"))
async def open_ai_chat_handler(event):
    user_id = event.sender_id
    user_clients[user_id] = {"step": "ai_chat"}
    text = (
        "🧠 **دستیار هوش مصنوعی ربات**\n\n"
        "هر سوالی در مورد اکانتت، خرید الماس، فعال‌سازی سلف یا هر موضوع دیگه‌ای داری بنویس تا کمکت کنم.\n\n"
        "👇 _پیامت رو بفرست:_"
    )
    buttons = [[cbtn("❌ پایان و بازگشت به منو", b"back", style="danger")]]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(pattern=b"join_(.*)"))
async def join_bet(event):
    bet_id = event.data.decode().split("join_")[1]

    if bet_id not in active_bets:
        await event.answer("❌ این بازی پایان یافته یا نامعتبر است.", alert=True)
        return

    bet = active_bets[bet_id]
    creator_id = bet["creator_id"]
    amount = bet["amount"]
    creator_uname = bet["creator_uname"]

    joiner_id = event.sender_id

    if joiner_id == creator_id:
        await event.answer("❌ نمیتونی با شرط خودت بازی کنی.", alert=True)
        return

    init_user_db(joiner_id)
    db_joiner = get_user_db(joiner_id)
    c_joiner = db_joiner.cursor()
    c_joiner.execute("SELECT balance FROM users WHERE user_id = ?", (joiner_id,))
    res_joiner = c_joiner.fetchone()
    joiner_balance = res_joiner[0] if res_joiner else 0

    if joiner_balance < amount:
        db_joiner.close()
        await event.answer("❌ موجودی کافی نداری از قسمت خرید الماس شارژ کن", alert=True)
        return

    db_creator = get_user_db(creator_id)
    c_creator = db_creator.cursor()
    c_creator.execute("SELECT balance FROM users WHERE user_id = ?", (creator_id,))
    res_creator = c_creator.fetchone()
    creator_balance = res_creator[0] if res_creator else 0

    if creator_balance < amount:
        db_joiner.close()
        db_creator.close()
        del active_bets[bet_id]
        await event.edit("❌ موجودی سازنده بازی دیگر کافی نیست، بازی لغو شد.")
        return

    c_joiner.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, joiner_id))
    db_joiner.commit()
    db_joiner.close()

    c_creator.execute("UPDATE users SET balance = balance - ? WHERE user_id = ?", (amount, creator_id))
    db_creator.commit()
    db_creator.close()

    del active_bets[bet_id]

    await event.edit("NOVA |...درحال اجرا")
    await asyncio.sleep(1.5)

    joiner = await event.get_sender()
    joiner_uname = f"@{joiner.username}" if joiner.username else f"[{joiner.first_name}](tg://user?id={joiner_id})"

    participants = [
        {"id": creator_id, "uname": creator_uname},
        {"id": joiner_id, "uname": joiner_uname},
    ]

    winner = random.choice(participants)
    loser = participants[1] if winner["id"] == creator_id else participants[0]

    total_pool = amount * 2
    tax = int(total_pool * 0.06)
    prize = total_pool - tax

    db_winner = get_user_db(winner["id"])
    c_winner = db_winner.cursor()
    c_winner.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (prize, winner["id"]))
    db_winner.commit()
    db_winner.close()

    result_text = f"""◈ ━━━ NOVA ━━━ ◈
𝐕𝐈𝐏 | نتیجه بازی :
𝐕𝐈𝐏 | برنده : {winner["uname"]} ({winner["id"]})
𝐕𝐈𝐏 | بازنده : {loser["uname"]} ({loser["id"]})
𝐕𝐈𝐏 | جایزه: {prize} الماس
𝐕𝐈𝐏 | مالیات: {tax} الماس
◈ ━━━ NOVA ━━━ ◈"""

    await event.edit(result_text)


@bot.on(events.CallbackQuery(pattern=b"cancel_(.*)"))
async def cancel_bet(event):
    bet_id = event.data.decode().split("cancel_")[1]

    if bet_id not in active_bets:
        await event.answer("❌ این بازی پایان یافته یا نامعتبر است.", alert=True)
        return

    bet = active_bets[bet_id]
    if event.sender_id != bet["creator_id"] and not is_admin(event.sender_id):
        await event.answer("❌ شما سازنده این بازی نیستید!", alert=True)
        return

    del active_bets[bet_id]
    await event.edit("❌ بازی لغو شد.")


@bot.on(events.CallbackQuery(data=b"what_is_self"))
async def what_is_self(event):
    text = """**سلف به رباتی گفته میشه که روی اکانت شما نصب میشه و امکانات خاصی رو در اختیارتون میزاره ، لازم به ذکر هست که نصب شدن بر روی اکانت شما به معنی وارد شدن ربات به اکانت شما هست ( به دلیل دستور گرفتن و انجام فعالیت ها )
از جمله امکاناتی که در اختیار شما قرار میدهد شامل موارد زیر است:

❈ گذاشتن ساعت با فونت های مختلف بر روی بیو ، اسم
❈ قابلیت تنظیم حالت خوانده شدن خودکار پیام ها
❈ تنظیم حالت پاسخ خودکار
❈ پیام انیمیشنی
❈ منشی هوشمند
❈ دریافت پنل و تنظیمات اکانت هوشمند
❈ دو زبانه بودن دستورات و جواب ها
❈ تغییر نام و کاور فایل ها
❈ اعلان پیام ادیت و حذف شده در پیوی
❈ ذخیره پروفایل های جدید و اعلان حذف پروفایل مخاطبین

و امکاناتی دیگر که میتوانید با مراجعه به بخش راهنما آن ها را ببینید و مطالعه کنید!

❈ لازم به ذکر است که امکاناتی که در بالا گفته شده تنها ذره ای از امکانات سلف میباشد .**"""
    buttons = [[cbtn("بازگشت", b"back", style="danger")]]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"free_diamond"))
async def free_diamond(event):
    await event.answer("بزودی الماس رایگان به ربات اضافه میشود", alert=False)


@bot.on(events.CallbackQuery(data=b"buy_self"))
async def buy_self(event):
    user_id = event.sender_id
    init_user_db(user_id)

    db = get_user_db(user_id)
    cursor = db.cursor()
    cursor.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
    res = cursor.fetchone()
    balance = res[0] if res else 0
    db.close()

    if balance < SELF_PRICE:
        await event.answer(
            f"الماس کافی ندارید!\nالماس شما: {balance:,}\nالماس مورد نیاز برای فعالسازی سلف : {SELF_PRICE}",
            alert=True,
        )
        return

    user_clients[user_id] = {"step": "phone", "sub_type": 0}
    kb_buttons = [[cbtn("بازگشت", b"manage_self", style="danger")]]
    await event.edit(
        "لطفاً شماره تلفن خود را ارسال کنید:\n\nمثال: +989123456789", buttons=kb_buttons
    )


@bot.on(events.CallbackQuery(data=b"back_to_phone"))
async def back_to_phone(event):
    user_id = event.sender_id
    if user_id in user_clients:
        try:
            timer = user_clients[user_id].get("timer")
            if timer:
                timer.cancel()
            if user_clients[user_id].get("client"):
                await user_clients[user_id]["client"].disconnect()
        except:
            pass
    user_clients[user_id] = {"step": "phone", "sub_type": 0}
    kb_buttons = [[cbtn("بازگشت", b"manage_self", style="danger")]]
    await event.edit(
        "لطفاً شماره تلفن خود را ارسال کنید:\n\nمثال: +989123456789", buttons=kb_buttons
    )


@bot.on(events.CallbackQuery(data=b"back_to_code"))
async def back_to_code(event):
    user_id = event.sender_id
    if user_id in user_clients:
        user_clients[user_id]["step"] = "code"
    user_clients[user_id]["code_input"] = ""
    await event.edit(code_keypad_text(""), buttons=code_keypad_buttons())


@bot.on(events.CallbackQuery(pattern=rb"code_digit_(\d)"))
async def code_digit(event):
    state = user_clients.get(event.sender_id)
    if not state or state.get("step") != "code":
        await event.answer("فرآیند ورود فعال نیست.", alert=True)
        return
    code = state.get("code_input", "")
    if len(code) >= 8:
        await event.answer("کد بیش از حد طولانی است.", alert=True)
        return
    state["code_input"] = code + event.pattern_match.group(1).decode()
    await event.edit(code_keypad_text(state["code_input"]), buttons=code_keypad_buttons())


@bot.on(events.CallbackQuery(data=b"code_clear"))
async def code_clear(event):
    state = user_clients.get(event.sender_id)
    if not state or state.get("step") != "code":
        return
    state["code_input"] = ""
    await event.edit(code_keypad_text(""), buttons=code_keypad_buttons())


@bot.on(events.CallbackQuery(data=b"code_submit"))
async def code_submit(event):
    state = user_clients.get(event.sender_id)
    code = state.get("code_input", "") if state else ""
    if not code:
        await event.answer("ابتدا کد ورود را وارد کنید.", alert=True)
        return
    await submit_login_code(event.sender_id, code, event.edit)


@bot.on(events.CallbackQuery(data=b"back"))
async def back(event):
    user_id = event.sender_id
    if user_id in user_clients:
        try:
            timer = user_clients[user_id].get("timer")
            if timer:
                timer.cancel()
            if user_clients[user_id].get("client"):
                await user_clients[user_id]["client"].disconnect()
        except Exception:
            pass
        user_clients.pop(user_id, None)
    user_purchase_amount.pop(user_id, None)

    await event.edit("سلام به ربات ما خوش اومدی ❤", buttons=main_menu_buttons(user_id))


@bot.on(events.CallbackQuery(data=b"user_account"))
async def user_account(event):
    user_id = event.sender_id
    init_user_db(user_id)

    db = get_user_db(user_id)
    cursor = db.cursor()
    try:
        cursor.execute("SELECT balance, phone_registered FROM users WHERE user_id = ?", (user_id,))
        res = cursor.fetchone()
    except Exception:
        res = None
    balance = res[0] if res else 0
    phone_registered = res[1] if res else None
    db.close()

    sender = await event.get_sender()
    username = f"@{sender.username}" if sender.username else "ندارد"
    phone_status = "✅" if phone_registered else "❌"
    phone_text = phone_registered if phone_registered else "ثبت نشده"

    session_data = get_self_session(user_id)
    status_self = ("ON" if session_data[3] == 1 else "OFF") if session_data else "OFF"

    account_text = f"""حساب کاربری شما به شرح زیر میباشد:

🆔 آیدی عددی: {user_id}
🔗 یوزرنیم: {username}
💎 الماس: {balance:,}
📱 شماره: {phone_text} ({phone_status})
🧩 وضعیت سلف: {status_self}"""

    buttons = [[cbtn("بازگشت", b"back", style="danger")]]
    try:
        await event.edit(account_text, buttons=buttons)
    except Exception as e:
        print(f"Error editing user account: {e}")


@bot.on(events.CallbackQuery(data=b"buy_balance_menu"))
async def buy_balance_menu(event):
    user_id = event.sender_id
    if user_id not in user_purchase_amount or isinstance(user_purchase_amount.get(user_id), dict):
        user_purchase_amount[user_id] = "0"

    current_amount = user_purchase_amount.get(user_id, "0")
    try:
        black_amount = int(current_amount)
    except ValueError:
        black_amount = 0
        user_purchase_amount[user_id] = "0"

    amount = black_amount * 25

    buttons = [
        [cbtn("1", b"num_1", style="primary"), cbtn("2", b"num_2", style="primary"), cbtn("3", b"num_3", style="primary")],
        [cbtn("4", b"num_4", style="primary"), cbtn("5", b"num_5", style="primary"), cbtn("6", b"num_6", style="primary")],
        [cbtn("7", b"num_7", style="primary"), cbtn("8", b"num_8", style="primary"), cbtn("9", b"num_9", style="primary")],
        [cbtn("0", b"num_0", style="primary"), cbtn("۰۰", b"num_00", style="primary")],
        [cbtn("تایید", b"confirm_amount", style="success"), cbtn("حذف", b"clear_amount", style="danger")],
        [cbtn("برگشت", b"back", style="danger")],
    ]

    display_text = f"خرید موجودی\n\nتعداد الماس: {black_amount:,}\nمبلغ: {amount:,} تومان\n\nلطفاً تعداد الماس مورد نظر را انتخاب کنید:"
    try:
        await event.edit(display_text, buttons=buttons)
    except Exception as e:
        print(f"Error editing buy balance menu: {e}")


@bot.on(events.CallbackQuery(pattern=b"num_(.+)$"))
async def number_input(event):
    user_id = event.sender_id
    number = event.data.decode().split("_")[1]
    current_amount = user_purchase_amount.get(user_id, "0")

    if isinstance(current_amount, dict):
        current_amount = "0"

    if number == "00":
        new_amount = "0" if current_amount == "0" else current_amount + "00"
    else:
        new_amount = current_amount + number

    if len(new_amount) > 10:
        await event.answer("مقدار وارد شده جهت خرید بسیار بزرگ است!", alert=True)
        return

    if new_amount.startswith("0") and len(new_amount) > 1:
        new_amount = new_amount.lstrip("0")
    if not new_amount:
        new_amount = "0"

    user_purchase_amount[user_id] = new_amount

    buttons = [
        [cbtn("1", b"num_1", style="primary"), cbtn("2", b"num_2", style="primary"), cbtn("3", b"num_3", style="primary")],
        [cbtn("4", b"num_4", style="primary"), cbtn("5", b"num_5", style="primary"), cbtn("6", b"num_6", style="primary")],
        [cbtn("7", b"num_7", style="primary"), cbtn("8", b"num_8", style="primary"), cbtn("9", b"num_9", style="primary")],
        [cbtn("0", b"num_0", style="primary"), cbtn("۰۰", b"num_00", style="primary")],
        [cbtn("تایید", b"confirm_amount", style="success"), cbtn("حذف", b"clear_amount", style="danger")],
        [cbtn("برگشت", b"back", style="danger")],
    ]

    current_amount_str = user_purchase_amount.get(user_id, "0")
    if isinstance(current_amount_str, dict):
        current_amount_str = "0"
    try:
        black_amount = int(current_amount_str)
    except ValueError:
        black_amount = 0
    amount = black_amount * 25

    display_text = f"خرید موجودی\n\nتعداد الماس: {black_amount:,}\nمبلغ: {amount:,} تومان\n\nلطفاً تعداد الماس مورد نظر را انتخاب کنید:"
    try:
        await event.edit(display_text, buttons=buttons)
        await event.answer()
    except Exception as e:
        print(f"Error editing number input: {e}")


@bot.on(events.CallbackQuery(data=b"clear_amount"))
async def clear_amount(event):
    user_id = event.sender_id
    user_purchase_amount[user_id] = "0"

    buttons = [
        [cbtn("1", b"num_1", style="primary"), cbtn("2", b"num_2", style="primary"), cbtn("3", b"num_3", style="primary")],
        [cbtn("4", b"num_4", style="primary"), cbtn("5", b"num_5", style="primary"), cbtn("6", b"num_6", style="primary")],
        [cbtn("7", b"num_7", style="primary"), cbtn("8", b"num_8", style="primary"), cbtn("9", b"num_9", style="primary")],
        [cbtn("0", b"num_0", style="primary"), cbtn("۰۰", b"num_00", style="primary")],
        [cbtn("تایید", b"confirm_amount", style="success"), cbtn("حذف", b"clear_amount", style="danger")],
        [cbtn("برگشت", b"back", style="danger")],
    ]

    display_text = "خرید موجودی\n\nتعداد الماس: 0\nمبلغ: 0 تومان\n\nلطفاً تعداد الماس مورد نظر را انتخاب کنید:"
    try:
        await event.edit(display_text, buttons=buttons)
        await event.answer()
    except Exception as e:
        print(f"Error editing clear amount: {e}")


@bot.on(events.CallbackQuery(data=b"confirm_amount"))
async def confirm_amount(event):
    user_id = event.sender_id
    current_amount_str = user_purchase_amount.get(user_id, "0")

    if isinstance(current_amount_str, dict):
        await event.answer("خطای داخلی: مقدار خرید نامعتبر.", alert=True)
        return

    try:
        black_amount = int(current_amount_str)
    except ValueError:
        black_amount = 0

    if black_amount <= 0:
        await event.answer("لطفاً مقدار معتبر وارد کنید!", alert=True)
        return

    amount = black_amount * 25
    card_number = get_setting(ADMIN_ID, "card_number", "تنظیم نشده")
    card_holder = get_setting(ADMIN_ID, "card_holder", "تنظیم نشده")

    invoice_text = f"""فاکتور خرید الماس به تعداد **{black_amount:,}** الماس ایجاد شد

شماره کارت: `{card_number}`
به نام: {card_holder}
مبلغ قابل پرداخت: {amount:,} تومان

بعد از پرداخت، رسید تراکنش را ارسال کنید"""

    buttons = [[cbtn("لغو و بازگشت", b"back", style="danger")]]
    user_clients[user_id] = {"step": "receipt", "amount": amount, "black_amount": black_amount}
    try:
        await event.edit(invoice_text, buttons=buttons)
        await event.answer()
    except Exception as e:
        print(f"Error editing confirm amount: {e}")


@bot.on(events.CallbackQuery(data=b"manage_self"))
async def manage_self(event):
    user_id = event.sender_id
    init_user_db(user_id)
    session_data = get_self_session(user_id)

    if not session_data:
        status_text = "🤖 مدیریت سلف"
        buttons = [
            [cbtn("فعالسازی سلف", b"buy_self", style="success")],
            [cbtn("بازگشت", b"back", style="danger")],
        ]
    else:
        status_text = "🤖 مدیریت سلف"
        buttons = [
            [cbtn("روشن کردن", b"enable_self", style="success"), cbtn("خاموش کردن", b"disable_self", style="danger")],
            [cbtn("حذف سلف", b"remove_completely_self", style="danger")],
            [cbtn("بازگشت", b"back", style="primary")],
        ]

    try:
        await event.edit(status_text, buttons=buttons)
        await event.answer()
    except Exception as e:
        print(f"Error editing manage self: {e}")


@bot.on(events.CallbackQuery(data=b"enable_self"))
async def enable_self(event):
    user_id = event.sender_id
    session_data = get_self_session(user_id)
    if session_data:
        session_string, sub_type, _, _ = session_data
        activate_existing_session(user_id)
        stop_self_py(user_id)
        await asyncio.sleep(0.5)
        run_self_py(session_string, sub_type, user_id)
        await event.answer("سلف با موفقیت روشن شد.", alert=True)
    else:
        await event.answer("سشن یافت نشد.", alert=True)
    await manage_self(event)


@bot.on(events.CallbackQuery(data=b"disable_self"))
async def disable_self(event):
    user_id = event.sender_id
    deactivate_self_session(user_id)
    stop_self_py(user_id)
    await event.answer("سلف به صورت موقت خاموش شد.", alert=True)
    await manage_self(event)


@bot.on(events.CallbackQuery(data=b"remove_completely_self"))
async def remove_completely_self(event):
    user_id = event.sender_id
    stop_self_py(user_id)
    delete_self_session_completely(user_id)
    await event.answer("سلف شما به صورت کامل حذف شد.", alert=True)
    await manage_self(event)


# ---------- تایید و رد پرداخت فاکتورها ----------
async def finish_invoice(event, approved):
    if not is_admin(event.sender_id):
        await event.answer("شما دسترسی ندارید!", alert=True)
        return
    key = (event.chat_id, event.message_id)
    if key in processed_invoices:
        await event.answer("این فاکتور قبلاً بررسی شده است.", alert=True)
        return
    try:
        _, user, amount, diamonds = event.data.decode().split("_")
        user_id, amount, black_amount = int(user), int(amount), int(diamonds)
    except Exception:
        await event.answer("خطای داده!", alert=True)
        return
    processed_invoices.add(key)
    if approved:
        init_user_db(user_id)
        db = get_user_db(user_id)
        cur = db.cursor()
        cur.execute("UPDATE users SET balance = balance + ? WHERE user_id = ?", (black_amount, user_id))
        db.commit()
        db.close()
        user_notice = f"✅ پرداخت شما تایید شد.\n{black_amount:,} الماس به حساب شما اضافه شد."
        status = "تایید شده ✅"
    else:
        user_notice = "❌ پرداخت شما رد شد. لطفاً با پشتیبانی تماس بگیرید."
        status = "رد شده ❌"
    try:
        await bot.send_message(user_id, user_notice)
    except Exception as e:
        print(f"Invoice user notice: {e}")
    try:
        status_text = (event.message.message or "#خرید_موجودی").replace("وضعیت: نامشخص ⚠️", f"وضعیت: {status}")
        await event.delete()
        for adm in get_broadcast_admins():
            try:
                await bot.send_message(adm, status_text)
            except:
                pass
    except Exception as e:
        print(f"Invoice status update: {e}")
    await event.answer("پرداخت تایید شد." if approved else "پرداخت رد شد.")


@bot.on(events.CallbackQuery(pattern=rb"confirm_(\d+)_(\d+)_(\d+)"))
async def confirm(event):
    await finish_invoice(event, True)


@bot.on(events.CallbackQuery(pattern=rb"reject_(\d+)_(\d+)_(\d+)"))
async def reject(event):
    await finish_invoice(event, False)


# ---------- ریستارت همه سلف‌ها ----------
@bot.on(events.CallbackQuery(data=b"restart_self_all"))
async def restart_all_selfs_handler(event):
    if not is_admin(event.sender_id):
        await event.answer("شما دسترسی ندارید!", alert=True)
        return

    initial_text = "در حال شروع فرآیند ریستارت سلف های فعال کاربران..."
    try:
        await event.edit(initial_text)
    except Exception:
        await event.answer("در حال ریستارت...")

    try:
        count = await restart_all_selfs()
        await event.edit(f"فرآیند ریستارت با موفقیت انجام شد. {count} سلف کاربر ریستارت شدند.")
    except Exception as e:
        print(f"Error restarting all selfs: {e}")
        try:
            await event.edit("خطا در ریستارت سلف ها. جزئیات خطا در کنسول ثبت شد.")
        except:
            pass

    await asyncio.sleep(3)
    await send_panel(event)


# ---------- پنل هوش مصنوعی گوگل ----------
async def open_ai_panel(event):
    if not is_admin(event.sender_id):
        return
    api_key = get_setting(ADMIN_ID, "gemini_api_key", "")
    masked_key = (api_key[:6] + "..." + api_key[-4:]) if api_key else "❌ ثبت نشده"
    model_name = get_setting(ADMIN_ID, "gemini_model", "gemini-3.8-flash")
    prompt = get_setting(ADMIN_ID, "gemini_prompt", "تو یک دستیار هوشمند و توانمند تلگرام هستی.")

    text = f"""🤖 **مدیریت هوش مصنوعی Google Studio**

🔹 **مدل فعال فعلی:** `{model_name}`
🔹 **کلید API گوگل:** `{masked_key}`
🔹 **پرامپت پایه سیستمی:**
__{prompt[:120]}...__"""

    buttons = [
        [cbtn("🔑 تنظیم API Key", b"set_ai_key", style="primary")],
        [cbtn("⚡ انتخاب خودکار مدل (زنده از گوگل)", b"choose_ai_model", style="success")],
        [cbtn("📝 ویرایش پرامپت پایه", b"set_ai_prompt", style="primary")],
        [cbtn("👁 مشاهده پرامپت فعلی", b"view_current_prompt", style="primary")],
        [cbtn("🔙 بازگشت به پنل اصلی", b"admin_back", style="danger")],
    ]
    try:
        await event.edit(text, buttons=buttons)
    except Exception:
        await event.reply(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"manage_ai"))
async def manage_ai_handler(event):
    await open_ai_panel(event)


@bot.on(events.CallbackQuery(data=b"view_current_prompt"))
async def view_current_prompt_handler(event):
    if not is_admin(event.sender_id):
        return
    sender = await event.get_sender()
    full_prompt = get_complete_system_prompt(sender, event.sender_id)

    prompt_display = (
        "📋 **پرامپت سیستمی کامل هوش مصنوعی (همراه با داده‌های متصل):**\n\n"
        f"```text\n{full_prompt}\n```"
    )
    buttons = [[cbtn("🔙 بازگشت به پنل هوش مصنوعی", b"manage_ai", style="danger")]]
    await event.edit(prompt_display, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"set_ai_key"))
async def set_ai_key_handler(event):
    if not is_admin(event.sender_id):
        return
    user_clients[event.sender_id] = {"step": "set_ai_key"}
    await event.edit("لطفاً کلید Google Gemini API جدید را ارسال کنید:", buttons=[[cbtn("بازگشت", b"manage_ai", style="danger")]])


@bot.on(events.CallbackQuery(data=b"set_ai_prompt"))
async def set_ai_prompt_handler(event):
    if not is_admin(event.sender_id):
        return
    user_clients[event.sender_id] = {"step": "set_ai_prompt"}
    await event.edit("متن پرامپت سیستمی جدید را ارسال کنید:", buttons=[[cbtn("بازگشت", b"manage_ai", style="danger")]])


@bot.on(events.CallbackQuery(data=b"choose_ai_model"))
async def choose_ai_model_handler(event):
    if not is_admin(event.sender_id):
        return
    api_key = get_setting(ADMIN_ID, "gemini_api_key", "")
    if not api_key:
        await event.answer("⚠️ ابتدا باید کلید API را ثبت کنید!", alert=True)
        return

    await event.answer("⏳ در حال دریافت لیست مدل‌ها از گوگل...")
    models = await asyncio.to_thread(get_ai_models, api_key)
    if not models:
        await event.edit("❌ مدلی یافت نشد یا کلید API نامعتبر است.", buttons=[[cbtn("بازگشت", b"manage_ai", style="danger")]])
        return

    active_model = get_setting(ADMIN_ID, "gemini_model", "gemini-3.8-flash")
    buttons = []
    for m in models:
        prefix = "✅ " if m == active_model else ""
        buttons.append([cbtn(f"{prefix}{m}", f"setmodel_{m}".encode(), style="primary")])
    if active_model not in models:
        buttons.insert(0, [cbtn(f"✅ {active_model}", f"setmodel_{active_model}".encode(), style="primary")])
    buttons.append([cbtn("بازگشت", b"manage_ai", style="danger")])

    await event.edit("یک مدل را جهت فعال‌سازی انتخاب کنید:", buttons=buttons)


@bot.on(events.CallbackQuery(pattern=b"setmodel_(.+)"))
async def set_chosen_model(event):
    if not is_admin(event.sender_id):
        return
    model = event.data.decode().split("setmodel_")[1]
    set_setting(ADMIN_ID, "gemini_model", model)
    await event.answer(f"مدل فعال به {model} تغییر یافت.", alert=True)
    await open_ai_panel(event)


# ---------- بکاپ و بازیابی ----------
def _backup_back_buttons():
    return [[cbtn("🔙 بازگشت", b"backup_menu", style="danger")]]


@bot.on(events.CallbackQuery(data=b"backup_menu"))
async def backup_menu_handler(event):
    if event.sender_id not in PRIMARY_ADMINS:
        await event.answer("فقط ادمین اصلی دسترسی دارد!", alert=True)
        return
    user_clients.pop(event.sender_id, None)
    text = (
        "💾 **بکاپ و بازیابی**\n\n"
        "بکاپ شامل: دیتابیس همهٔ کاربران (موجودی، سلف‌های فعال و سشن‌ها، تنظیمات هوش مصنوعی و کارت)، "
        "ادمین‌ها و جوین اجباری، محصولات و تنظیمات همهٔ سلف‌ها است.\n\n"
        "⚠️ فایل بکاپ شامل سشن اکانت کاربران است؛ آن را جای امن نگه دار و به کسی نده."
    )
    buttons = [
        [cbtn("📤 گرفتن بکاپ", b"backup_create", style="success")],
        [cbtn("📥 بازیابی از بکاپ", b"backup_restore_start", style="primary")],
        [cbtn("🔙 بازگشت به پنل مدیریت", b"admin_back", style="danger")],
    ]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"backup_create"))
async def backup_create_handler(event):
    if event.sender_id not in PRIMARY_ADMINS:
        await event.answer("فقط ادمین اصلی دسترسی دارد!", alert=True)
        return
    await event.answer("⏳ در حال ساخت بکاپ...")
    path = os.path.join(tempfile.gettempdir(), f"nova_backup_{time.strftime('%Y%m%d_%H%M%S')}.zip")
    try:
        info = await asyncio.to_thread(backup_restore.create_backup, path)
        c = info["counts"]
        caption = (
            "✅ بکاپ کامل Nova Self\n"
            f"👤 دیتابیس کاربران: {c['database_users']}\n"
            f"📢 دیتابیس کانال‌ها: {c['database_channels']}\n"
            f"🛍 محصولات: {c['database_products']}\n"
            f"⚙️ تنظیمات سلف‌ها: {'✅' if info['has_config'] else '—'}\n\n"
            "برای بازیابی همین فایل را در بخش «بازیابی از بکاپ» بفرست."
        )
        await bot.send_file(event.chat_id, path, caption=caption, force_document=True)
        await event.edit("✅ بکاپ ساخته و ارسال شد.", buttons=_backup_back_buttons())
    except Exception as e:
        print(f"Backup error: {e}")
        await event.edit(f"❌ خطا در ساخت بکاپ: {e}", buttons=_backup_back_buttons())
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


@bot.on(events.CallbackQuery(data=b"backup_restore_start"))
async def backup_restore_start_handler(event):
    if event.sender_id not in PRIMARY_ADMINS:
        await event.answer("فقط ادمین اصلی دسترسی دارد!", alert=True)
        return
    user_clients[event.sender_id] = {"step": "restore_backup"}
    await event.edit(
        "📥 **بازیابی از بکاپ**\n\n"
        "فایل zip بکاپ را همین‌جا بفرست.\n"
        "⚠️ همهٔ دیتای فعلی با بکاپ جایگزین می‌شود (قبلش خودکار یک بکاپ ایمنی از وضعیت فعلی گرفته می‌شود) "
        "و سلف‌های فعال ریستارت می‌شوند.",
        buttons=_backup_back_buttons(),
    )


async def handle_restore_upload(event):
    user_id = event.sender_id
    if user_id not in PRIMARY_ADMINS:
        user_clients.pop(user_id, None)
        await event.reply("❌ فقط ادمین اصلی دسترسی دارد.")
        return
    if not event.message.document:
        await event.reply("❌ لطفاً فایل zip بکاپ را بفرست.", buttons=_backup_back_buttons())
        return

    user_clients.pop(user_id, None)
    path = os.path.join(tempfile.gettempdir(), f"restore_{user_id}_{int(time.time())}.zip")
    status = await event.reply("⏳ در حال دریافت و بررسی فایل...")
    try:
        await event.message.download_media(file=path)
        await asyncio.to_thread(backup_restore.validate_backup, path)

        await status.edit("⏳ در حال توقف سلف‌ها و بازیابی...")
        for uid, _, _ in get_all_active_sessions():
            stop_self_py(uid)
        await asyncio.sleep(1)

        result = await asyncio.to_thread(backup_restore.restore_backup, path)
        init_channel_db()
        for adm in PRIMARY_ADMINS:
            init_user_db(adm)

        count = await restart_all_selfs()
        r = result["restored"]
        await status.edit(
            "✅ بازیابی کامل شد.\n"
            f"🕒 تاریخ بکاپ: {result['created']}\n"
            f"👤 کاربران: {r.get('database_users', 0)} | 📢 کانال‌ها: {r.get('database_channels', 0)} | 🛍 محصولات: {r.get('database_products', 0)}\n"
            f"⚙️ تنظیمات سلف‌ها: {'✅' if result['config'] else '—'}\n"
            f"♻️ سلف‌های ریستارت‌شده: {count}",
            buttons=[[cbtn("🔙 بازگشت به پنل مدیریت", b"admin_back", style="danger")]],
        )
    except backup_restore.BackupError as e:
        await status.edit(f"❌ {e}", buttons=_backup_back_buttons())
    except Exception as e:
        print(f"Restore error: {e}")
        await status.edit(f"❌ خطا در بازیابی: {e}", buttons=_backup_back_buttons())
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


# ---------- پنل مدیریت ----------
async def send_panel(event):
    user_id = event.sender_id
    if not is_admin(user_id):
        return

    bot_enabled = get_setting(ADMIN_ID, "bot_enabled", "1")

    db_path = "database_users"
    total_users = 0
    if os.path.exists(db_path):
        for filename in os.listdir(db_path):
            if filename.startswith("user_") and filename.endswith(".db"):
                total_users += 1

    status_text = f"""
وضعیت فعلی ربات:
وضعیت ربات: {"روشن" if bot_enabled == "1" else "خاموش"}
تعداد کل کاربران: {total_users}
"""

    buttons = [
        [cbtn(f"روشن/خاموش ربات ({'روشن' if bot_enabled == '1' else 'خاموش'})", b"toggle_bot", style="primary")],
        [cbtn("🔐 جوین اجباری", b"manage_force_join", style="primary")],
        [cbtn("بن کاربر", b"ban_user", style="danger"), cbtn("آن بن کاربر", b"unban_user", style="success")],
        [cbtn("➕ افزایش موجودی", b"increase_balance", style="success"), cbtn("➖ کسر موجودی", b"decrease_balance", style="danger")],
        [cbtn("مدیریت هوش مصنوعی 🤖", b"manage_ai", style="success")],
        [cbtn("مدیریت کارت", b"manage_card", style="primary")],
        [cbtn("ریستارت سلف کاربران", b"restart_self_all", style="primary")],
        [cbtn("ارسال همگانی", b"broadcast", style="success"), cbtn("فوروارد همگانی", b"forward_all", style="primary")],
    ]

    if int(user_id) in PRIMARY_ADMINS:
        buttons.insert(6, [cbtn("مدیریت ادمین‌ها", b"manage_admins", style="primary")])
        buttons.insert(7, [cbtn("💾 بکاپ و بازیابی", b"backup_menu", style="success")])

    buttons.append([cbtn("بازگشت", b"back", style="danger")])

    text = f"به پنل مدیریت خوش آمدید 👋\n{status_text}"
    try:
        await event.edit(text, buttons=buttons)
    except Exception:
        try:
            await event.reply(text, buttons=buttons)
        except Exception as e:
            print(f"Error sending admin panel: {e}")


@bot.on(events.CallbackQuery(data=b"manage_card"))
async def manage_card_handler(event):
    if not is_admin(event.sender_id):
        return
    card = get_setting(ADMIN_ID, "card_number", "تنظیم نشده")
    holder = get_setting(ADMIN_ID, "card_holder", "تنظیم نشده")
    text = f"💳 **مدیریت کارت بانکی**\n\nشماره کارت فعلی: `{card}`\nنام دارنده کارت: `{holder}`"
    buttons = [
        [cbtn("تنظیم کارت", b"set_card", style="success"), cbtn("دارنده کارت", b"set_card_holder", style="success")],
        [cbtn("بازگشت", b"admin_back", style="danger")]
    ]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"manage_admins"))
async def manage_admins_handler(event):
    if int(event.sender_id) not in PRIMARY_ADMINS:
        await event.answer("فقط ادمین‌های اصلی دسترسی دارند!", alert=True)
        return
    admins = get_all_admins()
    primary_text = "\n".join([f"ID: `{a}` (مالک اولیه)" for a in PRIMARY_ADMINS])
    other_text = "\n".join([f"ID: `{a}`" for a in admins]) if admins else "هیچ ادمین دیگری ثبت نشده است."
    text = f"لیست ادمین‌های ربات:\n\n{primary_text}\n\nسایر ادمین‌ها:\n{other_text}"
    buttons = [
        [cbtn("➕ افزودن ادمین", b"add_admin", style="success"), cbtn("➖ حذف ادمین", b"remove_admin", style="danger")],
        [cbtn("بازگشت", b"admin_back", style="primary")]
    ]
    await event.edit(text, buttons=buttons)


@bot.on(events.CallbackQuery(data=b"add_admin"))
async def add_admin_btn(event):
    if int(event.sender_id) not in PRIMARY_ADMINS:
        return
    await event.edit("آیدی عددی یا یوزرنیم کاربر را برای ادمین شدن بفرستید:", buttons=[[cbtn("بازگشت", b"manage_admins", style="danger")]])
    user_clients[event.sender_id] = {"step": "add_admin"}


@bot.on(events.CallbackQuery(data=b"remove_admin"))
async def remove_admin_btn(event):
    if int(event.sender_id) not in PRIMARY_ADMINS:
        return
    await event.edit("آیدی عددی ادمین را برای حذف بفرستید:", buttons=[[cbtn("بازگشت", b"manage_admins", style="danger")]])
    user_clients[event.sender_id] = {"step": "remove_admin"}


@bot.on(events.CallbackQuery(data=b"set_card_holder"))
async def set_card_holder(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("نام دارنده کارت را وارد کنید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "set_card_holder"}


@bot.on(events.CallbackQuery(data=b"admin_panel"))
async def admin_panel_handler(event):
    if not is_admin(event.sender_id):
        await event.answer("شما دسترسی ندارید!", alert=True)
        return
    await send_panel(event)


@bot.on(events.CallbackQuery(data=b"toggle_bot"))
async def toggle_bot(event):
    if not is_admin(event.sender_id):
        return
    current = get_setting(ADMIN_ID, "bot_enabled", "1")
    new = "0" if current == "1" else "1"
    set_setting(ADMIN_ID, "bot_enabled", new)
    await send_panel(event)


@bot.on(events.CallbackQuery(data=b"admin_back"))
async def admin_back(event):
    if not is_admin(event.sender_id):
        return
    user_clients.pop(event.sender_id, None)
    await send_panel(event)


@bot.on(events.CallbackQuery(data=b"broadcast"))
async def broadcast(event):
    if not is_admin(event.sender_id):
        return
    user_clients[event.sender_id] = {"step": "broadcast"}
    await event.edit("متن پیام ارسال همگانی را بفرستید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])


@bot.on(events.CallbackQuery(data=b"forward_all"))
async def forward_all(event):
    if not is_admin(event.sender_id):
        return
    user_clients[event.sender_id] = {"step": "forward_all"}
    await event.edit("پیامی را که می‌خواهید برای همه فوروارد شود ارسال کنید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])


@bot.on(events.CallbackQuery(data=b"ban_user"))
async def ban_user(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("آیدی کاربر را وارد کنید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "ban"}


@bot.on(events.CallbackQuery(data=b"unban_user"))
async def unban_user(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("آیدی کاربر را وارد کنید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "unban"}


@bot.on(events.CallbackQuery(data=b"increase_balance"))
async def increase_balance(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("فرمت: آیدی مقدار\nمثال: 123456789 100", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "increase_balance"}


@bot.on(events.CallbackQuery(data=b"decrease_balance"))
async def decrease_balance(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("فرمت: آیدی مقدار\nمثال: 123456789 100", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "decrease_balance"}


@bot.on(events.CallbackQuery(data=b"set_card"))
async def set_card(event):
    if not is_admin(event.sender_id):
        return
    await event.edit("شماره کارت را به صورت 16 رقمی وارد کنید:", buttons=[[cbtn("بازگشت", b"admin_back", style="danger")]])
    user_clients[event.sender_id] = {"step": "set_card"}


# ---------- نگهبان سلف‌ها (بعد از دیپلوی/کرش، سلف‌های فعال دوباره بالا می‌آیند) ----------
_watchdog_restarts = {}


def _self_is_running(user_id):
    try:
        result = subprocess.run(
            ["pgrep", "-f", rf"self\.py .* {user_id}$"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        )
        return result.returncode == 0
    except Exception:
        return True  # اگر pgrep نبود، دوباره‌اجرا نکن تا پردازش تکراری ساخته نشود


async def selfs_watchdog():
    await asyncio.sleep(5)
    while True:
        try:
            for proc in list(_self_procs.values()):
                proc.poll()  # جلوگیری از پردازش‌های zombie
            now = time.time()
            for user_id, session_string, sub_type in get_all_active_sessions():
                if _self_is_running(user_id):
                    continue
                history = [t for t in _watchdog_restarts.get(user_id, []) if now - t < 3600]
                if len(history) >= 6:  # سشن خراب → حلقه ری‌استارت نساز
                    continue
                history.append(now)
                _watchdog_restarts[user_id] = history
                print(f"[watchdog] restarting self for user {user_id}")
                run_self_py(session_string, sub_type, user_id)
                await asyncio.sleep(1)
        except Exception as e:
            print(f"[watchdog] error: {e}")
        await asyncio.sleep(60)


bot.loop.create_task(selfs_watchdog())

# ---------- اجرای ربات ----------
print("Bot is running...")
bot.run_until_disconnected()
