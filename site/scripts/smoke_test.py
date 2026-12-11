#!/usr/bin/env python
"""فحص شامل للموقع على السيرفر الحقيقي: الصفحات الأربع ونموذج التواصل.

يشغّل طلبات HTTP فعلية، ويتأكد من قاعدة البيانات أن الرسالة حُفظت مرة واحدة،
ثم يحذف رسائل الاختبار التي أنشأها حتى لا يترك أثراً.

الاستخدام:
    1) python manage.py runserver
    2) python scripts/smoke_test.py
"""
import http.cookiejar
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "business_site.settings")
import django  # noqa: E402

django.setup()
from website.models import ContactMessage  # noqa: E402

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
failures = []


def get(path):
    try:
        with opener.open(BASE + urllib.parse.quote(path, safe="/?=&%"), timeout=20) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def csrf(html):
    match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', html)
    return match.group(1) if match else ""


def check(label, path, must_contain):
    status, body = get(path)
    ok = status == 200 and must_contain in body
    print(f"[{'OK  ' if ok else 'FAIL'}] {status}  {label:<22} {path}")
    if not ok:
        failures.append((label, path, status))
    return body


def post(path, data):
    request = urllib.request.Request(
        BASE + path,
        data=urllib.parse.urlencode(data).encode(),
        headers={"Referer": BASE + path},
    )
    with opener.open(request, timeout=20) as response:
        return response.status, response.read().decode("utf-8")


def main():
    print(f"Target: {BASE}\n")
    check("الرئيسية", "/", "الرئيسية")
    check("من نحن", "/about/", "من نحن")
    check("الخدمات", "/services/", "الخدمات")
    contact_html = check("تواصل معنا", "/contact/", "أرسل لنا رسالة")
    status, _ = get("/no-such-page/")
    print(f"[{'OK  ' if status == 404 else 'FAIL'}] {status}  صفحة غير موجودة (المتوقع 404)")
    if status != 404:
        failures.append(("404", "/no-such-page/", status))

    before = ContactMessage.objects.count()
    token = csrf(contact_html)
    data = {
        "csrfmiddlewaretoken": token,
        "name": "اختبار تلقائي",
        "email": "smoke@example.com",
        "phone": "01000000000",
        "subject": "فحص آلي",
        "message": "هذه رسالة أنشأها سكربت الفحص للتأكد من عمل النموذج.",
        "website_url": "",
    }
    status, body = post("/contact/", data)
    saved = ContactMessage.objects.count() - before
    ok = status == 200 and saved == 1 and "تم إرسال رسالتك" in body
    print(f"[{'OK  ' if ok else 'FAIL'}] {status}  إرسال رسالة صحيحة (حُفظ {saved} رسالة)")
    if not ok:
        failures.append(("contact post", "/contact/", status))

    before = ContactMessage.objects.count()
    spam = dict(data, website_url="http://spam.example", name="روبوت")
    status, body = post("/contact/", spam)
    saved = ContactMessage.objects.count() - before
    ok = status == 200 and saved == 0 and "تم إرسال رسالتك" in body
    print(f"[{'OK  ' if ok else 'FAIL'}] {status}  رسالة روبوت (حُفظ {saved} رسالة، المتوقع 0)")
    if not ok:
        failures.append(("honeypot", "/contact/", status))

    removed = ContactMessage.objects.filter(email="smoke@example.com").delete()[0]
    print(f"---   حُذفت {removed} رسالة اختبار من قاعدة البيانات")

    print()
    if failures:
        print(f"فشل {len(failures)} فحص: {failures}")
        return 1
    print("كل الفحوص نجحت.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
