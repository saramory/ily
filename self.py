# self.py
import sys
import asyncio
import re
import random
import time
import json
import os
import io
import traceback
import html
import ast
import logging
from datetime import datetime, timedelta
import pytz
from telethon import TelegramClient, events, functions, types
from telethon.sessions import StringSession
from telethon.errors import FloodWaitError, TimeoutError
from telethon.tl.functions.account import UpdateProfileRequest, UpdateStatusRequest, UpdateEmojiStatusRequest
from telethon.tl.functions.messages import (
    SendReactionRequest, ImportChatInviteRequest, SendMediaRequest, 
    DeleteMessagesRequest, GetStickerSetRequest, GetCustomEmojiDocumentsRequest
)
from telethon.tl.types import (
    ReactionEmoji, MessageEntityTextUrl, InputMediaUploadedPhoto, 
    InputMediaUploadedDocument, EmojiStatus, EmojiStatusEmpty,
    InputStickerSetShortName, DocumentAttributeAudio, InputMediaDice
)
from telethon.tl.functions.channels import CreateChannelRequest, LeaveChannelRequest, GetParticipantRequest, GetFullChannelRequest
from telethon.tl.functions.messages import GetFullChatRequest
import config
from nova_ai import assistant_answer, ai_settings, AssistantError
from nova_media import compose_banner
from nova_commands import valid_command
from collections import OrderedDict
import aiohttp

if len(sys.argv) < 4:
    print("Usage: python self.py <session_string> <sub_type> <user_id>")
    sys.exit(1)

SESSION_STRING = sys.argv[1]
SUB_TYPE = sys.argv[2]
try:
    USER_ID = int(sys.argv[3])
except ValueError:
    print("Error: <user_id> must be an integer.")
    sys.exit(2)

app = TelegramClient(
    StringSession(SESSION_STRING),
    api_id=config.API_ID,
    api_hash=config.API_HASH
)

# ==================== متغیرهای وضعیت ====================
clock_enabled = False
clock_task = None
anti_edit = False
anti_delete = False
command_prefix = ""
card_data = {"number": "تنظیم نشده", "name": "تنظیم نشده"}
msg_cache = {}

# تنظیمات هوش مصنوعی Google Studio
GEMINI_API_KEY = config.GEMINI_API_KEY
GEMINI_MODEL = config.GEMINI_MODEL

logging.basicConfig(level=getattr(logging, os.getenv("LOG_LEVEL", "INFO").upper(), logging.INFO), format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger(__name__)

# ساعت پرمیوم
premium_clock_enabled = False
premium_clock_task = None
current_cached_hour = ""
hour_emojis_cache = {}

# تبچی
tabchi_enabled = False
banners = {}
active_tasks = {}
banner_id_counter = 0

# ریکت
auto_react_enabled = False
reactions = {}

# فیلتر کلمات
filter_enabled = False
filter_words = []

# سکوت
mute_pvs = []
mute_groups = {}

# دشمن و دوست
enemies_pvs = []
enemies_groups = {}
friends_pvs = []
friends_groups = {}

# منشی (با تایم‌دار)
smart_histories = OrderedDict()
smart_busy = set()
smart_last_reply = {}
smart_error_notified_at = 0
smart_locks = {}

secretary_enabled = False
secretary_text = ""
secretary_timeout = 60
secretary_last_reply = {}

# قفل پیوی
pv_lock_enabled = False
media_locks = {"gif": False, "music": False, "sticker": False, "photo": False, "video": False, "voice": False, "file": False}

# سین خودکار
auto_seen_enabled = False

# ذخیره تایم‌دار
time_save_enabled = False

# پاسخ خودکار
auto_answer_enabled = False
auto_questions = []
auto_answers = []

# انلاینی
online_mode_enabled = False

# عضویت اجباری پیوی
forced_join_enabled = False
forced_channels = []

# فضول پروفایل
spy_users = []

# افکت متن
text_effect_enabled = False
text_effect_type = "bold"

# دیکشنری داینامیک کانفیگ مشترک
shared_config = {}

# ==================== لیست فونت‌های ساعت نام ====================
clock_font_index = 0
CLOCK_FONTS = [
    ["𝟶", "𝟷", "𝟸", "𝟹", "𝟺", "𝟻", "𝟼", "𝟽", "𝟾", "𝟿"],
    ["⓪", "①", "②", "③", "④", "⑤", "⑥", "⑦", "⑧", "⑨"],
    ["𝟬", "𝟭", "𝟮", "𝟯", "𝟰", "𝟱", "𝟲", "𝟳", "𝟴", "𝟵"],
    ["𝟢", "𝟣", "𝟤", "𝟥", "𝟦", "𝟧", "𝟨", "𝟩", "𝟪", "𝟫"],
    ["０", "۱", "۲", "۳", "۴", "۵", "۶", "۷", "۸", "۹"],
    ["₀", "₁", "₂", "₃", "₄", "₅", "₆", "₇", "₈", "₉"],
    ["⁰", "¹", "²", "³", "⁴", "⁵", "⁶", "⁷", "⁸", "⁹"],
    ["𝟎", "𝟏", "𝟐", "𝟑", "𝟒", "𝟓", "𝟔", "𝟕", "𝟖", "𝟗"],
    ["𝟘", "𝟙", "𝟚", "𝟛", "𝟜", "𝟝", "𝟞", "𝟟", "𝟠", "𝟡"],
    ["ʘ", "❶", "❷", "❸", "❹", "❺", "❻", "❼", "❽", "❾"]
]

# دیکشنری نام‌های ارزها و سمبل‌ها (همگی با نام GRAM برای تون و گرام)
CURRENCY_ALIASES = {
    "تون": ("GRAM", "💎", "ton"),
    "گرام": ("GRAM", "💎", "ton"),
    "ton": ("GRAM", "💎", "ton"),
    "gram": ("GRAM", "💎", "ton"),
    "ترون": ("TRX", "💎", "trx"),
    "trx": ("TRX", "💎", "trx"),
    "دلار": ("USD", "💱", "usdt"),
    "تتر": ("USDT", "💵", "usdt"),
    "usdt": ("USDT", "💵", "usdt"),
    "usd": ("USD", "💱", "usdt"),
    "بیتکوین": ("BTC", "🪙", "btc"),
    "بیت": ("BTC", "🪙", "btc"),
    "btc": ("BTC", "🪙", "btc"),
    "اتریوم": ("ETH", "🔷", "eth"),
    "اتر": ("ETH", "🔷", "eth"),
    "eth": ("ETH", "🔷", "eth"),
    "سولانا": ("SOL", "🟣", "sol"),
    "sol": ("SOL", "🟣", "sol"),
    "دوج": ("DOGE", "🐶", "doge"),
    "دوجکوین": ("DOGE", "🐶", "doge"),
    "doge": ("DOGE", "🐶", "doge"),
    "نات": ("NOT", "🪙", "not"),
    "ناتکوین": ("NOT", "🪙", "not"),
    "not": ("NOT", "🪙", "not")
}

# ==================== توابع کمکی ====================

def to_math_italic(text: str) -> str:
    if not text:
        return text
    normal = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    italic = "𝘢𝘣𝘤𝘥𝘦𝘧𝘨𝘩𝘪𝘫𝘬𝘭𝘮𝘯𝘰𝘱𝘲𝘳𝘴𝘵𝘶𝘷𝘸𝘹𝘺𝘻𝘈𝘉𝘊𝘋𝘌𝘍𝘎𝘏𝘐𝘑𝘒𝘓𝘔𝘕𝘖𝘗𝘘𝘙𝘚𝘛𝘜𝘝𝘞𝘟𝘠𝘡0123456789"
    trans = str.maketrans(normal, italic)
    return text.translate(trans)

def calculate(expression):
    """Safely evaluate basic arithmetic without eval()."""
    try:
        expression = expression.replace(" ", "").replace("×", "*").replace("÷", "/").replace("^", "**")
        if not expression or len(expression) > 200:
            return None, "عبارت نامعتبر است"

        tree = ast.parse(expression, mode="eval")
        allowed_binops = (ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.Pow, ast.FloorDiv)
        allowed_unary = (ast.UAdd, ast.USub)

        def _eval(node):
            if isinstance(node, ast.Expression):
                return _eval(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
                return node.value
            if isinstance(node, ast.BinOp) and isinstance(node.op, allowed_binops):
                left, right = _eval(node.left), _eval(node.right)
                if isinstance(node.op, ast.Pow) and (abs(right) > 100 or abs(left) > 10**12):
                    raise ValueError("توان بیش از حد بزرگ است")
                return {
                    ast.Add: lambda: left + right, ast.Sub: lambda: left - right,
                    ast.Mult: lambda: left * right, ast.Div: lambda: left / right,
                    ast.Mod: lambda: left % right, ast.Pow: lambda: left ** right,
                    ast.FloorDiv: lambda: left // right,
                }[type(node.op)]()
            if isinstance(node, ast.UnaryOp) and isinstance(node.op, allowed_unary):
                value = _eval(node.operand)
                return value if isinstance(node.op, ast.UAdd) else -value
            raise ValueError("عبارت نامعتبر است")

        result = _eval(tree)
        if isinstance(result, (int, float)) and abs(result) > 10**100:
            return None, "نتیجه بیش از حد بزرگ است"
        return result, None
    except ZeroDivisionError:
        return None, "تقسیم بر صفر مجاز نیست"
    except (SyntaxError, ValueError, TypeError, OverflowError) as exc:
        return None, str(exc) if str(exc) else "عبارت نامعتبر است"

def get_random_insult():
    insults = [
        "کیرم تو خارت", "بصیک بچه کونی", "کونی", "بی ناموس", "حرومزاده",
        "مادر جنده", "پدر سگ", "خاک تو سرت", "کصخل", "گوه خور"
    ]
    return random.choice(insults)

def get_random_beautiful():
    beautiful = [
        "کنار تو بودن آرامش بخش ترین جای دنیاست",
        "تو بهترینی", "دوست دارم", "عشق منی",
        "چشمات قشنگه", "دوستت دارم عزیزم", "تو نوری"
    ]
    return random.choice(beautiful)

async def check_user_joined_channels(user_id):
    if not forced_join_enabled or not forced_channels:
        return True, []
    
    not_joined = []
    for channel in forced_channels:
        try:
            channel_entity = await app.get_entity(channel)
            await app(GetParticipantRequest(channel=channel_entity, participant=user_id))
        except Exception:
            not_joined.append(f"@{channel.replace('@', '')}")
    
    return len(not_joined) == 0, not_joined

def apply_text_effect(text, effect_type):
    if not text:
        return text
    
    lines = text.split('\n')
    formatted_lines = []
    
    for line in lines:
        if not line.strip():
            formatted_lines.append(line)
            continue

        safe_line = html.escape(line)
        if effect_type == "bold":
            formatted_lines.append(f"<b>{safe_line}</b>")
        elif effect_type == "italic":
            formatted_lines.append(f"<i>{safe_line}</i>")
        elif effect_type == "underline":
            formatted_lines.append(f"<u>{safe_line}</u>")
        elif effect_type == "strike":
            formatted_lines.append(f"<s>{safe_line}</s>")
        elif effect_type == "quote":
            formatted_lines.append(f"<blockquote>{safe_line}</blockquote>")
        elif effect_type == "spoiler":
            formatted_lines.append(f"<tg-spoiler>{safe_line}</tg-spoiler>")
        elif effect_type == "gradient":
            formatted_lines.append(f'<tg-emoji emoji-id="5316571734604790521">✨</tg-emoji> {safe_line}')
        elif effect_type == "type":
            formatted_lines.append(f"<code>{safe_line}</code>")
        else:
            formatted_lines.append(safe_line)
    
    return '\n'.join(formatted_lines)

def update_json_config(key, value):
    try:
        all_data = {}
        if os.path.exists(config.CONFIG_FILE):
            with open(config.CONFIG_FILE, "r", encoding="utf-8") as f:
                try: all_data = json.load(f)
                except: all_data = {}
        
        uid_str = str(USER_ID)
        if uid_str not in all_data:
            all_data[uid_str] = {
                "clock_name": "off", "text_effect": "off", "current_effect": "bold",
                "secretary": "off", "anti_delete": "off", "anti_edit": "off",
                "auto_react": "off", "forced_join": "off", "clock_premium": "off"
            }
            
        all_data[uid_str][key] = value
        config_dir = os.path.dirname(os.path.abspath(config.CONFIG_FILE))
        os.makedirs(config_dir, exist_ok=True)
        temp_file = f"{config.CONFIG_FILE}.{os.getpid()}.tmp"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(all_data, f, ensure_ascii=False, indent=4)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp_file, config.CONFIG_FILE)
    except (OSError, json.JSONDecodeError, TypeError) as e:
        logger.exception("Error updating json config: %s", e)

def format_clock_time(time_str, font_idx):
    try:
        font_list = CLOCK_FONTS[font_idx]
    except:
        font_list = CLOCK_FONTS[0]
    result = ""
    for char in time_str:
        if char.isdigit():
            result += font_list[int(char)]
        else:
            result += char
    return result

# ==================== دریافت خودکار و کش ایموجی‌های پک ساعت ====================

async def load_hour_pack_automatically(hour_str: str):
    global hour_emojis_cache, current_cached_hour
    
    hour = int(hour_str)
    if not 0 <= hour <= 23:
        return False
    normalized_hour = f"{hour:02d}"
    pack_short_name = f"minutes_{hour}_by_SelfStickersBot"
    try:
        stickerset = await app(GetStickerSetRequest(
            stickerset=InputStickerSetShortName(short_name=pack_short_name),
            hash=0
        ))
        
        docs = stickerset.documents
        if not docs:
            return False
            
        doc_ids = [d.id for d in docs]
        
        try:
            await app(GetCustomEmojiDocumentsRequest(document_id=doc_ids))
        except Exception:
            pass

        temp_map = {}
        for idx, doc in enumerate(docs):
            m_key = None
            for attr in doc.attributes:
                if hasattr(attr, 'alt') and attr.alt:
                    m = re.findall(r'\d{1,2}', attr.alt)
                    if m:
                        m_key = f"{int(m[-1]):02d}"
                        break
            if not m_key:
                m_key = f"{idx:02d}"
                
            temp_map[m_key] = doc.id

        hour_emojis_cache = temp_map
        current_cached_hour = normalized_hour
        return True
    except Exception as e:
        print(f"Failed to automatically load pack {pack_short_name}: {e}")
        return False

# ==================== هندلر امن برای جلوگیری از تایم‌اوت اینلاین ====================

async def safe_inline_query(bot_username, query, retries=2):
    for attempt in range(retries + 1):
        try:
            results = await asyncio.wait_for(app.inline_query(bot_username, query), timeout=10.0)
            return results
        except (asyncio.TimeoutError, TimeoutError, Exception):
            if attempt < retries:
                await asyncio.sleep(1.0)
                continue
            return None
    return None

# ==================== هندلر داخلی ویس بدون ذخیره روی سرور ====================

def locate_tts_php_script():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = ["voice.php", "tts.php", "speech.php", "text_to_speech.php"]
    for name in candidates:
        full_path = os.path.join(current_dir, name)
        if os.path.isfile(full_path):
            return full_path
    return None

def find_audio_link_deep(target):
    if not target:
        return None
    
    if isinstance(target, str):
        target = target.replace('\\/', '/')
        src_match = re.search(r'src=["\']([^"\']+\.(?:mp3|wav|ogg)[^"\']*)["\']', target, re.IGNORECASE)
        if src_match:
            return src_match.group(1)
        
        audio_direct = re.findall(r'https?://[^\s"\'<>]+\.(?:mp3|wav|ogg)[^\s"\'<>]*', target, re.IGNORECASE)
        if audio_direct:
            return audio_direct[0]
            
        rel_match = re.findall(r'/(?:[a-zA-Z0-9_\-\.]+/)*[a-zA-Z0-9_\-\.]+\.(?:mp3|wav|ogg)', target)
        if rel_match:
            return rel_match[0]
            
        urls = re.findall(r'https?://[^\s"\'<>]+', target)
        for u in urls:
            if any(term in u.lower() for term in ['audio', 'sound', 'voice', 'speech', 'download']):
                return u
        return None

    elif isinstance(target, dict):
        priority_keys = ['audio_url', 'audio', 'url', 'link', 'file', 'src', 'voice', 'sound']
        for pk in priority_keys:
            if pk in target:
                found = find_audio_link_deep(target[pk])
                if found:
                    return found
        for v in target.values():
            found = find_audio_link_deep(v)
            if found:
                return found

    elif isinstance(target, list):
        for item in target:
            found = find_audio_link_deep(item)
            if found:
                return found

    return None

async def call_local_php_tts(text: str, character: str = "woman"):
    php_file = locate_tts_php_script()
    voices = {
        'man': 'wCpDE4gsR6807a59702179cfa9e078954784f43e70FKks86Ob_neural',
        'woman': 'shWiVtImn6807a59702179cfa9e078954784f43e7sY6wpUqA3_neural',
    }
    voice_id = voices.get(character, voices['woman'])

    try:
        target_url = "https://texttospeech.online/home/tryme_action/"
        payload = {
            'csrf_test_name': '39be94db037027744fb8cafd0d9fe321',
            'front_tryme_language': 'fa-IR',
            'front_tryme_voice': voice_id,
            'front_tryme_text': text,
        }
        headers = {
            'Content-Type': 'application/x-www-form-urlencoded',
            'Cookie': 'csrf_cookie_name=39be94db037027744fb8cafd0d9fe321',
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'
        }
        
        async with aiohttp.ClientSession() as session:
            async with session.post(target_url, data=payload, headers=headers, timeout=25) as resp:
                if resp.status == 200:
                    resp_text = await resp.text()
                    try:
                        resp_json = json.loads(resp_text)
                        audio_url = find_audio_link_deep(resp_json)
                    except:
                        audio_url = find_audio_link_deep(resp_text)
                        
                    if audio_url:
                        if audio_url.startswith("//"):
                            audio_url = "https:" + audio_url
                        elif audio_url.startswith("/"):
                            audio_url = "https://texttospeech.online" + audio_url
                        return audio_url, None
    except Exception:
        pass

    if php_file:
        try:
            php_code = (
                f"$_GET['text'] = {json.dumps(text)};"
                f"$_GET['character'] = {json.dumps(character)};"
                f"require '{php_file}';"
            )
            cmd = ["php", "-r", php_code]
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=15.0)
            output = stdout.decode('utf-8', errors='ignore').strip()
            
            audio_url = find_audio_link_deep(output)
            if audio_url:
                if audio_url.startswith("//"):
                    audio_url = "https:" + audio_url
                elif audio_url.startswith("/"):
                    audio_url = "https://texttospeech.online" + audio_url
                return audio_url, None
        except Exception:
            pass

    return None, "لینک فایل صوتی از سرویس دریافت نشد."

