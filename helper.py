import json
import os
import asyncio
import html
from nova_help import COMMANDS
from nova_media import user_banner
from telethon import TelegramClient, events, Button
from telethon.tl.functions.messages import DeleteMessagesRequest
import config

bot = TelegramClient(
    os.path.join(config.DATA_DIR, "helper_bot"),
    api_id=config.API_ID,
    api_hash=config.API_HASH
).start(bot_token=config.HELPER_BOT_TOKEN)

# ==================== متون راهنمای تصحیح شده ==================== #
help_info_user = """<blockquote>🆔 اطلاعات کاربر

با این دستور اطلاعات کامل کاربر رو پیدا کن.

↲ دستور:
<code>ایدی</code> + ریپلای
<code>ایدی</code> @یوزرنیم</blockquote>"""

help_online = """<blockquote>🟢 انلاینی

با این بخش میتونید همیشه اکانتونو آنلاین نگه دارید

↲ دستور:
<code>انلاینی روشن</code>
<code>انلاینی خاموش</code></blockquote>"""

help_delete_main = """<blockquote>🗑️ دستور حذف

شما با استفاده از این دستور میتونی پیام ها رو حذف کنی.

↲ دستور:
<code>حذف</code> [تعداد/ریپلای]</blockquote>"""

help_animation = """<blockquote>🎮 سرگرمی

دستورهای فان و باحال برای چت

↲ دستور:
<code>جق</code></blockquote>"""

help_reaction = """<blockquote>👍 دستور ری‌اکشن

شما با استفاده از این دستور میتونی ری‌اکشن تنظیم کنی.

↲ دستور:
<code>ریکت</code> روشن/خاموش
<code>ریکت</code> [ایموجی] + ریپلای
<code>حذف ریکت</code> [ریپلای]
<code>لیست ریکت</code>
<code>پاکسازی لیست ریکت</code></blockquote>"""

help_spam_main = """<blockquote>💥 دستور اسپم

شما با استفاده از این دستور میتونی پیام اسپم ارسال کنی.

↲ دستور:
<code>اسپم</code> [تعداد] [متن]
<code>اسپم سریع</code> [تعداد] [متن]</blockquote>"""

help_smart_chat = """<blockquote>🤖 چت هوشمند

منشی هوشمند فقط وقتی صاحب اکانت آفلاین باشد به پیام‌های خصوصی پاسخ می‌دهد. هنگام آنلاین‌بودن ساکت می‌ماند؛ گفتگوها در حافظه نگه داشته می‌شوند.

<code>چت هوشمند روشن</code>
<code>چت هوشمند خاموش</code></blockquote>"""

help_premium_clock = """<blockquote>👑 ساعت پرمیوم

ساعت زنده کنار نام با وضعیت ایموجی؛ نیازمند تلگرام پرمیوم.

<code>ساعت پرمیوم روشن</code>
<code>ساعت پرمیوم خاموش</code></blockquote>"""

help_logo = """<blockquote>🎨 ساخت لوگو

با سرویس واقعی و رایگان Ephoto360 لوگو بساز. عدد، طرح را انتخاب می‌کند.

↲ دستور:
<code>لوگو</code> [اسم انگلیسی] [عدد طرح]
مثال: <code>لوگو mms 56</code>
دستور ناقص بی‌صدا نادیده گرفته می‌شود.</blockquote>"""

help_game = """<blockquote>🎲 تقلب در بازی‌های تلگرام

هر چی دلت خواست تو تاس, دارت، بولینگ و ... برنده شو!

↲ دستور:
<code>تاس</code> [عدد ۱-۶]  
<code>دارت</code>  
<code>بولینگ</code>  
<code>بسکتبال</code>  
<code>فوتبال</code> [۱ یا ۴]  
<code>کازینو</code></blockquote>"""

help_convert = """<blockquote>🔄 تبدیل های مدیا

استیکر، عکس، گیف رو به هم تبدیل کن!

↲ دستور:
<code>تبدیل استیکر به عکس</code> + ریپلای  
<code>تبدیل عکس به استیکر</code> + ریپلای  
<code>فیلم به گیف</code> + ریپلای</blockquote>"""

help_block = """<blockquote>🚫 دستور بلاک

شما با استفاده از این دستور میتونی کاربر رو بلاک کنی.

↲ دستور:
<code>بلاک</code> [ریپلای/یوزرنیم]
<code>انبلاک</code> [ریپلای/یوزرنیم]</blockquote>"""

