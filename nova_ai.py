"""Gemini assistant using the existing admin AI settings."""
import os
import sqlite3
from pathlib import Path
import aiohttp
import config

ROOT = Path(__file__).resolve().parent


class AssistantError(RuntimeError):
    pass


def ai_settings(default_key, default_model):
    key = os.getenv('GEMINI_API_KEY', default_key)
    model = os.getenv('GEMINI_MODEL', default_model)
    dbfile = ROOT / 'database_users' / f'user_{config.ADMIN_IDS[0]}.db'
    rows = {}
    if dbfile.exists():
        try:
            with sqlite3.connect(dbfile.as_uri() + '?mode=ro', uri=True) as db:
                rows = dict(db.execute("SELECT key,value FROM settings WHERE key IN ('gemini_api_key','gemini_model')"))
        except sqlite3.Error:
            pass
    key = os.getenv('GEMINI_API_KEY') or rows.get('gemini_api_key') or key
    model = os.getenv('GEMINI_MODEL') or rows.get('gemini_model') or model
    return str(key or '').strip(), str(model or '').strip().removeprefix('models/')


async def _available_model(session, headers):
    models = []
    token = None
    for _ in range(5):
        params = {'pageSize': 100}
        if token:
            params['pageToken'] = token
        async with session.get('https://generativelanguage.googleapis.com/v1beta/models', headers=headers, params=params) as response:
            if response.status != 200:
                return None
            data = await response.json()
        models.extend(m['name'].removeprefix('models/') for m in data.get('models', [])
                      if 'generateContent' in m.get('supportedGenerationMethods', [])
                      and 'flash' in m.get('name', '').lower()
                      and not any(x in m.get('name', '').lower() for x in ('image', 'tts', 'live', 'native-audio')))
        token = data.get('nextPageToken')
        if not token:
            break
    # Prefer listed general-purpose stable Flash models; never guess an endpoint.
    stable = [m for m in models if not any(x in m for x in ('preview', 'experimental', 'exp-'))]
    ranked = sorted(stable or models, reverse=True)
    return next((m for m in ranked if 'lite' in m), ranked[0] if ranked else None)


def _error(status):
    if status in (401, 403):
        return 'کلید Gemini نامعتبر است یا دسترسی ندارد؛ کلید را در مدیریت هوش مصنوعی ربات تنظیم کن.'
    if status == 400:
        return 'کلید یا تنظیمات درخواست Gemini معتبر نیست؛ تنظیمات هوش مصنوعی را بررسی کن.'
    if status == 429:
        return 'سهمیه یا محدودیت درخواست Gemini پر شده؛ سهمیهٔ کلید را بررسی کن.'
    if status == 404:
        return 'مدل انتخاب‌شده در دسترس نیست؛ مدل را در مدیریت هوش مصنوعی تغییر بده.'
    return f'سرویس هوش مصنوعی پاسخ نداد (HTTP {status}).'


async def assistant_answer(text, history, default_key, default_model):
    key, model = ai_settings(default_key, default_model)
    if not key:
        raise AssistantError('کلید هوش مصنوعی تنظیم نشده است؛ در پنل مدیریت هوش مصنوعی واردش کن.')
    headers = {'x-goog-api-key': key}
    payload = {
        'systemInstruction': {'parts': [{'text': 'تو منشی هوشمند این حساب تلگرام هستی. کوتاه، مؤدب و طبیعی به زبان مخاطب پاسخ بده. خودت را صاحب حساب معرفی نکن. اگر لازم شد بگو دستیار حساب هستی. قول، رزرو، پرداخت یا اطلاعات شخصی صاحب حساب را از خودت نساز. فقط به پیام گفتگو پاسخ بده.'}]},
        'contents': history[-12:] + [{'role': 'user', 'parts': [{'text': text[:6000]}]}],
        'generationConfig': {'maxOutputTokens': 1400},
    }
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=45, connect=15)) as session:
            for attempt in range(2):
                async with session.post(f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent', headers=headers, json=payload) as response:
                    status = response.status
                    if status == 200:
                        data = await response.json()
                        break
                if status == 404 and attempt == 0:
                    replacement = await _available_model(session, headers)
                    if replacement:
                        model = replacement
                        continue
                raise AssistantError(_error(status))
    except (aiohttp.ClientError, TimeoutError) as exc:
        raise AssistantError('اتصال سرور به Gemini برقرار نشد؛ دسترسی شبکهٔ سرور به سرویس گوگل را بررسی کن.') from exc
    candidates = data.get('candidates') or []
    if not candidates:
        raise AssistantError('سرویس برای این پیام پاسخی تولید نکرد.')
    parts = candidates[0].get('content', {}).get('parts', [])
    answer = '\n'.join(p.get('text', '') for p in parts if not p.get('thought')).strip()
    if not answer:
        raise AssistantError('پاسخ سرویس خالی بود؛ مدل انتخابی را در مدیریت هوش مصنوعی بررسی کن.')
    return answer[:3500]