# ==================== هندلر داخلی و سریع نرخ ارز (api.php) ====================

def locate_currency_php_script():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    candidates = ["api.php", "arz.php", "currency.php", "crypto.php"]
    for name in candidates:
        full_path = os.path.join(current_dir, name)
        if os.path.isfile(full_path):
            return full_path
    return None

def parse_price_value(data, coin_key: str):
    coin_key = coin_key.lower()
    if isinstance(data, (int, float)):
        return float(data)
    elif isinstance(data, str):
        clean = data.replace(",", "").strip()
        try:
            return float(clean)
        except:
            return None
    elif isinstance(data, dict):
        possible_keys = [
            coin_key, f"{coin_key}irt", f"{coin_key}-irt", f"{coin_key}_irt",
            f"{coin_key}rls", f"{coin_key}_rls", "price", "latest", "irt"
        ]
        for k in possible_keys:
            if k in data:
                res = parse_price_value(data[k], coin_key)
                if res is not None:
                    return res
        for k, v in data.items():
            if coin_key in k.lower():
                res = parse_price_value(v, coin_key)
                if res is not None:
                    return res
    return None

async def fetch_currency_price_toman(coin_key: str):
    coin_key = coin_key.lower()
    php_file = locate_currency_php_script()
    
    if php_file:
        try:
            cmd = ["php", "-d", "variables_order=EGPCS", php_file]
            env = os.environ.copy()
            env["QUERY_STRING"] = f"currency={coin_key}&coin={coin_key}&symbol={coin_key}"
            
            proc = await asyncio.create_subprocess_exec(
                *cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env
            )
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
            output = stdout.decode('utf-8', errors='ignore').strip()
            
            if output:
                try:
                    js = json.loads(output)
                    price = parse_price_value(js, coin_key)
                    if price and price > 0:
                        if price > 100000000 and coin_key not in ["btc"]:
                            price = price / 10
                        return price
                except:
                    price = parse_price_value(output, coin_key)
                    if price and price > 0:
                        return price
        except Exception:
            pass

    try:
        nobitex_map = {
            "ton": "ton-rls",
            "trx": "trx-rls",
            "usdt": "usdt-rls",
            "btc": "btc-rls",
            "eth": "eth-rls",
            "sol": "sol-rls",
            "doge": "doge-rls",
            "not": "not-rls"
        }
        symbol_key = nobitex_map.get(coin_key, f"{coin_key}-rls")
        async with aiohttp.ClientSession() as session:
            url = f"https://api.nobitex.ir/market/stats?srcCurrency={coin_key}&dstCurrency=rls"
            async with session.get(url, timeout=2.5) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    stats = data.get("stats", {})
                    market = stats.get(symbol_key, {})
                    latest_rls = market.get("latest")
                    if latest_rls:
                        return float(latest_rls) / 10
    except:
        pass

    try:
        async with aiohttp.ClientSession() as session:
            url = "https://api.bitpin.ir/v1/mkt/markets/"
            async with session.get(url, timeout=2.5) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    results = data.get("results", [])
                    target_code = f"{coin_key.upper()}_IRT"
                    for item in results:
                        if item.get("code") == target_code:
                            price_irt = float(item.get("price", 0))
                            if price_irt > 0:
                                return price_irt
    except:
        pass

    return None

def parse_currency_query(raw_text: str):
    if not raw_text.startswith("."):
        return None, None

    cleaned = raw_text[1:].strip()

    m1 = re.match(r'^([\d\.]+)\s*([^\d\s]+)$', cleaned)
    if m1:
        qty_str, cur_name = m1.group(1), m1.group(2).lower()
        if cur_name in CURRENCY_ALIASES:
            try:
                return float(qty_str), CURRENCY_ALIASES[cur_name]
            except:
                pass

    m2 = re.match(r'^([^\d\s]+)\s*([\d\.]+)$', cleaned)
    if m2:
        cur_name, qty_str = m2.group(1).lower(), m2.group(2)
        if cur_name in CURRENCY_ALIASES:
            try:
                return float(qty_str), CURRENCY_ALIASES[cur_name]
            except:
                pass

    if cleaned.lower() in CURRENCY_ALIASES:
        return 1.0, CURRENCY_ALIASES[cleaned.lower()]

    return None, None

# ==================== آپدیتر ساعت زنده نام ====================

async def clock_updater():
    global clock_font_index
    last_time = ""
    tehran_tz = pytz.timezone('Asia/Tehran')
    while clock_enabled:
        try:
            current_time = datetime.now(tehran_tz).strftime("%H:%M")
            if current_time != last_time:
                formatted_time = format_clock_time(current_time, clock_font_index)
                await app(UpdateProfileRequest(last_name=formatted_time))
                last_time = current_time
        except FloodWaitError as e: 
            await asyncio.sleep(e.seconds)
        except Exception: 
            pass
        await asyncio.sleep(1)

# ==================== آپدیتر ساعت پرمیوم زنده و هوشمند ====================

async def premium_clock_updater():
    global current_cached_hour, hour_emojis_cache
    last_min = ""
    tehran_tz = pytz.timezone('Asia/Tehran')
    
    while premium_clock_enabled:
        try:
            now = datetime.now(tehran_tz)
            hour_str = now.strftime("%H")
            min_str = now.strftime("%M")
            
            minute_key = hour_str + ":" + min_str
            if minute_key != last_min:
                if hour_str != current_cached_hour or not hour_emojis_cache:
                    loaded = await load_hour_pack_automatically(hour_str)
                    if not loaded:
                        await asyncio.sleep(15)
                        continue
                
                doc_id = hour_emojis_cache.get(min_str)
                
                if not doc_id and hour_emojis_cache:
                    doc_ids_list = list(hour_emojis_cache.values())
                    idx = int(min_str)
                    if idx < len(doc_ids_list):
                        doc_id = doc_ids_list[idx]

                if doc_id:
                    await app(UpdateEmojiStatusRequest(
                        emoji_status=EmojiStatus(document_id=int(doc_id))
                    ))
                    last_min = minute_key
        except FloodWaitError as e:
            await asyncio.sleep(e.seconds)
        except Exception as e:
            print(f"Error updating premium clock status: {e}")
            
        await asyncio.sleep(1)

