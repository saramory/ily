<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,20,24&height=260&section=header&text=Nova%20Self&fontSize=78&fontColor=ffffff&animation=fadeIn&fontAlignY=36&desc=Telegram%20Self%20Bot%20%E2%80%A2%20Store%20%E2%80%A2%20AI%20%E2%80%A2%20Railway%20Ready&descAlignY=58&descSize=20" alt="Nova Self" width="100%"/>

<a href="https://git.io/typing-svg">
  <img src="https://readme-typing-svg.demolab.com?font=Fira+Code&weight=600&size=22&duration=2800&pause=900&color=A78BFA&center=true&vCenter=true&width=640&height=48&lines=%F0%9F%9A%80+Deploy+in+minutes+on+Railway;%F0%9F%A4%96+Gemini+AI+built-in+chat;%E2%8F%B0+Live+profile+clock+%26+text+effects;%F0%9F%9B%A1%EF%B8%8F+Anti-delete+%7C+Anti-edit+%7C+Auto-save;%F0%9F%9B%92+Sell+%26+manage+self+subscriptions" alt="Typing SVG"/>
</a>

<br/>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Telethon](https://img.shields.io/badge/Telethon-1.x-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)
![Railway](https://img.shields.io/badge/Railway-Ready-0B0D0E?style=for-the-badge&logo=railway&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Included-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-AI-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)

[![Deploy on Railway](https://railway.com/button.svg)](https://railway.com/new/github)

</div>

<div dir="rtl" align="right">

## ✨ نوا سلف چیه؟

**نوا سلف** یه سیستم کامل «سلف‌بات تلگرام» هست که از سه بخش ساخته شده:

- 🛒 **ربات فروش و مدیریت** — کاربرها سلف می‌خرن، وارد اکانتشون می‌شن و سلفشون روشن/خاموش/حذف می‌شه. پنل ادمین، موجودی، دعوت (رفرال) و عضویت اجباری هم داره.
- 🎛 **ربات پنل اینلاین** — پنل شیشه‌ای رنگی برای تنظیم همهٔ قابلیت‌ها، داخل هر چتی.
- ⚡ **سلف‌بات** — روی اکانت خود کاربر اجرا می‌شه و ده‌ها دستور فارسی داره: ساعت پروفایل، منشی، هوش مصنوعی، ضد حذف/ویرایش، تبچی، ویس‌ساز و خیلی بیشتر.

---

## 🧩 معماری

```mermaid
flowchart LR
    U([👤 کاربر]) -->|خرید و مدیریت| M[🛒 bot.py<br/>ربات فروش]
    U -->|پنل اینلاین| H[🎛 helper.py<br/>ربات پنل]
    M -->|اجرا و نگهبانی| S1[⚡ self.py<br/>کاربر ۱]
    M -->|اجرا و نگهبانی| S2[⚡ self.py<br/>کاربر ۲]
    M -->|اجرا و نگهبانی| S3[⚡ self.py<br/>کاربر N]
    H <-->|config_data.json| S1
    H <-->|config_data.json| S2
    S1 & S2 & S3 -->|Gemini API| AI[(🤖 هوش مصنوعی)]
    M & H & S1 & S2 & S3 --- V[(💾 Railway Volume<br/>/data)]
    ST[🚀 start.py<br/>Supervisor] -.->|ری‌استارت خودکار| M
    ST -.->|ری‌استارت خودکار| H
```

---

## 🚀 دیپلوی روی Railway

### ۱) آماده‌سازی

| چی لازمه؟ | از کجا؟ |
|---|---|
| `API_ID` و `API_HASH` | [my.telegram.org](https://my.telegram.org) ← API development tools |
| دو تا توکن ربات | [@BotFather](https://t.me/BotFather) ← یکی برای ربات فروش، یکی برای ربات پنل |
| آیدی عددی ادمین‌ها | [@userinfobot](https://t.me/userinfobot) |
| کلید Gemini (اختیاری) | [Google AI Studio](https://aistudio.google.com/apikey) |

> 💡 برای ربات پنل، توی BotFather حتماً **Inline Mode** رو فعال کن (`/setinline`).

### ۲) مراحل

1. پروژه رو روی **GitHub** آپلود کن (فایل `.gitignore` جلوی آپلود اطلاعات حساس رو می‌گیره).
2. توی Railway: **New Project → Deploy from GitHub repo** و ریپو رو انتخاب کن. چون `Dockerfile` و `railway.json` داخل پروژه هست، بیلد خودکار انجام می‌شه.
3. روی سرویس برو: **Settings → Volumes → New Volume** و **Mount Path** رو بذار روی:
   ```
   /data
   ```
   ⚠️ بدون Volume، با هر دیپلوی دیتابیس‌ها، سشن‌ها و تنظیمات پاک می‌شن!
4. توی تب **Variables** مقدارها رو وارد کن (جدول پایین).
5. **Deploy** رو بزن. توی لاگ‌ها باید ببینی:
   ```
   🚀 Nova Self starting — data dir: /data
   ▶️  starting manager (bot.py)
   ▶️  starting helper (helper.py)
   ```

> 🔒 تعداد **Replicas** باید همیشه `1` باشه؛ یه توکن ربات رو نمیشه همزمان از دو جا اجرا کرد.

### ۳) متغیرهای محیطی

| متغیر | اجباری | توضیح |
|---|:---:|---|
| `API_ID` | ✅ | آیدی عددی API تلگرام |
| `API_HASH` | ✅ | هش API تلگرام |
| `MANAGER_BOT_TOKEN` | ✅ | توکن ربات فروش/مدیریت |
| `HELPER_BOT_TOKEN` | ✅ | توکن ربات پنل اینلاین |
| `HELPER_BOT_USERNAME` | ✅ | یوزرنیم ربات پنل (با یا بدون `@`) |
| `ADMIN_IDS` | ✅ | آیدی عددی ادمین‌ها با کاما، مثل `123,456` |
| `DATA_DIR` | ➖ | مسیر Volume — پیش‌فرض `/data` (توی Dockerfile) |
| `GEMINI_API_KEY` | ➖ | کلید هوش مصنوعی؛ از پنل ادمین هم قابل تنظیمه |
| `GEMINI_MODEL` | ➖ | پیش‌فرض: `gemini-flash-lite-latest` |

---

## 🛡 چی برای Railway بهینه شد؟

- 🔐 **حذف کامل توکن و کلیدها از کد** — همه‌چیز از Environment Variables خونده می‌شه.
- 💾 **ذخیره‌سازی دائمی** — دیتابیس کاربران، سشن ربات‌ها، `config_data.json` و لاگ‌ها روی Volume می‌رن.
- 🔁 **Supervisor (`start.py`)** — هر دو ربات کنار هم اجرا می‌شن و اگه کرش کنن با backoff هوشمند دوباره بالا میان.
- 🐕 **نگهبان سلف‌ها** — بعد از هر دیپلوی یا ری‌استارت، سلف‌های فعال خودکار دوباره روشن می‌شن (و سشن خراب، حلقهٔ ری‌استارت نمی‌سازه).
- 🧹 **Dockerfile آماده** — شامل `procps` و `tini` برای مدیریت درست پردازش‌ها.
- 📝 **چرخش لاگ** — فایل لاگ سلف‌ها از ۱۰ مگابایت بزرگ‌تر نمی‌شه.

---

## ⚡ قابلیت‌های سلف

<details>
<summary><b>🕒 ساعت و پروفایل</b></summary>

| دستور | کاربرد |
|---|---|
| `ساعت روشن` / `ساعت خاموش` | ساعت زندهٔ پروفایل |
| `فونت ساعت [۱ تا ۱۰]` | تغییر فونت ساعت |
| `ساعت پرمیوم روشن` / `خاموش` | ساعت با ایموجی پرمیوم |
| `کپی پروفایل` | کپی پروفایل با ریپلای |

</details>

<details>
<summary><b>🤖 هوش مصنوعی و منشی</b></summary>

| دستور | کاربرد |
|---|---|
| `ai [پرسش]` / `هوش مصنوعی [پرسش]` / `هوشنگ [پرسش]` | پرسش از Gemini |
| `چت هوشمند روشن` / `خاموش` | پاسخ خودکار خصوصی وقتی آفلاینی |
| `منشی روشن` / `خاموش` | منشی خودکار |
| `متن منشی [متن]` | تنظیم متن منشی |
| `تایم منشی [ثانیه]` | فاصلهٔ پاسخ منشی |

</details>

<details>
<summary><b>🛡 امنیت و کنترل چت</b></summary>

| دستور | کاربرد |
|---|---|
| `ذخیره حذف روشن` / `ذخیره ویرایش روشن` | ضد حذف و ضد ویرایش پیام |
| `ذخیره تایم‌دار روشن` | ذخیرهٔ مدیای تایم‌دار |
| `قفل پیوی روشن` | قفل پیوی |
| `قفل عکس / ویدیو / ویس / گیف / استیکر / فایل / موزیک / آهنگ` | قفل انواع مدیا |
| `باز عکس / ویدیو / ...` | بازکردن قفل‌ها |
| `بلاک` / `انبلاک` | بلاک و آنبلاک با ریپلای |
| `سکوت` / `حذف سکوت` / `لیست سکوت` | مدیریت سکوت |
| `فیلتر کلمه [کلمه]` / `لیست فیلتر` | فیلتر کلمات |
| `عضویت اجباری روشن` / `تنظیم عضویت [@کانال]` | عضویت اجباری در پیوی |

</details>

<details>
<summary><b>✍️ متن و افکت</b></summary>

| دستور | کاربرد |
|---|---|
| `افکت متن روشن` / `خاموش` | افکت خودکار روی پیام‌ها |
| `نوع افکت [بولد، ایتالیک، زیرخط، خط‌خورده، نقل‌قول، اسپویلر، تدریجی، تایپ]` | انتخاب نوع افکت |
| `ترجمه` / `ترجمه به [زبان]` | ترجمه با ریپلای |
| `محاسبه [عبارت]` | ماشین‌حساب |
| `لوگو [اسم] [عدد طرح]` | ساخت لوگو با Ephoto360 |

</details>

<details>
<summary><b>🎵 مدیا و ویس</b></summary>

| دستور | کاربرد |
|---|---|
| `آهنگ [نام]` / `اهنگ [نام]` / `صوت [متن]` | جستجو و ارسال آهنگ |
| `ویس [متن]` / `ویس و متن [متن]` | تبدیل متن به ویس |
| `ساخت استیکر` / `تبدیل عکس به استیکر` / `تبدیل استیکر به عکس` | ابزار استیکر |
| `دانلود پرایوت [لینک]` | دانلود پست از چنل/گروه خصوصی |
| `اسکرین` | اسکرین از پیام |

</details>

<details>
<summary><b>👥 لیست‌ها، ریکشن و پاسخ خودکار</b></summary>

| دستور | کاربرد |
|---|---|
| `تنظیم دوست` / `تنظیم دشمن` | افزودن به لیست |
| `لیست دوست` / `لیست دشمن` / `حذف دوست` / `حذف دشمن` | مدیریت لیست‌ها |
| `ریکت روشن` / `ریکت [ایموجی]` / `لیست ریکت` | ریکشن خودکار |
| `افزودن پاسخ [سوال]:[پاسخ]` / `لیست پاسخ` | پاسخ خودکار |
| `سین خودکار روشن` | سین خودکار پیام‌ها |
| `انلاینی روشن` | حالت آنلاین دائمی |

</details>

<details>
<summary><b>📢 گروه، کانال و تبچی</b></summary>

| دستور | کاربرد |
|---|---|
| `ساخت گروه [نام]` / `ساخت کانال [نام]` | ساخت سریع |
| `تگ [۱ تا ۱۰۰]` | تگ اعضای گروه |
| `حذف [تعداد]` | پاک‌کردن پیام‌ها |
| `بنر [ثانیه]` / `لیست بنر` / `حذف بنر [شناسه]` | مدیریت بنر |
| `تبچی روشن` / `خاموش` | ارسال خودکار بنر |

</details>

<details>
<summary><b>🎲 سرگرمی و ابزار</b></summary>

`تاس` • `بسکتبال` • `فوتبال` • `بولینگ` • `دارت` • `خاطره` • `کارت` • `ثبت کارت` • `پینگ` • `ایدی` • `فضول` • `پنل` • `راهنما` • `ریبوت` • `ریست`

</details>

---

## 🗂 ساختار پروژه

```
.
├── start.py          # 🚀 Supervisor — نقطهٔ ورود Railway
├── bot.py            # 🛒 ربات فروش و مدیریت + نگهبان سلف‌ها
├── helper.py         # 🎛 ربات پنل اینلاین
├── self.py           # ⚡ سلف‌بات (برای هر کاربر یک پردازش)
├── config.py         # ⚙️ خواندن تنظیمات از Environment
├── nova_ai.py        # 🤖 اتصال به Gemini
├── nova_help.py      # 📚 فهرست دستورها
├── nova_commands.py  # ✅ اعتبارسنجی دستورها
├── nova_media.py     # 🖼 ساخت بنر
├── Dockerfile        # 🐳 ایمیج Railway
├── railway.json      # 🚂 تنظیمات دیپلوی
├── requirements.txt
└── .env.example      # 📋 نمونهٔ متغیرها
```

---

## 💻 اجرا روی سیستم خودت

```bash
git clone <your-repo-url> && cd <your-repo>
pip install -r requirements.txt
cp .env.example .env      # مقدارها رو پر کن
export $(grep -v '^#' .env | xargs)
python start.py
```

---

## ⚠️ نکات مهم

- 🔑 توکن‌ها و کلیدها رو **هرگز** توی ریپو کامیت نکن. اگه قبلاً داخل کد بودن، بعد از انتقال حتماً توی BotFather توکن‌ها رو `/revoke` کن و کلید Gemini رو عوض کن.
- 📜 استفادهٔ سلف‌بات خلاف قوانین تلگرام می‌تونه باشه و ریسک محدودشدن اکانت داره؛ مسئولیت استفاده با خودته.
- 📈 همهٔ سلف‌ها توی یک کانتینر اجرا می‌شن؛ با زیاد شدن کاربرها، رم/CPU سرویس رو توی Railway بالا ببر.

---

## 📞 ارتباط با ما

<div align="center">

[![Support](https://img.shields.io/badge/پشتیبانی-@Uye__R-26A5E4?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/Uye_R)
[![Channel](https://img.shields.io/badge/کانال-@sellfnova-7C5CFF?style=for-the-badge&logo=telegram&logoColor=white)](https://t.me/sellfnova)

</div>

</div>

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=gradient&customColorList=12,20,24&height=140&section=footer&animation=twinkling" alt="footer" width="100%"/>

**⭐ اگه پروژه به دردت خورد، یه ستاره بهش بده ⭐**

</div>