help_silence = """<blockquote>🔇 دستور سکوت

شما با استفاده از این دستور میتونی کاربر رو در گروه سکوت کنی.

↲ دستور:
<code>سکوت</code> [ریپلای/یوزرنیم]
<code>حذف سکوت</code> [ریپلای/یوزرنیم]
<code>لیست سکوت</code>
<code>پاکسازی لیست سکوت</code></blockquote>"""

help_enemy_friend = """<blockquote>😈 دشمن و دوست

دشمناتو اذیت کن، دوستاتو خوشحال!

<b>دشمن:</b>
<code>تنظیم دشمن</code> + ریپلای  
<code>حذف دشمن</code> + ریپلای  
<code>لیست دشمن</code>  
<code>پاکسازی لیست دشمن</code>

<b>دوست:</b>
<code>تنظیم دوست</code> + ریپلای  
<code>حذف دوست</code> + ریپلای  
<code>لیست دوست</code>  
<code>پاکسازی لیست دوست</code></blockquote>"""

help_pvlock = """<blockquote>🔒 قفل پیام‌های خصوصی

<code>قفل پیوی روشن</code> / <code>قفل پیوی خاموش</code>

قفل هر نوع مدیا:
<code>قفل گیف</code> / <code>باز گیف</code>
<code>قفل موزیک</code> / <code>باز موزیک</code>
<code>قفل آهنگ</code> / <code>باز آهنگ</code>
<code>قفل استیکر</code> / <code>باز استیکر</code>
<code>قفل عکس</code> / <code>باز عکس</code>
<code>قفل ویدیو</code> / <code>باز ویدیو</code>
<code>قفل ویس</code> / <code>باز ویس</code>
<code>قفل فایل</code> / <code>باز فایل</code>

مدیای قفل‌شده در پیوی حذف می‌شود.</blockquote>"""

help_secretary_main = """<blockquote>👩‍💼 دستور منشی

شما با استفاده از این دستور میتونی منشی برای پاسخگویی خودکار تنظیم کنی.

↲ دستور:
<code>منشی</code> روشن/خاموش
<code>متن منشی</code> [متن]
<code>تایم منشی</code> [عدد]</blockquote>"""

help_filter_words = """<blockquote>🚫 دستور فیلتر کردن متن

با این دستور ها میتونید کلمه هارو برای پیویتون فیلتر کنید و در صورتی که ارسال بکنند حذف میکنه.

↲ دستور:
<code>فیلتر کلمات</code> روشن/خاموش
<code>فیلتر کلمه</code> [کلمه]  
<code>حذف فیلتر</code> [کلمه]  
<code>لیست فیلتر</code>  
<code>پاکسازی کلمات فیلتر</code></blockquote>"""

help_text_mode = """<blockquote>📝 دستور حالت متن

شما با استفاده از این دستور میتونی حالت متن رو تنظیم کنی.

↲ دستور:
<code>افکت متن</code> روشن/خاموش
<code>نوع افکت</code> [نام حالت]
(بولد، ایتالیک، زیرخط، اسپویلر، تدریجی، تایپ)</blockquote>"""

help_auto_seen = """<blockquote>👁️ دستور فعال‌سازی سین‌خودکار

شما با استفاده از این دستور میتونی هرکی پیام داد بهت سریع ربات سین بزنه.

↲ دستور:
<code>سین خودکار</code> روشن/خاموش</blockquote>"""

help_action_mode = """<blockquote>🎭 دستور حالت اکشن

شما با استفاده از این دستور میتونی حالت اکشن رو تنظیم کنی.

↲ دستور:
<code>حالت اکشن</code> روشن/خاموش
<code>نوع اکشن</code> [نام حالت]
(تایپ، ویس، ویدیو، عکس، سند، استیکر، بازی)</blockquote>"""

help_tabchi_main = """<blockquote>📢 تبچی پیشرفته

بنر هاتو راحت و بدون دردسر تبلغ کن با این قابلیت !

↲ دستور:
<code>تبچی</code> روشن/خاموش
<code>بنر</code> [ثانیه] [فور|کپی] + ریپلای  
<code>لیست بنر</code>  
<code>پاک کردن بنر</code> [کد]  
<code>پاکسازی کل تبچی</code></blockquote>"""

help_self = """<blockquote>📊 دستور سلف

با استفاده از این دستور میتونی پینگ سلفت رو بررسی کنی.

↲ دستور:
<code>پینگ</code></blockquote>"""