# ==================== ناظر پویای فایل جِیسون ====================
async def json_config_monitor():
    global clock_enabled, clock_task, text_effect_enabled, text_effect_type, secretary_enabled
    global anti_delete, anti_edit, forced_join_enabled, auto_react_enabled, shared_config, clock_font_index
    global premium_clock_enabled, premium_clock_task, time_save_enabled, media_locks
    while True:
        try:
            if os.path.exists(config.CONFIG_FILE):
                with open(config.CONFIG_FILE, "r", encoding="utf-8") as f:
                    all_users_data = json.load(f)
                
                uid_str = str(USER_ID)
                if uid_str in all_users_data:
                    shared_config = all_users_data[uid_str]
                else:
                    shared_config = {}
                
                clock_font_index = int(shared_config.get("clock_font", 0))
                should_clock_be_on = shared_config.get("clock_name", "off") == "on"
                if should_clock_be_on and not clock_enabled:
                    clock_enabled = True
                    tehran_tz = pytz.timezone('Asia/Tehran')
                    current_time = datetime.now(tehran_tz).strftime("%H:%M")
                    formatted_time = format_clock_time(current_time, clock_font_index)
                    try: await app(UpdateProfileRequest(last_name=formatted_time))
                    except: pass
                    clock_task = asyncio.create_task(clock_updater())
                elif not should_clock_be_on and clock_enabled:
                    clock_enabled = False
                    if clock_task: clock_task.cancel()
                    try: await app(UpdateProfileRequest(last_name=""))
                    except: pass

                # ساعت پرمیوم
                should_pclock_be_on = shared_config.get("clock_premium", "off") == "on"
                if should_pclock_be_on and not premium_clock_enabled:
                    premium_clock_enabled = True
                    premium_clock_task = asyncio.create_task(premium_clock_updater())
                elif not should_pclock_be_on and premium_clock_enabled:
                    premium_clock_enabled = False
                    if premium_clock_task: premium_clock_task.cancel()
                    try: await app(UpdateEmojiStatusRequest(emoji_status=EmojiStatusEmpty()))
                    except: pass

                text_effect_enabled = shared_config.get("text_effect", "off") == "on"
                text_effect_type = shared_config.get("current_effect", "bold")
                secretary_enabled = shared_config.get("secretary", "off") == "on"
                anti_delete = shared_config.get("anti_delete", "off") == "on"
                anti_edit = shared_config.get("anti_edit", "off") == "on"
                forced_join_enabled = shared_config.get("forced_join", "off") == "on"
                auto_react_enabled = shared_config.get("auto_react", "off") == "on"
                time_save_enabled = shared_config.get("time_save", "off") == "on"
                for _kind in media_locks:
                    media_locks[_kind] = shared_config.get(f"lock_{_kind}", "off") == "on"
        except Exception as e:
            print(f"Monitor loop error: {e}")
        await asyncio.sleep(1)

# ====================  تبچی ====================

async def banner_sender(banner_id):
    global banners, active_tasks
    while True:
        try:
            banner = banners.get(banner_id)
            if not banner:
                break
            chat_id = banner['chat_id']
            msg_id = banner['msg_id']
            interval = banner['interval']
            mode = banner['mode']
            
            msg = await app.get_messages(chat_id, ids=msg_id)
            if msg:
                if mode == 'copy':
                    await app.send_message(chat_id, msg)
                else:
                    await app.forward_messages(chat_id, messages=msg, from_peer=chat_id)
            
            await asyncio.sleep(interval)
        except asyncio.CancelledError:
            break
        except Exception:
            await asyncio.sleep(10)


# ==================== قابلیت های اضافه شده ====================

def parse_game_command(text):
    """Parse Telegram native dice commands and the requested winning value."""
    t = re.sub(r"\s+", " ", text.strip())
    games = {
        "تاس": ("🎲", 6, 6),
        "دارت": ("🎯", 6, 6),
        "بولینگ": ("🎳", 6, 6),
        "بسکتبال": ("🏀", 5, 5),
        "فوتبال": ("⚽", 5, 5),
    }
    parts = t.split(" ")
    if not parts or parts[0] not in games or len(parts) > 2:
        return None

    emoji, max_value, winning_value = games[parts[0]]
    target = winning_value
    if len(parts) == 2:
        if not parts[1].isdigit():
            return None
        target = int(parts[1])
        if not 1 <= target <= max_value:
            return None
    return emoji, target


def _extract_dice_message(updates):
    """Find the Message containing MessageMediaDice in a raw SendMedia response."""
    for update in getattr(updates, "updates", ()):
        msg = getattr(update, "message", None)
        media = getattr(msg, "media", None) if msg is not None else None
        if msg is not None and getattr(media, "value", None) is not None:
            return msg
    return None


async def send_telegram_game(chat_id, emoji, result=None, reply_to=None, max_attempts=120):
    """Rapidly retry a native Telegram dice and keep only the requested result."""
    target = result
    peer = await app.get_input_entity(chat_id)
    last_msg = None

    for attempt in range(1, max_attempts + 1):
        try:
            updates = await app(SendMediaRequest(
                peer=peer,
                media=InputMediaDice(emoticon=emoji),
                message="",
                random_id=random.getrandbits(63),
                reply_to=None,
            ))
            sent = _extract_dice_message(updates)
            if sent is None:
                # Rarely the raw response does not expose the created Message directly.
                await asyncio.sleep(0)
                continue

            last_msg = sent
            value = getattr(getattr(sent, "media", None), "value", None)
            logger.info("Dice roll: emoji=%s target=%s value=%s attempt=%s", emoji, target, value, attempt)

            if target is None or value == target:
                # Raw SendMediaRequest above cannot conveniently attach reply metadata
                # across Telethon versions; the winning native dice itself is retained.
                return sent

            try:
                await app.delete_messages(chat_id, [sent.id], revoke=True)
            except Exception as delete_exc:
                logger.warning("Could not delete losing dice %s: %s", sent.id, delete_exc)

            # Yield only; no artificial delay. Telegram/network RTT remains the limiter.
            await asyncio.sleep(0)

        except FloodWaitError as exc:
            logger.warning("Dice FloodWait: %ss", exc.seconds)
            await asyncio.sleep(exc.seconds)
        except Exception as exc:
            logger.exception("Dice retry failed: emoji=%s target=%s attempt=%s: %s", emoji, target, attempt, exc)
            await asyncio.sleep(0.05)

    logger.warning("Dice target not reached after %s attempts: emoji=%s target=%s", max_attempts, emoji, target)
    return last_msg

async def download_private_post(url, destination_chat_id, reply_to=None):
    """Copy an accessible t.me post (text/media) into the current chat."""
    m = re.search(r'(?:https?://)?t\.me/(?:s/)?([^/?#]+)/([0-9]+)', url.strip(), re.I)
    if not m:
        return False

    channel = m.group(1)
    msg_id = int(m.group(2))
    msg = await app.get_messages(channel, ids=msg_id)
    if not msg:
        return False

    caption = msg.text or ""
    if msg.media:
        media_bytes = await msg.download_media(file=bytes)
        if media_bytes:
            file_obj = io.BytesIO(media_bytes)
            file_obj.name = getattr(getattr(msg, "file", None), "name", None) or f"telegram_{msg_id}.bin"
            await app.send_file(
                destination_chat_id,
                file_obj,
                caption=caption or None,
                reply_to=reply_to,
                force_document=False,
            )
            return True
        # Some service/web-preview media objects are not downloadable files.
        if caption:
            await app.send_message(destination_chat_id, caption, reply_to=reply_to)
            return True
        return False

    if caption:
        await app.send_message(destination_chat_id, caption, reply_to=reply_to)
        return True
    return False

async def do_tag_users(event, count):
    count = max(1, min(int(count), 100))
    users = []
    async for u in app.iter_participants(event.chat_id):
        if getattr(u, "bot", False) or getattr(u, "deleted", False):
            continue
        users.append(u)
        if len(users) >= count:
            break
    if not users:
        return "کاربری پیدا نشد."
    mentions = " ".join(
        f'<a href="tg://user?id={u.id}">{html.escape((getattr(u, "first_name", None) or "کاربر"))}</a>'
        for u in users
    )
    return f"👥 {len(users)} نفر:\n{mentions}"

async def generate_logo_image(name: str, seed: int = 0):
    """Generate real remote Ephoto360 logo effects without local output files."""
    def render():
        from Ephoto360 import Ephoto360
        import requests
        from PIL import Image
        with Ephoto360(retry_count=2, timeout=35) as client:
            effects = sorted((e for e in client.list_effects() if e.text_count == 1 and "logo" in e.slug.lower()), key=lambda e: e.slug)
            if not effects:
                raise RuntimeError("فهرست طرح‌های لوگو در دسترس نیست")
            effect = effects[((seed or 1) - 1) % len(effects)]
            result = client.create(effect.slug, [name.strip()[:60]])
            if not result.ok:
                raise RuntimeError("سرویس Ephoto360 نتوانست تصویر بسازد؛ دوباره تلاش کن.")
            response = requests.get(result.url, timeout=35)
            response.raise_for_status()
            data = response.content
            with Image.open(io.BytesIO(data)) as image:
                image.verify()
            buffer = io.BytesIO(data)
            buffer.name = "nova-logo.jpg"
            return buffer
    return await asyncio.to_thread(render)

# ==================== هندلر پیام‌های خروجی ====================

