"""Reject malformed parameter commands silently, before edits or network calls."""
import re


def valid_command(text, is_reply=False):
    numeric = {'فونت ساعت': (1,10), 'تایم منشی': (1,10**12), 'حذف بنر': (1,10**12)}
    for prefix,(low,high) in numeric.items():
        if text == prefix or text.startswith(prefix+' '):
            value=text[len(prefix):].strip()
            return value.isdecimal() and low <= int(value) <= high
    for prefix in ('اسپم سریع', 'اسپم'):
        if text == prefix or text.startswith(prefix+' '):
            args = text[len(prefix):].strip().split(maxsplit=1)
            return len(args)==2 and args[0].isdecimal() and int(args[0])>0 and bool(args[1].strip())
    if text == 'افزودن پاسخ' or text.startswith('افزودن پاسخ '):
        pair=text[len('افزودن پاسخ'):].strip().split(':',1)
        return len(pair)==2 and all(x.strip() for x in pair)
    if text.startswith('ثبت کارت'):
        return re.fullmatch(r'ثبت کارت\s+[0-9۰-۹٠-٩]{16}\s+\S.*',text) is not None
    if text == 'نوع افکت' or text.startswith('نوع افکت '):
        return text[len('نوع افکت'):].strip() in ('بولد','ایتالیک','زیرخط','خط‌خورده','نقل‌قول','اسپویلر','تدریجی','تایپ')
    if text == 'حالت بنر' or text.startswith('حالت بنر '):
        return re.fullmatch(r'حالت بنر\s+[0-9۰-۹٠-٩]+\s+(کپی|فوروارد)',text) is not None
    if text == 'بنر' or text.startswith('بنر '):
        return is_reply and re.fullmatch(r'بنر\s+[0-9۰-۹٠-٩]+(?:\s+(کپی|فوروارد))?',text) is not None and int(text.split()[1])>0
    if text == 'فیلم به گیف' or text.startswith('فیلم به گیف '):
        arg=text[len('فیلم به گیف'):].strip()
        return is_reply and arg.isdecimal() and 1<=int(arg)<=10
    if text == 'حذف' or text.startswith('حذف '):
        if text=='حذف':return is_reply
        arg=text[len('حذف'):].strip()
        return arg.isdecimal() and int(arg)>0
    return True