help_tag = """<blockquote>🏷️ دستور تگ

شما با استفاده از این دستور میتونی تمامی ممبر هارو با یه متن تگ بکنی.

↲ دستور:
<code>تگ اعضا</code> [ریپلای]
<code>تگ ادمین</code> [ریپلای]</blockquote>"""

help_ai = """<blockquote>💬 دستور هوش مصنوعی

شما با استفاده از این دستور میتونی با هوش مصنوعی چت کنی.

↲ دستور:
<code>هوش مصنوعی</code> [متن]
<code>ai</code> [متن]</blockquote>"""

help_screenshot = """<blockquote>📸 اسکرین‌شات از متن

هرچیز دلخواهت رو به عکس تبدیل کن!

↲ دستور:
<code>اسکرین</code> + ریپلای</blockquote>"""

help_downloader = """<blockquote>📥 دانلودر و کپی پست

هر پستی که بخوای از هر کانال یا گروهی دانلود کن یا کپی کن توی سیو مسیجت

↲ دستور:
<code>دانلود</code> [لینک پست]</blockquote>"""

help_auto_response = """<blockquote>🤖 دستور کنترل پاسخ خودکار

در این دستور میتونید کلمه/جمله تنظیم کنید که اگر پیوی اون رو ارسال کنن پاسخ میده و برای گروه اگر روی شما ریپلای بزنن پاسخ میده.

↲ دستور:
<code>پاسخ</code> روشن/خاموش
<code>افزودن پاسخ</code> [سوال]:[پاسخ]
<code>لیست پاسخ</code>
<code>پاکسازی پاسخ</code></blockquote>"""

help_currency = """<blockquote>💰 دستور قیمت ارز

شما با استفاده از این دستور میتونی قیمت ارز رو ببینی.

↲ دستور:
<code>.نام‌کوین</code>
<code>.دلار</code>
<code>.دلار 10</code>
<code>.بیت</code>
<code>.ترون</code>
"""

help_calculator = """<blockquote>🧮 دستور ماشین حساب

شما با استفاده از این دستور میتونی محاسبات ریاضی انجام بدی.

↲ دستور:
<code>e</code> [عبارت ریاضی]
<code>محاسبه</code> [عبارت ریاضی]</blockquote>"""

help_voice = """<blockquote>🎤 تبدیل متن به ویس

متن فارسی رو به ویس تبدیل کن!

↲ دستور:
<code>ویس</code> [متن]</blockquote>"""

help_first_comment = """<blockquote>💬 دستور کامنت اول

شما با استفاده از این دستور میتونی کامنت اول رو تنظیم کنی.

↲ دستور:
<code>کامنت اول</code> روشن/خاموش
<code>متن کامنت</code> [ریپلای]</blockquote>"""

# ==================== توابع مدیریت کانفیگ ==================== #
def load_config():
    if not os.path.exists(config.CONFIG_FILE):
        return {}
    with open(config.CONFIG_FILE, "r", encoding="utf-8") as f:
        try: return json.load(f)
        except: return {}

def save_config(data):
    with open(config.CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)

def get_user_default_config(all_data, user_id):
    uid_str = str(user_id)
    if uid_str not in all_data:
        all_data[uid_str] = {
            "clock_name": "off",
            "text_effect": "off", 
            "current_effect": "bold",
            "secretary": "off",
            "anti_delete": "off",
            "anti_edit": "off",
            "auto_react": "off",
            "forced_join": "off",
            "welcome": "off",
            "auto_seen": "off",
            "clock_font": 0
        }
        save_config(all_data)
    return all_data[uid_str]