@app.on(events.NewMessage(outgoing=True))
async def message_handler(event):
    global clock_enabled, clock_task, anti_edit, anti_delete, command_prefix, card_data
    global premium_clock_enabled, premium_clock_task, hour_emojis_cache, current_cached_hour
    global tabchi_enabled, banners, active_tasks, banner_id_counter
    global auto_react_enabled, reactions, filter_enabled, filter_words
    global mute_pvs, mute_groups, enemies_pvs, enemies_groups, friends_pvs, friends_groups
    global secretary_enabled, secretary_text, secretary_timeout, secretary_last_reply
    global pv_lock_enabled, auto_seen_enabled, media_locks
    global time_save_enabled, auto_answer_enabled, auto_questions, auto_answers
    global online_mode_enabled, forced_join_enabled, forced_channels, spy_users
    global text_effect_enabled, text_effect_type, clock_font_index
    
    if not event.text:
        return
        
    text = event.text.strip()

    game = parse_game_command(text)
    if game:
        try:
            await event.delete()
        except:
            pass
        emoji, result = game
        await send_telegram_game(event.chat_id, emoji, result, event.reply_to_msg_id)
        return

    if text.startswith("دانلود پرایوت "):
        try:
            await event.delete()
        except:
            pass
        try:
            ok = await download_private_post(text.replace("دانلود پرایوت ", "").strip(), event.chat_id, event.reply_to_msg_id)
            if not ok:
                await app.send_message(event.chat_id, "❌ لینک یا پست پیدا نشد.", reply_to=event.reply_to_msg_id)
        except Exception as e:
            await app.send_message(event.chat_id, f"❌ خطا: {e}", reply_to=event.reply_to_msg_id)
        return

    if (text == "تگ" or text.startswith("تگ ")) and event.is_group:
        try:
            parts = text.split()
            count = int(parts[1]) if len(parts) > 1 else 50
            count = max(1, min(count, 100))
            reply_to = event.reply_to_msg_id
            await event.delete()
            result = await do_tag_users(event, count)
            await app.send_message(event.chat_id, result, reply_to=reply_to, parse_mode="html")
        except Exception as exc:
            logger.exception("Tag command failed: %s", exc)
        return

    logo_input = text[1:].strip() if command_prefix == "." and text.startswith(".") else text
    if logo_input == "لوگو" or logo_input.startswith("لوگو "):
        match = re.fullmatch(r"لوگو\s+([A-Za-z][A-Za-z0-9 _-]{0,59}?)\s+([0-9۰-۹٠-٩]+)", logo_input)
        if not match:
            return
        logo_name = match.group(1).strip()
        seed = int(match.group(2))
        if seed < 1:
            return
        try:
            reply_to = event.reply_to_msg_id
            await event.edit("🎨 درحال ساخت لوگو...")
            logo_file = await generate_logo_image(logo_name, seed)
            if not logo_file:
                await event.edit("❌ سرویس لوگوساز خروجی معتبری نداد.")
            else:
                framed_logo = await asyncio.to_thread(compose_banner, logo_file.getvalue())
                await app.send_file(event.chat_id, framed_logo, reply_to=reply_to, force_document=False)
                await event.delete()
        except Exception as exc:
            logger.exception("Logo generation failed: %s", exc)
            try:
                await event.edit(f"❌ خطا در ساخت لوگو: {html.escape(str(exc))}", parse_mode="html")
            except Exception:
                pass
        return

    # ---------- بررسی درخواست نرخ ارز (الزاماً همراه با نقطه) ----------
    currency_qty, currency_info = parse_currency_query(text)
    if currency_info:
        cur_symbol, cur_emoji, coin_key = currency_info
        try:
            price_toman = await fetch_currency_price_toman(coin_key)
            if price_toman:
                total_price = price_toman * currency_qty
                
                if total_price >= 10:
                    formatted_price = f"{int(total_price):,}"
                else:
                    formatted_price = f"{total_price:,.2f}"

                if currency_qty == 1.0:
                    out_text = f"<blockquote>{cur_emoji} {cur_symbol}: {formatted_price} تومان</blockquote>"
                else:
                    qty_display = int(currency_qty) if currency_qty.is_integer() else currency_qty
                    out_text = f"<blockquote>{cur_emoji} {qty_display} {cur_symbol}: {formatted_price} تومان</blockquote>"
                
                await event.edit(out_text, parse_mode='html')
                return
        except Exception as cur_err:
            traceback.print_exc()

    is_command_activation = text in ["کامند", ".کامند"]
    
    is_bot_command = False
    temp_cmd = text[1:].strip() if (command_prefix == "." and text.startswith(".")) else text
    first_word = temp_cmd.split()[0] if temp_cmd.split() else ""
    if first_word in [
        "ساعت", "ذخیره", "انلاینی", "قفل", "حالت", "سین", "منشی", "تایم", "متن", 
        "پاسخ", "افزودن", "پاکسازی", "لیست", "عضویت", "تنظیم", "حذف", "فضول", 
        "صوت", "اهنگ", "آهنگ", "هوش", "ai", "هوشنگ", "اسکرین", "افکت", "نوع", "راهنما", "پنل", 
        "ثبت", "کارت", "ایدی", "پینگ", "محاسبه", "تبچی", "بنر", "ریکت", "فیلتر", "سکوت", 
        "بلاک", "انبلاک", "ساخت", "اسپم", "کپی", "فیلم", "تبدیل", "جق", "kocok", "ریبوت", "ریست",
        "ترجمه", "فونت", "خاطره", "ویس", "لوگو", "تگ", "چت"
    ]:
        is_bot_command = True

    if text_effect_enabled and not is_command_activation and not is_bot_command:
        try:
            formatted_text = apply_text_effect(event.text, text_effect_type)
            if formatted_text != event.text:
                await event.edit(formatted_text, parse_mode='html')
                text = formatted_text
        except:
            pass

    # مدیریت پیشوند کامندها
    if text == "کامند":
        command_prefix = ""
        await event.edit("<blockquote>کامند اعمال شد</blockquote>", parse_mode='html')
        return
    elif text == ".کامند":
        command_prefix = "."
        await event.edit("<blockquote>.کامند اعمال شد</blockquote>", parse_mode='html')
        return

    if command_prefix == ".":
        if not text.startswith("."):
            return
        cmd_text = text[1:].strip()
    else:
        if text.startswith("."):
            return
        cmd_text = text

    if not valid_command(cmd_text, event.is_reply):
        return

    # ==================== دستورات اصلی ====================

    if cmd_text in ("چت هوشمند روشن", "چت هوشمند خاموش"):
        enabled = cmd_text.endswith("روشن")
        if enabled:
            await event.edit("⏳ در حال تست اتصال چت هوشمند...")
            try:
                await assistant_answer("سلام؛ برای تست اتصال فقط بنویس آماده‌ام.", [], GEMINI_API_KEY, GEMINI_MODEL)
            except Exception as exc:
                update_json_config("smart_chat", "off")
                shared_config["smart_chat"] = "off"
                reason = str(exc) if isinstance(exc, AssistantError) else "خواندن تنظیمات یا ارتباط با سرویس ناموفق بود."
                await event.edit("❌ چت هوشمند فعال نشد.\n" + reason, parse_mode=None)
                return
        update_json_config("smart_chat", "on" if enabled else "off")
        shared_config["smart_chat"] = "on" if enabled else "off"
        if not enabled:
            smart_histories.clear()
            smart_last_reply.clear()
        await event.edit("🤖 چت هوشمند " + ("روشن شد؛ اتصال تست شد و فقط وقتی آفلاین باشی به پیام‌های خصوصی پاسخ می‌دهد." if enabled else "خاموش شد."))
        return

    # ---------- ساعت پرمیوم ----------
    if cmd_text == "ساعت پرمیوم روشن":
        update_json_config("clock_premium", "on")
        if not premium_clock_enabled:
            await event.edit("⏳ در حال دریافت پک ساعت متناسب با زمان فعلی...")
            tehran_tz = pytz.timezone('Asia/Tehran')
            now = datetime.now(tehran_tz)
            hour_str = now.strftime("%H")
            min_str = now.strftime("%M")

            loaded = await load_hour_pack_automatically(hour_str)
            if not loaded or not hour_emojis_cache:
                update_json_config("clock_premium", "off")
                await event.edit(f"<blockquote>❌ پک ساعت minutes_{int(hour_str)}_by_SelfStickersBot لود نشد.</blockquote>", parse_mode='html')
                return

            doc_id = hour_emojis_cache.get(min_str)
            if not doc_id:
                doc_ids_list = list(hour_emojis_cache.values())
                idx = int(min_str)
                doc_id = doc_ids_list[idx] if idx < len(doc_ids_list) else doc_ids_list[0]

            try:
                await app(UpdateEmojiStatusRequest(emoji_status=EmojiStatus(document_id=int(doc_id))))
                premium_clock_enabled = True
                premium_clock_task = asyncio.create_task(premium_clock_updater())
                await event.edit("<blockquote>👑 ساعت پرمیوم روشن شد و کنار اسمت قرار گرفت.</blockquote>", parse_mode='html')
            except Exception as e:
                update_json_config("clock_premium", "off")
                await event.edit(f"<blockquote>❌ خطا در فعال‌سازی: {str(e)}</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>👑 ساعت پرمیوم از قبل روشن است.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ساعت پرمیوم خاموش":
        update_json_config("clock_premium", "off")
        if premium_clock_enabled:
            premium_clock_enabled = False
            if premium_clock_task:
                premium_clock_task.cancel()
            try:
                await app(UpdateEmojiStatusRequest(emoji_status=EmojiStatusEmpty()))
            except:
                pass
            await event.edit("<blockquote>👑 ساعت پرمیوم خاموش شد.</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>👑 ساعت پرمیوم از قبل خاموش است.</blockquote>", parse_mode='html')
        return

    # ---------- ایدی ----------
    elif cmd_text == "ایدی":
        target_user = None
        if event.is_reply:
            reply_msg = await event.get_reply_message()
            if reply_msg and reply_msg.sender_id:
                try:
                    target_user = await app.get_entity(reply_msg.sender_id)
                except Exception:
                    target_user = await reply_msg.get_sender()
        else:
            target_user = await event.get_sender()

        if target_user and hasattr(target_user, 'id'):
            fname = to_math_italic(target_user.first_name) if target_user.first_name else "ندارد"
            lname = to_math_italic(target_user.last_name) if target_user.last_name else "ندارد"
            uname = f"@{target_user.username}" if target_user.username else "ندارد"
            uid = target_user.id

            id_text = (
                "<blockquote>"
                f"👤 نام: {fname}\n"
                f"👥 نام خانوادگی: {lname}\n"
                f"🔗 یوزرنیم: {uname}\n"
                f"🆔 آیدی عددی: <code>{uid}</code>"
                "</blockquote>"
            )
            await event.edit(id_text, parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد. روی پیام یک کاربر ریپلای کنید.</blockquote>", parse_mode='html')
        return

    # ---------- ساعت نام معمولی ----------
    elif cmd_text == "ساعت روشن":
        update_json_config("clock_name", "on")
        if not clock_enabled:
            clock_enabled = True
            tehran_tz = pytz.timezone('Asia/Tehran')
            current_time = datetime.now(tehran_tz).strftime("%H:%M")
            formatted_time = format_clock_time(current_time, clock_font_index)
            try: await app(UpdateProfileRequest(last_name=formatted_time))
            except: pass
            clock_task = asyncio.create_task(clock_updater())
            await event.edit("<blockquote>⏰ ساعت نام روشن شد.</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>⏰ ساعت نام از قبل روشن است.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ساعت خاموش":
        update_json_config("clock_name", "off")
        if clock_enabled:
            clock_enabled = False
            if clock_task: clock_task.cancel()
            try: await app(UpdateProfileRequest(last_name=""))
            except: pass
            await event.edit("<blockquote>⏰ ساعت نام خاموش شد.</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>⏰ ساعت نام از قبل خاموش است.</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("فونت ساعت "):
        try:
            f_num = int(cmd_text.replace("فونت ساعت ", "").strip())
            if 1 <= f_num <= 10:
                clock_font_index = f_num - 1
                update_json_config("clock_font", clock_font_index)
                
                tehran_tz = pytz.timezone('Asia/Tehran')
                current_time = datetime.now(tehran_tz).strftime("%H:%M")
                sample_time = format_clock_time(current_time, clock_font_index)
                
                await event.edit(f"🔤 فونت ساعت {f_num} | نمونه {sample_time}")
                
                try: await app(UpdateProfileRequest(last_name=sample_time))
                except: pass
            else:
                await event.edit("<blockquote>❌ شماره فونت باید بین 1 تا 10 باشد.</blockquote>", parse_mode='html')
        except ValueError:
            await event.edit("<blockquote>❌ لطفاً شماره فونت را به صورت عدد وارد کنید.</blockquote>", parse_mode='html')
        return

    # ---------- پنل ----------
    elif cmd_text == "پنل" or cmd_text == "راهنما":
        try:
            await event.delete()
            bot_results = await app.inline_query(config.BOT_USERNAME, "panel")
            if bot_results:
                await bot_results[0].click(event.chat_id, reply_to=event.reply_to_msg_id)
        except Exception as e:
            print(f"خطا در باز کردن پنل اینلاین: {e}")
        return

    # ---------- ذخیره ویرایش و حذف ----------
    elif cmd_text == "ذخیره ویرایش روشن":
        update_json_config("anti_edit", "on")
        await event.edit("<blockquote>✏️ ذخیره پیام‌های ویرایش‌شده روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ذخیره ویرایش خاموش":
        update_json_config("anti_edit", "off")
        await event.edit("<blockquote>✏️ ذخیره پیام‌های ویرایش‌شده خاموش شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ذخیره حذف روشن":
        update_json_config("anti_delete", "on")
        await event.edit("<blockquote>🗑 ذخیره پیام‌های حذف شده روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ذخیره حذف خاموش":
        update_json_config("anti_delete", "off")
        await event.edit("<blockquote>🗑 ذخیره پیام‌های حذف شده خاموش شد.</blockquote>", parse_mode='html')
        return

    # ---------- ذخیره تایم‌دار ----------
    elif cmd_text == "ذخیره تایم‌دار روشن":
        time_save_enabled = True
        update_json_config("time_save", "on")
        await event.edit("<blockquote>📥 ذخیره مدیاهای تایم‌دار روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ذخیره تایم‌دار خاموش":
        time_save_enabled = False
        update_json_config("time_save", "off")
        await event.edit("<blockquote>📥 ذخیره مدیاهای تایم‌دار خاموش شد.</blockquote>", parse_mode='html')
        return

    # ---------- انلاینی ----------
    elif cmd_text == "انلاینی روشن":
        online_mode_enabled = True
        try: await app(UpdateStatusRequest(offline=False))
        except: pass
        await event.edit("<blockquote>✅ حالت انلاینی روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "انلاینی خاموش":
        online_mode_enabled = False
        await event.edit("<blockquote>✅ حالت انلاینی خاموش شد.</blockquote>", parse_mode='html')
        return

    # ---------- قفل نوع مدیا در پیوی ----------
    media_lock_names = {
        "گیف": "gif", "موزیک": "music", "آهنگ": "music", "استیکر": "sticker",
        "عکس": "photo", "ویدیو": "video", "ویس": "voice", "فایل": "file",
    }
    _lock_match = re.fullmatch(r"(قفل|باز)\s+(گیف|موزیک|آهنگ|استیکر|عکس|ویدیو|ویس|فایل)", cmd_text)
    if _lock_match:
        action, fa_kind = _lock_match.groups()
        kind = media_lock_names[fa_kind]
        locked = action == "قفل"
        media_locks[kind] = locked
        update_json_config(f"lock_{kind}", "on" if locked else "off")
        await event.edit(
            f"<blockquote>{'🔒' if locked else '🔓'} {fa_kind} در پیوی {'قفل شد' if locked else 'باز شد'}.</blockquote>",
            parse_mode="html",
        )
        return

    # ---------- قفل پیوی ----------
    elif cmd_text == "قفل پیوی روشن":
        pv_lock_enabled = True
        await event.edit("<blockquote>🔒 قفل پیوی روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "قفل پیوی خاموش":
        pv_lock_enabled = False
        await event.edit("<blockquote>🔓 قفل پیوی خاموش شد.</blockquote>", parse_mode='html')
        return

    # ---------- سین خودکار ----------
    elif cmd_text == "سین خودکار روشن":
        auto_seen_enabled = True
        await event.edit("<blockquote>👀 سین خودکار روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "سین خودکار خاموش":
        auto_seen_enabled = False
        await event.edit("<blockquote>👀 سین خودکار خاموش شد.</blockquote>", parse_mode='html')
        return

    # ---------- منشی ----------
    elif cmd_text == "منشی روشن":
        update_json_config("secretary", "on")
        secretary_last_reply = {}
        await event.edit("<blockquote>🤖 منشی پیوی روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "منشی خاموش":
        update_json_config("secretary", "off")
        secretary_last_reply = {}
        await event.edit("<blockquote>🤖 منشی پیوی خاموش شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("تایم منشی "):
        try:
            timeout = int(cmd_text.replace("تایم منشی ", "").strip())
            if timeout < 1:
                await event.edit("<blockquote>❌ زمان باید بیشتر از 0 باشد</blockquote>", parse_mode='html')
                return
            secretary_timeout = timeout
            await event.edit(f"<blockquote>⏰ تایم منشی روی {timeout} ثانیه تنظیم شد</blockquote>", parse_mode='html')
        except ValueError:
            await event.edit("<blockquote>❌ زمان باید عدد باشد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("متن منشی "):
        secretary_text = cmd_text.replace("متن منشی ", "").strip()
        if secretary_text:
            await event.edit("<blockquote>📝 متن منشی ذخیره شد.</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ متن خالی است!</blockquote>", parse_mode='html')
        return

    # ---------- پاسخ خودکار ----------
    elif cmd_text == "پاسخ روشن":
        auto_answer_enabled = True
        await event.edit("<blockquote>✅ پاسخگویی خودکار روشن شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاسخ خاموش":
        auto_answer_enabled = False
        await event.edit("<blockquote>❌ پاسخگویی خودکار خاموش شد.</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("افزودن پاسخ "):
        parts = cmd_text.replace("افزودن پاسخ ", "").strip().split(":", 1)
        if len(parts) == 2:
            question = parts[0].strip()
            answer = parts[1].strip()
            if question and answer:
                auto_questions.append(question)
                auto_answers.append(answer)
                await event.edit(f"<blockquote>✅ پاسخ اضافه شد:\nسوال: {question}\nپاسخ: {answer}</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>❌ سوال یا پاسخ نمی‌تواند خالی باشد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ فرمت صحیح: افزودن پاسخ سوال:پاسخ</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی پاسخ":
        auto_questions = []
        auto_answers = []
        await event.edit("<blockquote>✅ تمام پاسخ‌ها پاک شدند</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست پاسخ":
        if auto_questions:
            msg = "📋 **لیست پاسخ‌ها:**\n\n"
            for i, (q, a) in enumerate(zip(auto_questions, auto_answers), 1):
                msg += f"{i}. سوال: {q}\n   پاسخ: {a}\n\n"
            await event.edit(msg + "| Self Ali")
        else:
            await event.edit("<blockquote>📝 لیست پاسخ‌ها خالی است</blockquote>", parse_mode='html')
        return

    # ---------- عضویت اجباری پیوی ----------
    elif cmd_text == "عضویت اجباری روشن":
        update_json_config("forced_join", "on")
        await event.edit("<blockquote>✅ عضویت اجباری پیوی روشن شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "عضویت اجباری خاموش":
        update_json_config("forced_join", "off")
        await event.edit("<blockquote>❌ عضویت اجباری پیوی خاموش شد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("تنظیم عضویت "):
        channel = cmd_text.replace("تنظیم عضویت ", "").strip()
        if channel:
            if not channel.startswith('@'):
                channel = '@' + channel
            if channel not in forced_channels:
                forced_channels.append(channel)
                await event.edit(f"<blockquote>✅ کانال {channel} ثبت شد</blockquote>", parse_mode='html')
            else:
                await event.edit(f"<blockquote>⚠️ کانال {channel} قبلاً ثبت شده</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً نام کانال را وارد کنید</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("حذف عضویت "):
        channel = cmd_text.replace("حذف عضویت ", "").strip()
        if channel:
            if not channel.startswith('@'):
                channel = '@' + channel
            if channel in forced_channels:
                forced_channels.remove(channel)
                await event.edit(f"<blockquote>🗑 کانال {channel} حذف شد</blockquote>", parse_mode='html')
            else:
                await event.edit(f"<blockquote>⚠️ کانال {channel} در لیست نیست</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً نام کانال را وارد کنید</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست عضویت اجباری":
        if forced_channels:
            msg = "📋 لیست کانال‌های عضویت:\n"
            for ch in forced_channels:
                msg += f"- {ch}\n"
            await event.edit(msg)
        else:
            await event.edit("<blockquote>📭 لیست کانال‌های عضویت خالی است</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی عضویت اجباری":
        count = len(forced_channels)
        forced_channels = []
        await event.edit(f"<blockquote>🧹 {count} کانال از لیست عضویت پاک شد</blockquote>", parse_mode='html')
        return

    # ---------- فضول پروفایل ----------
    elif cmd_text == "فضول ها" or cmd_text == "فضول":
        if spy_users:
            msg = "📋 لیست کاربران فضول پروفایل:\n"
            for i, user_id in enumerate(spy_users[:10], 1):
                try:
                    user = await app.get_entity(user_id)
                    name = user.first_name or "Unknown"
                    mention = f'<a href="tg://user?id={user_id}">{name}</a>'
                    msg += f"{i}. {mention}\n"
                except:
                    msg += f"{i}. {user_id}\n"
            await event.edit(msg, parse_mode='html')
        else:
            await event.edit("<blockquote>📭 لیستی برای نمایش موجود نیست</blockquote>", parse_mode='html')
        return

    # ---------- صوت آماده مستقیم اینلاین از @Persian_Meme_Bot بدون ردپا ----------
    elif cmd_text.startswith("صوت "):
        parts = cmd_text.replace("صوت ", "").strip().split()
        if parts:
            query = parts[0]
            index = 1
            if len(parts) > 1:
                if parts[-1].isdigit():
                    index = int(parts[-1])
                    query = " ".join(parts[:-1])
                else:
                    query = " ".join(parts)

            try:
                await event.edit("⏳ در حال دریافت صوت...")
                results = await safe_inline_query("@Persian_Meme_Bot", query)
                if results and len(results) > 0:
                    chosen_idx = max(0, min(index - 1, len(results) - 1))
                    target_res = results[chosen_idx]
                    
                    audio_bytes = await target_res.download_media(file=bytes)
                    if audio_bytes:
                        voice_io = io.BytesIO(audio_bytes)
                        voice_io.name = "voice.ogg"
                        
                        reply_to = event.reply_to_msg_id
                        await event.delete()
                        await app.send_file(
                            event.chat_id,
                            voice_io,
                            reply_to=reply_to,
                            voice_note=True,
                            attributes=[DocumentAttributeAudio(voice=True, duration=0, title="", performer="")]
                        )
                    else:
                        await event.edit("<blockquote>❌ فایل صوتی دریافت نشد.</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>❌ صوتی با این عنوان یافت نشد یا ربات پاسخ نداد.</blockquote>", parse_mode='html')
            except Exception as e:
                traceback.print_exc()
                await event.edit(f"<blockquote>❌ خطا: {str(e)}</blockquote>", parse_mode='html')
        return

    # ---------- سرچ آهنگ مستقیم اینلاین از @ahnglbot مشابه صوت بدون ردپا ----------
    elif cmd_text.startswith("اهنگ ") or cmd_text.startswith("آهنگ "):
        cleaned_cmd = cmd_text.replace("اهنگ ", "").replace("آهنگ ", "").strip()
        parts = cleaned_cmd.split()
        if parts:
            query = parts[0]
            index = 1
            if len(parts) > 1:
                if parts[-1].isdigit():
                    index = int(parts[-1])
                    query = " ".join(parts[:-1])
                else:
                    query = " ".join(parts)
            
            try:
                await event.edit("🎶 در حال جستجو و دریافت آهنگ...")
                results = await safe_inline_query("@ahnglbot", query)
                if results and len(results) > 0:
                    chosen_idx = max(0, min(index - 1, len(results) - 1))
                    target_res = results[chosen_idx]
                    
                    audio_bytes = await target_res.download_media(file=bytes)
                    if audio_bytes:
                        audio_io = io.BytesIO(audio_bytes)
                        audio_io.name = "music.mp3"
                        
                        reply_to = event.reply_to_msg_id
                        await event.delete()
                        await app.send_file(
                            event.chat_id,
                            audio_io,
                            reply_to=reply_to,
                            caption=None
                        )
                    else:
                        await event.edit("<blockquote>❌ فایل آهنگ دریافت نشد.</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>❌ آهنگی با این عنوان یافت نشد یا ربات پاسخ نداد.</blockquote>", parse_mode='html')
            except Exception as e:
                traceback.print_exc()
                await event.edit(f"<blockquote>❌ خطا در دریافت آهنگ: {str(e)}</blockquote>", parse_mode='html')
        return

    # ---------- هوش مصنوعی Google Gemini Flash Lite ----------
    elif cmd_text.startswith("هوش مصنوعی ") or cmd_text.startswith("ai ") or cmd_text.startswith("هوشنگ "):
        if cmd_text.startswith("هوش مصنوعی "):
            query = cmd_text[len("هوش مصنوعی "):].strip()
        elif cmd_text.startswith("ai "):
            query = cmd_text[len("ai "):].strip()
        else:
            query = cmd_text[len("هوشنگ "):].strip()
            
        if query:
            try:
                await event.edit("🤖 در حال پردازش پاسخ توسط Google Gemini...")
                url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
                headers = {"Content-Type": "application/json"}
                payload = {
                    "contents": [{
                        "parts": [{"text": query}]
                    }]
                }
                
                async with aiohttp.ClientSession() as session:
                    async with session.post(url, headers=headers, json=payload, timeout=30) as resp:
                        if resp.status == 200:
                            data = await resp.json()
                            try:
                                ans_text = data['candidates'][0]['content']['parts'][0]['text']
                                ans_escaped = html.escape(ans_text.strip())
                                out_msg = f"پاسخ Ai:\n<blockquote>{ans_escaped}</blockquote>"
                                await event.edit(out_msg, parse_mode='html')
                            except (KeyError, IndexError):
                                await event.edit("<blockquote>❌ ساختار پاسخ هوش مصنوعی نامعتبر بود.</blockquote>", parse_mode='html')
                        else:
                            err_body = await resp.text()
                            await event.edit(f"<blockquote>❌ خطا از سمت گوگل (کد {resp.status}):\n{html.escape(err_body[:300])}</blockquote>", parse_mode='html')
            except Exception as e:
                traceback.print_exc()
                await event.edit(f"<blockquote>❌ خطا: {html.escape(str(e))}</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً متن سوال را وارد کنید</blockquote>", parse_mode='html')
        return

    # ---------- تبدیل متن به ویس با خروجی وویس‌نوت واقعی (بدون ایجاد فایل در هاست) ----------
    elif cmd_text.startswith("ویس و متن ") or cmd_text.startswith("ویس "):
        if cmd_text.startswith("ویس و متن "):
            raw_input = cmd_text[len("ویس و متن "):].strip()
        else:
            raw_input = cmd_text[len("ویس "):].strip()
            
        if raw_input:
            character = "woman"
            speech_text = raw_input
            
            if raw_input.startswith("زن "):
                character = "woman"
                speech_text = raw_input[3:].strip()
            elif raw_input.startswith("مرد "):
                character = "man"
                speech_text = raw_input[4:].strip()
                
            try:
                await event.edit("🎙 در حال تبدیل متن به ویس...")
                audio_url, err = await call_local_php_tts(speech_text, character)
                if err or not audio_url:
                    await event.edit(f"<blockquote>❌ {err or 'خطایی در دریافت لینک صوت رخ داد'}</blockquote>", parse_mode='html')
                    return
                
                async with aiohttp.ClientSession() as session:
                    async with session.get(audio_url, timeout=30) as resp:
                        if resp.status == 200:
                            raw_audio_bytes = await resp.read()
                        else:
                            await event.edit(f"<blockquote>❌ خطا در دریافت صوت ({resp.status})</blockquote>", parse_mode='html')
                            return

                reply_to = event.reply_to_msg_id
                await event.delete()
                
                voice_io = io.BytesIO(raw_audio_bytes)
                voice_io.name = "voice.ogg"

                await app.send_file(
                    event.chat_id,
                    voice_io,
                    reply_to=reply_to,
                    voice_note=True,
                    attributes=[DocumentAttributeAudio(voice=True, duration=0, title="", performer="")]
                )
            except Exception as e:
                traceback.print_exc()
                await event.edit(f"<blockquote>❌ خطای پردازش ویس: {str(e)}</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ متن مورد نظر را بنویسید (مثال: ویس سلام خبی یا ویس مرد سلام)</blockquote>", parse_mode='html')
        return

    # ---------- خاطره ----------
    elif cmd_text == "خاطره":
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get('http://api.codebazan.ir/jok/khatere') as resp:
                    await event.edit(f"▬▬▬▬▬▬▬▬▬▬▬▬▬▬\n📖 **{await resp.text()}** \n▬▬▬▬▬▬▬▬▬▬▬▬▬▬")
        except Exception as e:
            traceback.print_exc()
            await event.edit(f"❌ خطا در دریافت خاطره: {e}")
        return

    # ---------- اسکرین ----------
    elif cmd_text == "اسکرین" and event.is_reply:
        try:
            reply_msg = await event.get_reply_message()
            await event.delete()
            
            async with app.action(event.chat_id, "document"):
                bot_entity = await app.get_entity("@QuotLyBot")
                await app.send_message(bot_entity, reply_msg)
                
                await asyncio.sleep(2)
                async for msg in app.iter_messages(bot_entity, limit=1):
                    if msg.media:
                        await app.send_message(event.chat_id, msg, reply_to=reply_msg.id)
                        break
                
                async for msg in app.iter_messages(bot_entity):
                    await msg.delete()
        except Exception as e:
            print(e)
        return

    # ---------- ابزارهای مدیا سفارشی ----------
    elif cmd_text == "تبدیل استیکر به عکس" and event.is_reply:
        try:
            reply = await event.get_reply_message()
            if reply and reply.sticker:
                await event.edit("⏳ در حال تبدیل...")
                file_path = await app.download_media(reply, "sticker.png")
                await app.send_file(event.chat_id, file_path, reply_to=reply.id, caption="✨ استیکر به عکس تبدیل شد.")
                if os.path.exists(file_path): os.remove(file_path)
                await event.delete()
            else:
                await event.edit("❌ لطفا روی استیکر ریپلای کنید.")
        except Exception as e: await event.edit(f"❌ خطا: {e}")
        return

    elif cmd_text == "تبدیل عکس به استیکر" and event.is_reply:
        try:
            reply = await event.get_reply_message()
            if reply and reply.photo:
                await event.edit("⏳ در حال تبدیل...")
                file_path = await app.download_media(reply, "photo.webp")
                await app.send_file(event.chat_id, file_path, reply_to=reply.id, force_document=False)
                if os.path.exists(file_path): os.remove(file_path)
                await event.delete()
            else:
                await event.edit("❌ لطفا روی عکس ریپلای کنید.")
        except Exception as e: await event.edit(f"❌ خطا: {e}")
        return

    elif cmd_text == "ساخت استیکر" and event.is_reply:
        try:
            reply = await event.get_reply_message()
            if reply and reply.photo:
                await event.edit("🖼 در حال ساخت استیکر...")
                file_path = await app.download_media(reply, "custom.webp")
                await app.send_file(event.chat_id, file_path, reply_to=reply.id)
                if os.path.exists(file_path): os.remove(file_path)
                await event.delete()
            else:
                await event.edit("❌ لطفا روی عکس ریپلای کنید.")
        except Exception as e: await event.edit(f"❌ خطا: {e}")
        return

    elif cmd_text == "تبدیل عکس به گیف" and event.is_reply:
        try:
            reply = await event.get_reply_message()
            if reply and reply.photo:
                await event.edit("⏳ در حال تبدیل...")
                file_path = await app.download_media(reply, "animation.gif")
                await app.send_file(event.chat_id, file_path, reply_to=reply.id, video_note=True)
                if os.path.exists(file_path): os.remove(file_path)
                await event.delete()
            else:
                await event.edit("❌ لطفا روی عکس ریپلای کنید.")
        except Exception as e: await event.edit(f"❌ خطا: {e}")
        return

    # ---------- افکت متن ----------
    elif cmd_text == "افکت متن روشن":
        text_effect_enabled = True
        await event.edit("<blockquote>✨ افکت متن روشن شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "افکت متن خاموش":
        text_effect_enabled = False
        await event.edit("<blockquote>✨ افکت متن خاموش شد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("نوع افکت "):
        effect = cmd_text.replace("نوع افکت ", "").strip()
        valid_effects = ["بولد", "ایتالیک", "زیرخط", "خط‌خورده", "نقل‌قول", "اسپویلر", "تدریجی", "تایپ"]
        effect_map = {
            "بولد": "bold",
            "ایتالیک": "italic",
            "زیرخط": "underline",
            "خط‌خورده": "strike",
            "نقل‌قول": "quote",
            "اسپویلر": "spoiler",
            "تدریجی": "gradient",
            "تایپ": "type"
        }
        if effect in valid_effects:
            text_effect_type = effect_map[effect]
            await event.edit(f"<blockquote>👾 حالت افکت {effect} انتخاب شد.</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ نوع افکت نامعتبر</blockquote>", parse_mode='html')
        return

    # ---------- ریکت متنی ----------
    elif cmd_text == "ریکت روشن":
        update_json_config("auto_react", "on")
        await event.edit("<blockquote>✅ ریکت خودکار روشن شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "ریکت خاموش":
        update_json_config("auto_react", "off")
        await event.edit("<blockquote>❌ ریکت خودکار خاموش شد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("ریکت ") and event.is_reply:
        emoji = cmd_text.replace("ریکت ", "").strip()
        if emoji:
            reply_msg = await event.get_reply_message()
            if reply_msg and reply_msg.sender_id:
                reactions[reply_msg.sender_id] = emoji
                await event.edit(f"<blockquote>🔧 ریکت {emoji} برای کاربر تنظیم شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً ایموجی را وارد کنید</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست ریکت":
        if reactions:
            list_str = "\n".join([f"{k} → {v}" for k, v in reactions.items()])
            await event.edit(f"📌 لیست ریکت‌ها:\n{list_str}")
        else:
            await event.edit("<blockquote>📭 لیست ریکت خالی است</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی لیست ریکت":
        reactions.clear()
        await event.edit("<blockquote>🧹 لیست ریکت پاکسازی شد</blockquote>", parse_mode='html')
        return

    # ---------- فیلتر کلمات ----------
    elif cmd_text == "فیلتر کلمات روشن":
        filter_enabled = True
        await event.edit("<blockquote>✅ فیلتر کلمات روشن شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "فیلتر کلمات خاموش":
        filter_enabled = False
        await event.edit("<blockquote>❌ فیلتر کلمات خاموش شد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("فیلتر کلمه "):
        word = cmd_text.replace("فیلتر کلمه ", "").strip()
        if word:
            if word not in filter_words:
                filter_words.append(word)
                await event.edit(f"<blockquote>کلمه [{word}] فیلتر شد</blockquote>", parse_mode='html')
            else:
                await event.edit(f"<blockquote>⚠️ کلمه [{word}] قبلاً فیلتر شده</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کلمه خالی است</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست فیلتر":
        if filter_words:
            list_str = "\n".join([f"- {w}" for w in filter_words])
            await event.edit(f"📋 لیست فیلتر:\n{list_str}")
        else:
            await event.edit("<blockquote>لیست فیلتر خالی میباشد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("حذف فیلتر "):
        word = cmd_text.replace("حذف فیلتر ", "").strip()
        if word in filter_words:
            filter_words.remove(word)
            await event.edit("<blockquote>حذف شد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کلمه در لیست فیلتر نیست</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی کلمات فیلتر":
        count = len(filter_words)
        filter_words.clear()
        if count == 0:
            await event.edit("<blockquote>لیست فیلتر قبلاً خالی است</blockquote>", parse_mode='html')
        else:
            await event.edit(f"<blockquote>لیست فیلتر پاک شد ({count} مورد)</blockquote>", parse_mode='html')
        return

    # ---------- سکوت ----------
    elif cmd_text == "سکوت" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if event.is_private:
                if user_id not in mute_pvs:
                    mute_pvs.append(user_id)
                    await event.edit("<blockquote>🔇 کاربر به سکوت اضافه شد</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>⚠️ کاربر قبلاً در سکوت است</blockquote>", parse_mode='html')
            else:
                chat_id = event.chat_id
                if chat_id not in mute_groups:
                    mute_groups[chat_id] = []
                if user_id not in mute_groups[chat_id]:
                    mute_groups[chat_id].append(user_id)
                    await event.edit("<blockquote>🔇 کاربر به سکوت اضافه شد</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>⚠️ کاربر قبلاً در سکوت است</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "حذف سکوت" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if event.is_private:
                if user_id in mute_pvs:
                    mute_pvs.remove(user_id)
                    await event.edit("<blockquote>🔈 کاربر از سکوت خارج شد</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>⚠️ کاربر در سکوت نیست</blockquote>", parse_mode='html')
            else:
                chat_id = event.chat_id
                if chat_id in mute_groups and user_id in mute_groups[chat_id]:
                    mute_groups[chat_id].remove(user_id)
                    await event.edit("<blockquote>🔈 کاربر از سکوت خارج شد</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>⚠️ کاربر در سکوت نیست</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی لیست سکوت":
        mute_pvs = []
        mute_groups = {}
        await event.edit("<blockquote>🧹 لیست سکوت پاک شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست سکوت":
        if mute_pvs:
            await event.edit(f"🔇 لیست سکوت پیوی: {', '.join(map(str, mute_pvs))}")
        else:
            await event.edit("<blockquote>🔇 لیست سکوت خالی است</blockquote>", parse_mode='html')
        return

    # ---------- دشمن و دوست ----------
    elif cmd_text == "تنظیم دشمن" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if user_id not in enemies_pvs:
                enemies_pvs.append(user_id)
                await event.edit("<blockquote>☠️ کاربر به لیست دشمنان اضافه شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>⚠️ کاربر قبلاً در لیست دشمنان است</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "حذف دشمن" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if user_id in enemies_pvs:
                enemies_pvs.remove(user_id)
                await event.edit("<blockquote>🗑 کاربر از لیست دشمنان حذف شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>⚠️ کاربر در لیست دشمنان نیست</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست دشمن":
        if enemies_pvs:
            names = []
            for uid in enemies_pvs:
                try:
                    user = await app.get_entity(uid)
                    names.append(user.first_name or str(uid))
                except:
                    names.append(str(uid))
            await event.edit(f"☠️ لیست دشمنان: {', '.join(names)}")
        else:
            await event.edit("<blockquote>📌 لیست دشمنان: خالی</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی لیست دشمن":
        enemies_pvs = []
        enemies_groups = {}
        await event.edit("<blockquote>🧹 لیست دشمنان پاکسازی شد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "تنظیم دوست" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if user_id not in friends_pvs:
                friends_pvs.append(user_id)
                await event.edit("<blockquote>💞 کاربر به لیست دوستان اضافه شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>⚠️ کاربر قبلاً در لیست دوستان است</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "حذف دوست" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            user_id = reply_msg.sender_id
            if user_id in friends_pvs:
                friends_pvs.remove(user_id)
                await event.edit("<blockquote>🗑 کاربر از لیست دوستان حذف شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>⚠️ کاربر در لیست دوستان نیست</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست دوست":
        if friends_pvs:
            names = []
            for uid in friends_pvs:
                try:
                    user = await app.get_entity(uid)
                    names.append(user.first_name or str(uid))
                except:
                    names.append(str(uid))
            await event.edit(f"💞 لیست دوستان: {', '.join(names)}")
        else:
            await event.edit("<blockquote>📌 لیست دوستان: خالی</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی لیست دوست":
        friends_pvs = []
        friends_groups = {}
        await event.edit("<blockquote>🧹 لیست دوستان پاکسازی شد</blockquote>", parse_mode='html')
        return

    # ---------- بلاک ----------
    elif cmd_text == "بلاک" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            try:
                await app.block_user(reply_msg.sender_id)
                await event.edit("<blockquote>✅ کاربر با موفقیت بلاک شد</blockquote>", parse_mode='html')
            except:
                await event.edit("<blockquote>❌ خطا در بلاک</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "انبلاک" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            try:
                await app.unblock_user(reply_msg.sender_id)
                await event.edit("<blockquote>✅ کاربر با موفقیت انبلاک شد</blockquote>", parse_mode='html')
            except:
                await event.edit("<blockquote>❌ خطا در انبلاک</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    # ---------- ساخت کانال/گروه ----------
    elif cmd_text.startswith("ساخت کانال "):
        name = cmd_text.replace("ساخت کانال ", "").strip()
        if name:
            try:
                result = await app(CreateChannelRequest(
                    title=name,
                    about=name,
                    megagroup=False
                ))
                await event.edit(f"<blockquote>✅ کانال {name} با موفقیت ساخته شد\nآیدی: {result.chats[0].id}</blockquote>", parse_mode='html')
            except:
                await event.edit("<blockquote>❌ خطا در ساخت کانال</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً نام کانال را وارد کنید</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("ساخت گروه "):
        name = cmd_text.replace("ساخت گروه ", "").strip()
        if name:
            try:
                result = await app(CreateChannelRequest(
                    title=name,
                    about=name,
                    megagroup=True
                ))
                await event.edit(f"<blockquote>✅ گروه {name} با موفقیت ساخته شد\nآیدی: {result.chats[0].id}</blockquote>", parse_mode='html')
            except:
                await event.edit("<blockquote>❌ خطا در ساخت گروه</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ لطفاً نام گروه را وارد کنید</blockquote>", parse_mode='html')
        return

    # ---------- اسپم ----------
    elif cmd_text.startswith("اسپم "):
        parts = cmd_text.split(maxsplit=2)
        if len(parts) >= 3:
            try:
                count = int(parts[1])
                spam_text = parts[2]
                await event.delete()
                for _ in range(min(count, 50)):
                    await app.send_message(event.chat_id, spam_text)
                    await asyncio.sleep(0.1)
            except ValueError:
                await event.edit("<blockquote>❌ تعداد باید عدد باشد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ فرمت: اسپم [تعداد] [متن]</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("اسپم سریع "):
        parts = cmd_text.split(maxsplit=2)
        if len(parts) >= 3:
            try:
                count = int(parts[1])
                spam_text = parts[2]
                await event.delete()
                for _ in range(min(count, 50)):
                    await app.send_message(event.chat_id, spam_text)
                    await asyncio.sleep(0.01)
            except ValueError:
                await event.edit("<blockquote>❌ تعداد باید عدد باشد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ فرمت: اسپم سریع [تعداد] [متن]</blockquote>", parse_mode='html')
        return

    # ---------- حذف انبوه ----------
    elif cmd_text.startswith("حذف "):
        try:
            count = int(cmd_text.replace("حذف ", "").strip())
            if count <= 0 or count > 100:
                await event.edit("<blockquote>❌ تعداد باید بین 1 تا 100 باشد</blockquote>", parse_mode='html')
                return
            deleted = 0
            async for msg in app.iter_messages(event.chat_id, limit=count+1):
                if msg.id == event.id:
                    continue
                try:
                    await msg.delete()
                    deleted += 1
                except:
                    pass
            await event.edit(f"<blockquote>🗑 {deleted} پیام حذف شد</blockquote>", parse_mode='html')
        except ValueError:
            await event.edit("<blockquote>❌ تعداد باید عدد باشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "حذف" and event.is_reply:
        try:
            reply_msg = await event.get_reply_message()
            await reply_msg.delete()
            await event.delete()
        except:
            await event.edit("<blockquote>❌ خطا در حذف</blockquote>", parse_mode='html')
        return

    # ---------- کپی پروفایل ----------
    elif cmd_text == "کپی پروفایل" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.sender_id:
            try:
                user = await app.get_entity(reply_msg.sender_id)
                await app(UpdateProfileRequest(
                    first_name=user.first_name or "",
                    last_name=user.last_name or "",
                    about=getattr(user, 'about', "") or ""
                ))
                await event.edit("<blockquote>🕶 پروفایل کاربر با موفقیت کپی شد</blockquote>", parse_mode='html')
            except:
                await event.edit("<blockquote>❌ خطا در کپی پروفایل</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ کاربر یافت نشد</blockquote>", parse_mode='html')
        return

    # ---------- فیلم به گیف ----------
    elif cmd_text == "ساخت گیف" and event.is_reply:
        reply_msg = await event.get_reply_message()
        if reply_msg and reply_msg.video:
            await event.edit("<blockquote>🎞 در حال ساخت گیف...</blockquote>", parse_mode='html')
            await event.edit("<blockquote>🎬 گیف ساخته شد (در نسخه کامل با ffmpeg)</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("فیلم به گیف ") and event.is_reply:
        try:
            duration = int(cmd_text.replace("فیلم به گیف ", "").strip())
            if duration < 1 or duration > 10: duration = 5
        except: duration = 5
        await event.edit(f"<blockquote>🎞 در حال تبدیل فیلم به گیف ({duration}s)...</blockquote>", parse_mode='html')
        return

    # ---------- تبچی ----------
    elif cmd_text == "تبچی روشن":
        if not tabchi_enabled:
            tabchi_enabled = True
            for bid in list(banners.keys()):
                if bid not in active_tasks:
                    task = asyncio.create_task(banner_sender(bid))
                    active_tasks[bid] = task
            await event.edit("<blockquote>📣 تبچی روشن شد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>⚠️ تبچی قبلاً روشن است</blockquote>", parse_mode='html')
        return

    elif cmd_text == "تبچی خاموش":
        if tabchi_enabled:
            tabchi_enabled = False
            for task in list(active_tasks.values()):
                task.cancel()
            active_tasks.clear()
            await event.edit("<blockquote>🔕 تبچی خاموش شد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>⚠️ تبچی قبلاً خاموش است</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("بنر ") and event.is_reply:
        parts = cmd_text.split()
        if len(parts) < 2:
            await event.edit("<blockquote>❌ فرمت: بنر <ثانیه> [کپی|فوروارد]</blockquote>", parse_mode='html')
            return
        try:
            interval = int(parts[1])
            if interval <= 0:
                raise ValueError
            mode = parts[2] if len(parts) > 2 else 'کپی'
            if mode not in ['کپی', 'فوروارد']:
                mode = 'کپی'
            mode_type = 'copy' if mode == 'کپی' else 'forward'
            
            reply_msg = await event.get_reply_message()
            if not reply_msg:
                await event.edit("<blockquote>❌ روی پیام مورد نظر ریپلای کنید</blockquote>", parse_mode='html')
                return
                
            banner_id_counter += 1
            bid = banner_id_counter
            banners[bid] = {
                'chat_id': event.chat_id,
                'msg_id': reply_msg.id,
                'interval': interval,
                'mode': mode_type
            }
            if tabchi_enabled:
                task = asyncio.create_task(banner_sender(bid))
                active_tasks[bid] = task
            await event.edit(f"<blockquote>✅ بنر #{bid} افزوده شد (هر {interval}s) [حالت: {mode}]</blockquote>", parse_mode='html')
        except ValueError:
            await event.edit("<blockquote>❌ زمان باید عدد مثبت باشد</blockquote>", parse_mode='html')
        return

    elif cmd_text == "لیست بنر":
        if not banners:
            await event.edit("<blockquote>هیچ بنری ثبت نشده</blockquote>", parse_mode='html')
            return
        list_text = "📋 لیست بنرها:\n"
        chat_banners = {}
        for bid, b in banners.items():
            if b['chat_id'] not in chat_banners:
                chat_banners[b['chat_id']] = []
            chat_banners[b['chat_id']].append(bid)
        
        for cid, bids in chat_banners.items():
            try:
                entity = await app.get_entity(cid)
                title = getattr(entity, 'title', getattr(entity, 'username', f"چت {cid}"))
            except:
                title = f"چت {cid}"
            list_text += f"📌 {title}\n"
            for bid in sorted(bids):
                b = banners[bid]
                mode_text = 'کپی' if b['mode'] == 'copy' else 'فوروارد'
                list_text += f"• بنر #{bid} | فاصله: {b['interval']}s | حالت: {mode_text}\n"
            list_text += "\n"
        await event.edit(list_text)
        return

    elif cmd_text.startswith("حذف بنر "):
        try:
            bid = int(cmd_text.replace("حذف بنر ", "").strip())
            if bid in banners:
                if bid in active_tasks:
                    active_tasks[bid].cancel()
                    del active_tasks[bid]
                del banners[bid]
                await event.edit(f"<blockquote>🗑️ بنر #{bid} حذف شد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>❌ بنر یافت نشد</blockquote>", parse_mode='html')
        except:
            await event.edit("<blockquote>❌ آیدی بنر نامعتبر</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی بنر چت":
        count = 0
        to_remove = []
        for bid, b in banners.items():
            if b['chat_id'] == event.chat_id:
                to_remove.append(bid)
        for bid in to_remove:
            if bid in active_tasks:
                active_tasks[bid].cancel()
                del active_tasks[bid]
            del banners[bid]
            count += 1
        if count > 0:
            await event.edit(f"<blockquote>🧹 {count} بنر از این گفتگو پاک شد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>هیچ بنری در این گفتگو نبود</blockquote>", parse_mode='html')
        return

    elif cmd_text == "پاکسازی کل تبچی":
        count = len(banners)
        for task in list(active_tasks.values()):
            task.cancel()
        active_tasks.clear()
        banners.clear()
        tabchi_enabled = False
        banner_id_counter = 0
        if count > 0:
            await event.edit(f"<blockquote>🧹 {count} بنر پاک شد | تبچی خاموش شد</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>🧹 تبچی خاموش شد</blockquote>", parse_mode='html')
        return

    elif cmd_text.startswith("حالت بنر "):
        parts = cmd_text.split()
        if len(parts) >= 3 and parts[1].isdigit():
            bid = int(parts[1])
            mode = parts[2] if len(parts) > 2 else None
            if mode and mode in ['کپی', 'فوروارد']:
                mode_type = 'copy' if mode == 'کپی' else 'forward'
                if bid in banners:
                    banners[bid]['mode'] = mode_type
                    await event.edit(f"<blockquote>☄️ حالت بنر #{bid} به {mode} تنظیم شد</blockquote>", parse_mode='html')
                else:
                    await event.edit("<blockquote>❌ بنر یافت نشد</blockquote>", parse_mode='html')
            else:
                await event.edit("<blockquote>❌ فرمت: حالت بنر <id> [کپی|فوروارد]</blockquote>", parse_mode='html')
        else:
            await event.edit("<blockquote>❌ فرمت: حالت بنر <id> [کپی|فوروارد]</blockquote>", parse_mode='html')
        return

    # ---------- کارت ----------
    elif cmd_text.startswith("ثبت کارت"):
        card_match = re.search(r'ثبت کارت\s+(\d{16})\s+(.+)$', cmd_text)
        if card_match:
            card_data["number"] = card_match.group(1)
            card_data["name"] = card_match.group(2).strip()
            
            card_response = (
                "<blockquote>"
                "<b>💳 کارت با موفقیت افزوده شد</b>\n"
                f"شماره: {card_data['number']}\n"
                f"دارنده: {card_data['name']}\n"
                f"برای نمایش بنویس: `کارت`"
                "</blockquote>"
            )
            await event.edit(card_response, parse_mode='html')
        else:
            await event.edit("<blockquote>❌ فرمت صحیح: ثبت کارت 1234567890123456 نام دارنده</blockquote>", parse_mode='html')
        return

    elif cmd_text == "کارت":
        if card_data["number"] != "تنظیم نشده":
            await event.edit(f"`{card_data['number']}`\n**به نام : {card_data['name']}`")
        return

    # ---------- ماشین حساب و پینگ ----------
    elif cmd_text.startswith("محاسبه "):
        expression = cmd_text.replace("محاسبه ", "").strip()
        result, error = calculate(expression)
        await event.edit(f"🧮 **نتیجه:**\n`{expression}` = `{result if not error else error}`")
        return

    elif cmd_text == "پینگ":
        start_time = time.time()
        await event.edit("🔄 پینگ...")
        await event.edit(f"🏓 پینگ: {(time.time() - start_time)*1000:.0f}ms")
        return

    # ---------- فان ----------
    elif cmd_text == "جق" or cmd_text == "kocok":
        e = await event.edit("8✊===D")
        for stage in ["8=✊==D", "8==✊=D", "8===✊D", "8===✊D💦", "8==✊=D💦💦", "8✊===D💦💦💦💦", "اخ کیروم شیکس"]:
            await asyncio.sleep(0.3)
            await e.edit(stage)
        return

    # ---------- ریبوت ----------
    elif cmd_text in ["ریبوت", "ریست", "ریست سلف"]:
        await event.edit("<blockquote>🔄 ربات در حال ریستارت...</blockquote>", parse_mode='html')
        await asyncio.sleep(1)
        sys.exit(0)

    # ---------- موتور ترجمه ----------
    elif cmd_text == "ترجمه" and event.is_reply:
        reply = await event.get_reply_message()
        if not reply or not reply.text:
            await event.edit("❌ روی یک پیام متنی ریپلای کنید")
            return
        
        text_to_translate = reply.text.strip()
        
        has_persian = bool(re.search(r'[\u0600-\u06FF]', text_to_translate))
        frm_lang = "fa" if has_persian else "en"
        target_lang = "en" if has_persian else "fa"
        
        try:
            await event.edit(f"🔄 تشخیص هوشمند زبان فرستنده ({frm_lang}) -> درحال ترجمه به ({target_lang})...")
            async with aiohttp.ClientSession() as session:
                url = f"https://api.codebazan.ir/translate/?from={frm_lang}&to={target_lang}&text={text_to_translate}"
                async with session.get(url) as response:
                    translated = await response.text()
                    if translated:
                        await event.edit(f"🌍 **ترجمه هوشمند ({frm_lang} ➔ {target_lang}):**\n\n<blockquote>{translated}</blockquote>", parse_mode='html')
                    else:
                        await event.edit("❌ خطایی در خروجی سرور ترجمه رخ داد.")
        except Exception as e:
            traceback.print_exc()
            await event.edit(f"❌ خطا: {str(e)}", parse_mode='html')
        return

    elif cmd_text.startswith("ترجمه به ") and event.is_reply:
        target_lang = cmd_text.replace("ترجمه به ", "").strip()
        reply = await event.get_reply_message()
        if reply and reply.text:
            text_to_translate = reply.text.strip()
            frm_lang = "fa" if target_lang == "en" else "en"
            try:
                await event.edit("🔄 در حال ترجمه...", parse_mode='html')
                async with aiohttp.ClientSession() as session:
                    url = f"https://api.codebazan.ir/translate/?from={frm_lang}&to={target_lang}&text={text_to_translate}"
                    async with session.get(url) as response:
                        translated = await response.text()
                        await event.edit(f"🌍 ترجمه به ({target_lang}):\n\n<blockquote>{translated}</blockquote>", parse_mode='html')
            except Exception as e:
                await event.edit(f"❌ خطا: {str(e)}")
        return

# ==================== هندلر پیام‌های ورودی ====================

async def owner_is_offline():
    """Fetch own account's current server status; unknown status means no reply."""
    if online_mode_enabled:
        return False
    try:
        users = await app(functions.users.GetUsersRequest(id=[types.InputUserSelf()]))
        status = users[0].status if users else None
        return isinstance(status, types.UserStatusOffline)
    except Exception as exc:
        logger.warning("Owner presence check failed: %s", type(exc).__name__)
        return False


async def notify_smart_error(reason):
    global smart_error_notified_at
    now = time.monotonic()
    if now - smart_error_notified_at < 120:
        return
    smart_error_notified_at = now
    try:
        await app.send_message("me", "❌ چت هوشمند نتوانست پاسخ بدهد:\n" + reason, parse_mode=None)
    except Exception:
        logger.warning("Could not deliver assistant diagnostic")


@app.on(events.NewMessage(incoming=True))
async def incoming_handler(event):
    global time_save_enabled, auto_react_enabled, reactions, filter_enabled, filter_words, media_locks
    global mute_pvs, mute_groups, enemies_pvs, enemies_groups, friends_pvs, friends_groups
    global pv_lock_enabled, auto_seen_enabled
    global secretary_enabled, secretary_text, secretary_timeout, secretary_last_reply
    global auto_answer_enabled, auto_questions, auto_answers
    global forced_join_enabled, forced_channels
    global spy_users, text_effect_enabled, text_effect_type, shared_config
    
    if event.out:
        return

    # پیام‌های سرویس رسمی تلگرام (از جمله کد ورود) هرگز فوروارد نمی‌شوند.
    if event.sender_id == 777000:
        logger.info("Telegram service message received; forwarding is intentionally disabled.")

    forced_join_enabled = shared_config.get("forced_join", "off") == "on"
    auto_react_enabled = shared_config.get("auto_react", "off") == "on"
    secretary_enabled = shared_config.get("secretary", "off") == "on"
    anti_delete = shared_config.get("anti_delete", "off") == "on"
    anti_edit = shared_config.get("anti_edit", "off") == "on"
    
    # ==================== ثبت کاربران فضول ====================
    if event.is_private and event.sender_id:
        if event.sender_id not in spy_users:
            spy_users.append(event.sender_id)
            if len(spy_users) > 10:
                spy_users.pop(0)
    
    # ==================== عضویت اجباری پیوی ====================
    if event.is_private and event.sender_id and not event.out:
        if forced_join_enabled and forced_channels:
            is_joined, not_joined = await check_user_joined_channels(event.sender_id)
            if not is_joined:
                try:
                    await event.delete()
                    msg = "🔒 برای ادامهٔ گفتگو باید عضو کانال(های) زیر باشی:\n"
                    for ch in not_joined:
                        msg += f"- {ch}\n"
                    msg += "\nبعد از عضویت، دوباره پیام بده ✅"
                    await event.reply(msg)
                    return
                except:
                    pass
    
    # ذخیره پیام‌ها در کش
    if event.is_private and event.sender_id:
        sender = await event.get_sender()
        name = getattr(sender, 'first_name', 'کاربر بدون نام')
        msg_cache[event.id] = {
            'text': event.text or "[رسانه یا پیام بدون متن]",
            'sender_id': event.sender_id,
            'sender_name': name
        }
        if len(msg_cache) > 1000:
            first_key = next(iter(msg_cache))
            msg_cache.pop(first_key)

    # ذخیره تایم‌دار: خود فایل + توضیحات در Saved Messages
    if time_save_enabled and event.is_private and event.media:
        try:
            ttl = getattr(event.media, "ttl_seconds", None) or getattr(event, "ttl_period", None)
            if ttl:
                sender = await event.get_sender()
                name = html.escape(str(getattr(sender, "first_name", None) or "ناشناس"))
                caption = (
                    f"📥 مدیای زمان‌دار دریافت شد\n"
                    f"از: <a href=\"tg://user?id={event.sender_id}\">{name}</a>\n"
                    f"⏰ زمان: {ttl} ثانیه"
                )
                media_bytes = await event.download_media(file=bytes)
                if media_bytes:
                    file_obj = io.BytesIO(media_bytes)
                    msg_file = getattr(event.message, "file", None)
                    original_name = getattr(msg_file, "name", None)
                    ext = getattr(msg_file, "ext", None) or ""
                    mime = (getattr(msg_file, "mime_type", None) or "").lower()
                    if not ext:
                        if mime.startswith("image/"):
                            ext = ".jpg"
                        elif mime.startswith("video/"):
                            ext = ".mp4"
                        elif mime.startswith("audio/"):
                            ext = ".ogg"
                    file_obj.name = original_name or f"ttl_{event.id}{ext or '.dat'}"
                    await app.send_file(
                        "me",
                        file_obj,
                        caption=caption,
                        parse_mode="html",
                        force_document=False,
                        supports_streaming=mime.startswith("video/"),
                    )
                    logger.info("TTL media saved: user=%s msg=%s ttl=%s bytes=%s name=%s mime=%s", event.sender_id, event.id, ttl, len(media_bytes), file_obj.name, mime)
                else:
                    await app.send_message(
                        "me",
                        caption + "\n\n❌ خود فایل از سمت تلگرام قابل دریافت نبود.",
                        parse_mode="html",
                    )
        except Exception as exc:
            logger.exception("Failed to save TTL media: %s", exc)

    # قفل نوع مدیا در پیوی
    if event.is_private and event.media:
        kind = None
        if getattr(event, "sticker", None):
            kind = "sticker"
        elif getattr(event, "gif", None):
            kind = "gif"
        elif getattr(event, "voice", None):
            kind = "voice"
        elif getattr(event, "audio", None):
            kind = "music"
        elif getattr(event, "photo", None):
            kind = "photo"
        elif getattr(event, "video", None):
            kind = "video"
        elif getattr(event, "document", None):
            kind = "file"
        if kind and media_locks.get(kind, False):
            try:
                await event.delete()
            except Exception:
                pass
            return

    # قفل پیوی
    if pv_lock_enabled and event.is_private and event.sender_id:
        try:
            await event.delete()
        except:
            pass

    # فیلتر کلمات
    if filter_enabled and event.is_private and event.text:
        for word in filter_words:
            if word.lower() in event.text.lower():
                try:
                    await event.delete()
                except:
                    pass
                break

    # سکوت
    is_muted = False
    if event.is_private and event.sender_id in mute_pvs:
        is_muted = True
    elif not event.is_private and event.chat_id in mute_groups:
        if event.sender_id in mute_groups[event.chat_id]:
            is_muted = True
    
    if is_muted:
        try:
            await event.delete()
            return
        except:
            pass

    # Intelligent secretary takes priority over canned replies when enabled.
    if (event.is_private and event.text and event.sender_id
            and event.sender_id not in (777000, USER_ID)
            and shared_config.get("smart_chat", "off") == "on"):
        sender = await event.get_sender()
        if sender and not getattr(sender, "bot", False):
            if not await owner_is_offline():
                return
            uid = event.sender_id
            lock = smart_locks.setdefault(uid, asyncio.Lock())
            try:
                async with lock:
                    if shared_config.get("smart_chat", "off") != "on" or not await owner_is_offline():
                        return
                    history = smart_histories.get(uid, [])
                    answer = await assistant_answer(event.text, history, GEMINI_API_KEY, GEMINI_MODEL)
                    if shared_config.get("smart_chat", "off") != "on" or not await owner_is_offline():
                        return
                    await event.reply(answer, parse_mode=None, link_preview=False)
                    smart_histories[uid] = (history + [
                        {"role": "user", "parts": [{"text": event.text[:6000]}]},
                        {"role": "model", "parts": [{"text": answer}]}])[-12:]
                    smart_histories.move_to_end(uid)
                    while len(smart_histories) > 100:
                        smart_histories.popitem(last=False)
                return
            except FloodWaitError as exc:
                await notify_smart_error("تلگرام ارسال پاسخ را موقتاً محدود کرده؛ زمان انتظار: " + str(exc.seconds) + " ثانیه.")
                return
            except Exception as exc:
                reason = str(exc) if isinstance(exc, AssistantError) else "خطا در پردازش یا ارسال پاسخ (" + type(exc).__name__ + ")."
                logger.warning("Smart assistant failed: %s", type(exc).__name__)
                await notify_smart_error(reason)
                return
            finally:
                # Do not remove a lock while another message waits on it.
                if not lock.locked() and not getattr(lock, "_waiters", None):
                    smart_locks.pop(uid, None)

    # دشمن
    if event.sender_id in enemies_pvs:
        try:
            await event.reply(get_random_insult())
            return
        except:
            pass

    # دوست
    if event.sender_id in friends_pvs:
        try:
            await event.reply(get_random_beautiful())
            return
        except:
            pass

    # ریکت خودکار
    if auto_react_enabled and event.sender_id in reactions:
        try:
            emoji = reactions[event.sender_id]
            await app(SendReactionRequest(
                peer=await app.get_input_entity(event.chat_id),
                msg_id=event.id,
                reaction=[ReactionEmoji(emoticon=emoji)]
            ))
        except:
            pass

    # سین خودکار
    if auto_seen_enabled and event.is_private:
        try:
            await app.send_read_acknowledge(event.chat_id, event.id)
        except:
            pass

    # منشی با تایم‌دار
    if secretary_enabled and event.is_private and event.sender_id:
        try:
            now = time.time()
            last_reply_time = secretary_last_reply.get(event.sender_id, 0)
            
            if now - last_reply_time >= secretary_timeout:
                if secretary_text:
                    await event.reply(secretary_text)
                    secretary_last_reply[event.sender_id] = now
                    return
        except:
            pass

    # پاسخ خودکار
    if auto_answer_enabled and event.text:
        msg_text = event.text.strip()
        for i, q in enumerate(auto_questions):
            if q and q.lower() in msg_text.lower():
                if i < len(auto_answers) and auto_answers[i]:
                    try:
                        await event.reply(auto_answers[i])
                        return
                    except:
                        pass

# ==================== هندلر ویرایش پیام ====================

@app.on(events.MessageEdited(incoming=True))
async def on_message_edited(event):
    anti_edit = shared_config.get("anti_edit", "off") == "on"
    if anti_edit and event.is_private and event.id in msg_cache:
        old_data = msg_cache[event.id]
        new_text = event.text or "[پیام بدون متن]"
        if old_data['text'] != new_text:
            mention = f"<a href='tg://user?id={old_data['sender_id']}'>{html.escape(str(old_data['sender_name']))}</a>"
            report = (
                f"<b>✏️ پیام ویرایش شده</b>\n"
                f"👤 از طرف: {mention}\n\n"
                f"قبل از ویرایش:\n"
                f"<blockquote>{html.escape(str(old_data['text']))}</blockquote>\n"
                f"بعد از ویرایش:\n"
                f"<blockquote>{html.escape(str(new_text))}</blockquote>"
            )
            await app.send_message("me", report, parse_mode='html')
            msg_cache[event.id]['text'] = new_text

# ==================== هندلر حذف پیام ====================

@app.on(events.MessageDeleted())
async def on_message_deleted(event):
    anti_delete = shared_config.get("anti_delete", "off") == "on"
    if anti_delete:
        for msg_id in event.deleted_ids:
            if msg_id in msg_cache:
                data = msg_cache[msg_id]
                mention = f"<a href='tg://user?id={data['sender_id']}'>{html.escape(str(data['sender_name']))}</a>"
                report = (
                    f"<b>🗑 پیام حذف شده</b>\n"
                    f"👤 از طرف: {mention}\n"
                    f"💬 متن:\n"
                    f"<blockquote>{html.escape(str(data['text']))}</blockquote>"
                )
                await app.send_message("me", report, parse_mode='html')
                msg_cache.pop(msg_id, None)

# ==================== اجرای اصلی ====================

async def main():
    try:
        app.catch_up = False
        # A worker/service has no interactive stdin. Never let Telethon prompt for
        # a phone number when a StringSession is invalid or unauthorized.
        await app.connect()
        if not await app.is_user_authorized():
            raise RuntimeError(
                f"StringSession for user {USER_ID} is invalid, expired, or unauthorized; "
                "interactive login is disabled for this worker."
            )

        me = await app.get_me()
        print(f"Self client for user {USER_ID} started successfully.")
        
        monitor_task = asyncio.create_task(json_config_monitor(), name="json-config-monitor")
        
        try:
            startup_msg = (
                f'<tg-emoji emoji-id="5316571734604790521">⚡</tg-emoji> نوا سلف روشن شد\n'
                f'<blockquote>اکانت: <a href="tg://user?id={me.id}">{me.id}</a></blockquote>'
            )
            await app.send_message("me", startup_msg, parse_mode='html')
        except Exception:
            pass
        try:
            await app.run_until_disconnected()
        finally:
            monitor_task.cancel()
            await asyncio.gather(monitor_task, return_exceptions=True)
    except Exception as error:
        logger.exception("Critical error during self startup: %s", error)

if __name__ == "__main__":
    app.loop.run_until_complete(main())