# ==================== ساخت دکمه با رنگ‌بندی ==================== #
def get_main_keyboard(uid):
    return [
        [Button.inline("📖 همهٔ دستورهای سلف", f"allhelp0_{uid}", style="primary")],
        [
            Button.inline("حالت متن", f"effects_{uid}", style="primary"),
            Button.inline("ساعت", f"clock_{uid}", style="primary"),
            Button.inline("نگهبان چت", f"guardian_{uid}", style="primary")
        ],
        [
            Button.inline("ساعت پرمیوم", f"premiumclock_{uid}", style="primary"),
            Button.inline("چت هوشمند", f"smartchat_{uid}", style="primary")
        ],
        [
            Button.inline("پینگ", f"viewself_{uid}", style="primary"),
            Button.inline("لوگو", f"viewlogo_{uid}", style="primary"),
            Button.inline("قفل‌ها", f"viewpvlock_{uid}", style="primary"),
            Button.inline("اکشن", f"viewaction_{uid}", style="primary")
        ],
        [
            Button.inline("دوست و دشمن", f"viewenemyfriend_{uid}", style="primary"),
            Button.inline("منشی", f"viewsecretary_{uid}", style="primary"),
            Button.inline("فیلترکلمات", f"viewfilter_{uid}", style="primary")
        ],
        [
            Button.inline("پاسخ خودکار", f"viewautoresponse_{uid}", style="primary"),
            Button.inline("عضویت اجباری پیوی", f"forcedjoin_{uid}", style="primary")
        ],
        [
            Button.inline("دانلودر", f"viewdownloader_{uid}", style="primary"),
            Button.inline("ریکت", f"reaction_{uid}", style="primary"),
            Button.inline("اسپم", f"viewspam_{uid}", style="primary")
        ],
        [
            Button.inline("سکوت", f"viewsilence_{uid}", style="primary"),
            Button.inline("اطلاعات", f"viewinfouser_{uid}", style="primary"),
            Button.inline("تگ", f"viewtag_{uid}", style="primary"),
            Button.inline("بلاک", f"viewblock_{uid}", style="primary"),
            Button.inline("حذف", f"viewdelete_{uid}", style="primary")
        ],
        [
            Button.inline("سین خودکار", f"autoseen_{uid}", style="primary"),
            Button.inline("هوش مصنوعی", f"viewai_{uid}", style="primary")
        ],
        [
            Button.inline("ترجمه", f"viewtranslate_{uid}", style="primary"),
            Button.inline("انیمیشن", f"viewanimation_{uid}", style="primary"),
            Button.inline("تقلب", f"viewgame_{uid}", style="primary"),
            Button.inline("÷ ×", f"viewcalculator_{uid}", style="primary")
        ],
        [
            Button.inline("تبدیل متن به ویس", f"viewvoice_{uid}", style="primary"),
            Button.inline("سرچ ویس آماده", f"viewvoicefetch_{uid}", style="primary")
        ],
        [
            Button.inline("فضول پروفایل", f"viewspy_{uid}", style="primary"),
            Button.inline("تبچی", f"viewtabchi_{uid}", style="primary"),
            Button.inline("سرچ آهنگ", f"viewmusicfetch_{uid}", style="primary")
        ],
        [
            Button.inline("اسکرین", f"viewscreen_{uid}", style="primary"),
            Button.inline("قیمت ارز", f"viewcurrency_{uid}", style="primary"),
            Button.inline("کامنت اول", f"viewfirstcomment_{uid}", style="primary")
        ],
        [
            Button.inline("« بازگشت", f"close_{uid}", style="danger")
        ]
    ]

def back_button(uid):
    return [[Button.inline("‹ برگشت ›", f"main_{uid}", style="danger")]]

def toggle_button(text, is_on, callback, uid):
    status = "(✓)" if is_on else "(✗)"
    style = "success" if is_on else "danger"
    return Button.inline(f"{text} {status}", f"{callback}_{uid}", style=style)

# ==================== رویداد Inline Query ==================== #
@bot.on(events.InlineQuery(pattern=r"^panel$"))
async def inline_panel(event):
    builder = event.builder
    uid = event.sender_id
    keyboard = get_main_keyboard(uid)
    
    try:
        sender = await event.get_sender()
        banner = await asyncio.wait_for(user_banner(bot, sender), timeout=20)
        result = await builder.photo(
            banner,
            text="<b>𝑷𝒂𝒏𝒆𝒍 𝑺𝒆𝒍𝒇 𝑵𝑶𝑽𝑨</b>",
            parse_mode="html", buttons=keyboard
        )
        await event.answer([result], cache_time=0, private=True)
    except Exception:
        # Keep the help panel usable when Telegram cannot fetch/upload a photo.
        result = builder.article(title="پنل آنلاین سلف", text="<b>𝑷𝒂𝒏𝒆𝒍 𝑺𝒆𝒍𝒇 𝑵𝑶𝑽𝑨</b>", parse_mode="html", buttons=keyboard)
        await event.answer([result], cache_time=0, private=True)

# ==================== رویداد Callback Query ==================== #
@bot.on(events.CallbackQuery())
async def handle_callbacks(callback_query):
    all_data = load_config()
    data_str = callback_query.data.decode('utf-8')
    clicker_id = callback_query.sender_id
    alert_text = None
    
    if "_" not in data_str:
        return
        
    target, creator_id_str = data_str.split("_", 1)
    creator_id = int(creator_id_str)
    cid_str = str(creator_id)

    if clicker_id != creator_id:
        await callback_query.answer("❌ این پنل متعلق به شما نیست!", alert=True)
        return

    user_data = get_user_default_config(all_data, creator_id)

    try:
        if target == "main":
            await callback_query.edit(
                text=f"<b>𝑷𝒂𝒏𝒆𝒍 𝑺𝒆𝒍𝒇 𝑵𝑶𝑽𝑨</b>", 
                parse_mode='html',
                buttons=get_main_keyboard(creator_id)
            )
        
        elif target.startswith("allhelp"):
            page = int(target[len("allhelp"):])
            chunks = []
            chunk = []
            length = 0
            for command, description in COMMANDS:
                line = "<code>" + html.escape(command) + "</code>" + (" — " + html.escape(description) if description else "")
                if chunk and length + len(line) > 720:
                    chunks.append(chunk)
                    chunk, length = [], 0
                chunk.append(line)
                length += len(line) + 1
            if chunk:
                chunks.append(chunk)
            page = max(0, min(page, len(chunks) - 1))
            text = f"<b>همهٔ دستورهای سلف · {page+1}/{len(chunks)}</b>\nدستورها را از اکانت خودت ارسال کن.\n\n" + "\n".join(chunks[page])
            navigation = []
            if page:
                navigation.append(Button.inline("قبلی", f"allhelp{page-1}_{creator_id}", style="primary"))
            if page+1 < len(chunks):
                navigation.append(Button.inline("بعدی", f"allhelp{page+1}_{creator_id}", style="primary"))
            await callback_query.edit(text, parse_mode="html", buttons=([navigation] if navigation else []) + back_button(creator_id))

        elif target in ("smartchat", "togglesmartchat"):
            if target == "togglesmartchat":
                user_data["smart_chat"] = "off" if user_data.get("smart_chat", "off") == "on" else "on"
                all_data[cid_str] = user_data
                save_config(all_data)
            keyboard = [[toggle_button("چت هوشمند", user_data.get("smart_chat", "off") == "on", "togglesmartchat", creator_id)], *back_button(creator_id)]
            await callback_query.edit(help_smart_chat, parse_mode="html", buttons=keyboard)

        elif target in ("premiumclock", "togglepremiumclock"):
            if target == "togglepremiumclock":
                enabled = user_data.get("clock_premium", "off") != "on"
                if enabled:
                    sender = await callback_query.get_sender()
                    if not getattr(sender, "premium", False):
                        await callback_query.answer("این قابلیت نیاز به تلگرام پرمیوم دارد.", alert=True)
                        return
                user_data["clock_premium"] = "on" if enabled else "off"
                all_data[cid_str] = user_data
                save_config(all_data)
            keyboard = [[toggle_button("ساعت پرمیوم", user_data.get("clock_premium", "off") == "on", "togglepremiumclock", creator_id)], *back_button(creator_id)]
            await callback_query.edit(help_premium_clock, parse_mode="html", buttons=keyboard)

        # ========== نمایش راهنماها با دکمه برگشت قرمز ========== #
        elif target == "viewself":
            await callback_query.edit(text=help_self, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewlogo":
            await callback_query.edit(text=help_logo, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewpvlock":
            await callback_query.edit(text=help_pvlock, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewaction":
            await callback_query.edit(text=help_action_mode, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewenemyfriend":
            await callback_query.edit(text=help_enemy_friend, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewsecretary":
            await callback_query.edit(text=help_secretary_main, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewfilter":
            await callback_query.edit(text=help_filter_words, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewautoresponse":
            await callback_query.edit(text=help_auto_response, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewdownloader":
            await callback_query.edit(text=help_downloader, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewspam":
            await callback_query.edit(text=help_spam_main, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewsilence":
            await callback_query.edit(text=help_silence, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewinfouser":
            await callback_query.edit(text=help_info_user, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewtag":
            await callback_query.edit(text=help_tag, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewblock":
            await callback_query.edit(text=help_block, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewdelete":
            await callback_query.edit(text=help_delete_main, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewai":
            await callback_query.edit(text=help_ai, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewtranslate":
            await callback_query.edit(
                text="<blockquote>🌐 دستورات ترجمه\n\n`ترجمه` روی متن فارسی ➔ انگلیسی\n`ترجمه` روی متن انگلیسی ➔ فارسی</blockquote>", 
                parse_mode='html', 
                buttons=back_button(creator_id)
            )
        elif target == "viewanimation":
            await callback_query.edit(text=help_animation, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewgame":
            await callback_query.edit(text=help_game, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewcalculator":
            await callback_query.edit(text=help_calculator, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewvoice":
            await callback_query.edit(text=help_voice, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewvoicefetch":
            await callback_query.edit(
                text="<blockquote>🎤 سرچ ویس آماده\n\n`صوت` [نام] [عدد]</blockquote>", 
                parse_mode='html', 
                buttons=back_button(creator_id)
            )
        elif target == "viewspy":
            await callback_query.edit(
                text="<blockquote>🕵️‍♂️ فضول پروفایل\n\n`فضول` یا `فضول ها`</blockquote>", 
                parse_mode='html', 
                buttons=back_button(creator_id)
            )
        elif target == "viewtabchi":
            await callback_query.edit(text=help_tabchi_main, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewmusicfetch":
            await callback_query.edit(
                text="<blockquote>🎵 سرچ آهنگ\n\n`اهنگ` [نام] [عدد]</blockquote>", 
                parse_mode='html', 
                buttons=back_button(creator_id)
            )
        elif target == "viewscreen":
            await callback_query.edit(text=help_screenshot, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewcurrency":
            await callback_query.edit(text=help_currency, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewfirstcomment":
            await callback_query.edit(text=help_first_comment, parse_mode='html', buttons=back_button(creator_id))
        elif target == "viewreaction":
            await callback_query.edit(text=help_reaction, parse_mode='html', buttons=back_button(creator_id))
            
        # ========== پنل ساعت پروفایل فیکس شیشه‌ای ۲تایی ========== #
        elif target == "clock":
            is_on = user_data.get("clock_name", "off") == "on"
            current_font = int(user_data.get("clock_font", 0))
            
            def font_chk(idx): return "✅" if current_font == idx and is_on else ""
            
            keyboard = [
                [toggle_button("ساعت", is_on, "toggleclock", creator_id)],
                [
                    Button.inline(f"𝟶𝟶:𝟶𝟶 {font_chk(0)}", f"setfont0_{creator_id}", style="primary"),
                    Button.inline(f"⓪⓪:⓪⓪ {font_chk(1)}", f"setfont1_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"𝟬𝟬:𝟬𝟬 {font_chk(2)}", f"setfont2_{creator_id}", style="primary"),
                    Button.inline(f"𝟢𝟢:𝟢𝟢 {font_chk(3)}", f"setfont3_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"００:００ {font_chk(4)}", f"setfont4_{creator_id}", style="primary"),
                    Button.inline(f"₀₀:₀₀ {font_chk(5)}", f"setfont5_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"⁰⁰:⁰⁰ {font_chk(6)}", f"setfont6_{creator_id}", style="primary"),
                    Button.inline(f"𝟬𝟬:𝟬𝟬 [𝑩] {font_chk(7)}", f"setfont7_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"𝟘𝟘:𝟘𝟘 {font_chk(8)}", f"setfont8_{creator_id}", style="primary"),
                    Button.inline(f"❶❶:❶❶ {font_chk(9)}", f"setfont9_{creator_id}", style="primary")
                ],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(
                f"› **پنل ساعت پروفایل**", 
                buttons=keyboard
            )

        elif target == "toggleclock":
            user_data["clock_name"] = "off" if user_data.get("clock_name", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            
            # بازخوانی دکمه‌ها برای رفرش وضعیت کلیدها
            is_on = user_data["clock_name"] == "on"
            current_font = int(user_data.get("clock_font", 0))
            def font_chk(idx): return "✅" if current_font == idx and is_on else ""
            keyboard = [
                [toggle_button("ساعت", is_on, "toggleclock", creator_id)],
                [Button.inline(f"𝟶𝟶:𝟶𝟶 {font_chk(0)}", f"setfont0_{creator_id}", style="primary"), Button.inline(f"⓪⓪:⓪⓪ {font_chk(1)}", f"setfont1_{creator_id}", style="primary")],
                [Button.inline(f"𝟬𝟬:𝟬𝟬 {font_chk(2)}", f"setfont2_{creator_id}", style="primary"), Button.inline(f"𝟢𝟢:𝟢𝟢 {font_chk(3)}", f"setfont3_{creator_id}", style="primary")],
                [Button.inline(f"００:００ {font_chk(4)}", f"setfont4_{creator_id}", style="primary"), Button.inline(f"₀₀:₀₀ {font_chk(5)}", f"setfont5_{creator_id}", style="primary")],
                [Button.inline(f"⁰⁰:⁰⁰ {font_chk(6)}", f"setfont6_{creator_id}", style="primary"), Button.inline(f"𝟬𝟬:𝟬𝟬 [𝑩] {font_chk(7)}", f"setfont7_{creator_id}", style="primary")],
                [Button.inline(f"𝟘𝟘:𝟘𝟘 {font_chk(8)}", f"setfont8_{creator_id}", style="primary"), Button.inline(f"❶❶:❶❶ {font_chk(9)}", f"setfont9_{creator_id}", style="primary")],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        elif target.startswith("setfont"):
            font_idx = int(target.replace("setfont", ""))
            user_data["clock_font"] = font_idx
            user_data["clock_name"] = "on" # اتوماتیک ساعت روشن بشه وقتی فونت رو تغییر میده
            
            all_data[cid_str] = user_data
            save_config(all_data)
            
            is_on = True
            def font_chk(idx): return "✅" if font_idx == idx else ""
            keyboard = [
                [toggle_button("ساعت", is_on, "toggleclock", creator_id)],
                [Button.inline(f"𝟶𝟶:𝟶𝟶 {font_chk(0)}", f"setfont0_{creator_id}", style="primary"), Button.inline(f"⓪⓪:⓪⓪ {font_chk(1)}", f"setfont1_{creator_id}", style="primary")],
                [Button.inline(f"𝟬𝟬:𝟬𝟬 {font_chk(2)}", f"setfont2_{creator_id}", style="primary"), Button.inline(f"𝟢𝟢:𝟢𝟢 {font_chk(3)}", f"setfont3_{creator_id}", style="primary")],
                [Button.inline(f"００:００ {font_chk(4)}", f"setfont4_{creator_id}", style="primary"), Button.inline(f"₀₀:₀₀ {font_chk(5)}", f"setfont5_{creator_id}", style="primary")],
                [Button.inline(f"⁰⁰:⁰⁰ {font_chk(6)}", f"setfont6_{creator_id}", style="primary"), Button.inline(f"𝟬𝟬:𝟬𝟬 [𝑩] {font_chk(7)}", f"setfont7_{creator_id}", style="primary")],
                [Button.inline(f"𝟘𝟘:𝟘𝟘 {font_chk(8)}", f"setfont8_{creator_id}", style="primary"), Button.inline(f"❶❶:❶❶ {font_chk(9)}", f"setfont9_{creator_id}", style="primary")],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        # ========== تنظیمات حالت متن ========== #
        elif target == "effects":
            cur = user_data.get("current_effect", "bold")
            is_on = user_data.get("text_effect", "off") == "on"
            def check(name): return "(✔️)" if cur == name and is_on else "(✖️)"
            
            keyboard = [
                [
                    Button.inline(f"بولد {check('bold')}", f"setfxbold_{creator_id}", style="primary"),
                    Button.inline(f"ایتالیک {check('italic')}", f"setfxitalic_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"زیر خط {check('underline')}", f"setfxunderline_{creator_id}", style="primary"),
                    Button.inline(f"اسپویلر {check('spoiler')}", f"setfxspoiler_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"خط‌خورده {check('strike')}", f"setfxstrike_{creator_id}", style="primary"),
                    Button.inline(f"منشن {check('type')}", f"setfxtype_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"نقل‌قول {check('quote')}", f"setfxquote_{creator_id}", style="primary"),
                    Button.inline(f"تدریجی {check('gradient')}", f"setfxgradient_{creator_id}", style="primary")
                ],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(
                f"› **تنظیمات حالت متن**", 
                buttons=keyboard
            )

        elif target.startswith("setfx"):
            fx_name = target.replace("setfx", "")
            if user_data.get("current_effect") == fx_name and user_data.get("text_effect", "off") == "on":
                user_data["text_effect"] = "off"
            else:
                user_data["current_effect"] = fx_name
                user_data["text_effect"] = "on"
                
            all_data[cid_str] = user_data
            save_config(all_data)
            
            cur = user_data.get("current_effect", "bold")
            is_on = user_data.get("text_effect", "off") == "on"
            def check(name): return "(✔️)" if cur == name and is_on else "(✖️)"
            
            keyboard = [
                [
                    Button.inline(f"بولد {check('bold')}", f"setfxbold_{creator_id}", style="primary"),
                    Button.inline(f"ایتالیک {check('italic')}", f"setfxitalic_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"زیر خط {check('underline')}", f"setfxunderline_{creator_id}", style="primary"),
                    Button.inline(f"اسپویلر {check('spoiler')}", f"setfxspoiler_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"خط‌خورده {check('strike')}", f"setfxstrike_{creator_id}", style="primary"),
                    Button.inline(f"منشن {check('type')}", f"setfxtype_{creator_id}", style="primary")
                ],
                [
                    Button.inline(f"نقل‌قول {check('quote')}", f"setfxquote_{creator_id}", style="primary"),
                    Button.inline(f"تدریجی {check('gradient')}", f"setfxgradient_{creator_id}", style="primary")
                ],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        # ========== تنظیمات نگهبان چت ========== #
        elif target == "guardian":
            del_is_on = user_data.get("anti_delete", "off") == "on"
            edit_is_on = user_data.get("anti_edit", "off") == "on"
            keyboard = [
                [toggle_button("ذخیره پیام حذف شده", del_is_on, "toggleantidel", creator_id)],
                [toggle_button("ذخیره پیام ویرایش", edit_is_on, "toggleantiedit", creator_id)],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(
                f"› **تنظیمات نگهبان چت**", 
                buttons=keyboard
            )

        elif target == "toggleantidel":
            user_data["anti_delete"] = "off" if user_data.get("anti_delete", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            del_is_on = user_data["anti_delete"] == "on"
            edit_is_on = user_data.get("anti_edit", "off") == "on"
            keyboard = [
                [toggle_button("ذخیره پیام حذف شده", del_is_on, "toggleantidel", creator_id)],
                [toggle_button("ذخیره پیام ویرایش", edit_is_on, "toggleantiedit", creator_id)],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        elif target == "toggleantiedit":
            user_data["anti_edit"] = "off" if user_data.get("anti_edit", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            del_is_on = user_data.get("anti_delete", "off") == "on"
            edit_is_on = user_data["anti_edit"] == "on"
            keyboard = [
                [toggle_button("ذخیره پیام حذف شده", del_is_on, "toggleantidel", creator_id)],
                [toggle_button("ذخیره پیام ویرایش", edit_is_on, "toggleantiedit", creator_id)],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        # ========== تنظیمات ری‌اکشن ========== #
        elif target == "reaction":
            is_on = user_data.get("auto_react", "off") == "on"
            keyboard = [
                [toggle_button("ریکت خودکار", is_on, "togglereact", creator_id)],
                [Button.inline("نمایش راهنمای ری‌اکشن ❓", f"viewreaction_{creator_id}", style="primary")],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(
                f"› **تنظیمات ری‌اکشن**", 
                buttons=keyboard
            )

        elif target == "togglereact":
            user_data["auto_react"] = "off" if user_data.get("auto_react", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            is_on = user_data["auto_react"] == "on"
            keyboard = [
                [toggle_button("ریکت خودکار", is_on, "togglereact", creator_id)],
                [Button.inline("نمایش راهنمای ری‌اکشن ❓", f"viewreaction_{creator_id}", style="primary")],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        # ========== تنظیمات عضویت اجباری ========== #
        elif target == "forcedjoin":
            is_on = user_data.get("forced_join", "off") == "on"
            keyboard = [
                [toggle_button("عضویت اجباری", is_on, "toggleforced", creator_id)],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(
                f"› **تنظیمات عضویت اجباری پیوی**", 
                buttons=keyboard
            )

        elif target == "toggleforced":
            user_data["forced_join"] = "off" if user_data.get("forced_join", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            is_on = user_data["forced_join"] == "on"
            keyboard = [
                [toggle_button("عضویت اجباری", is_on, "toggleforced", creator_id)],
                [Button.inline("بازگشت", f"main_{creator_id}", style="danger")]
            ]
            await callback_query.edit(buttons=keyboard)

        # ========== سین خودکار (با پیام وضعیت) ========== #
        elif target == "autoseen":
            user_data["auto_seen"] = "off" if user_data.get("auto_seen", "off") == "on" else "on"
            all_data[cid_str] = user_data
            save_config(all_data)
            status = "✅" if user_data["auto_seen"] == "on" else "❌"
            alert_text = f"💡 سین خودکار {status}"
            await callback_query.answer(alert_text, alert=True)

        # ========== بستن پنل ========== #
        elif target == "close":
            await callback_query.edit("<b>● پنل بسته شد ●</b>", parse_mode='html')

    except Exception as e:
        print(f"Error: {e}")

print("✅ Helper Bot running perfectly with full clock font selector...")
bot.run_until_disconnected()
