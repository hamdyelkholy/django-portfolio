#!/usr/bin/env python
"""فحص سريع لكل صفحات اللوحة على السيرفر الحقيقي (قراءة فقط، لا يغيّر البيانات).

الاستخدام:
    1) شغّل السيرفر في نافذة أخرى:  python manage.py runserver
    2) شغّل هذا الملف:              python scripts/smoke_test.py

المتغيرات الاختيارية: BASE_URL و SMOKE_USER و SMOKE_PASSWORD
"""
import http.cookiejar
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8000").rstrip("/")
USERNAME = os.environ.get("SMOKE_USER", "admin")
PASSWORD = os.environ.get("SMOKE_PASSWORD", "Admin@12345")

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))

failures = []


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """يمنع متابعة التحويل تلقائياً حتى نرى رمز 302 نفسه."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# نفس الجلسة لكن بدون متابعة التحويلات، حتى نرى 302 و 404 كما هي
no_redirect_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(jar), NoRedirect
)
# جلسة نظيفة تماماً لفحص الصفحات قبل تسجيل الدخول
anonymous_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), NoRedirect
)


def get(path, follow_redirects=True, anonymous=False):
    url = BASE + urllib.parse.quote(path, safe="/?=&%")
    if follow_redirects:
        client = opener
    elif anonymous:
        client = anonymous_opener
    else:
        client = no_redirect_opener
    try:
        with client.open(url, timeout=20) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def check(label, path, must_contain=None, expect=200):
    status, body = get(path, follow_redirects=expect != 302)
    ok = status == expect
    if ok and must_contain:
        ok = must_contain in body
    mark = "OK  " if ok else "FAIL"
    print(f"[{mark}] {status}  {label:<28} {path}")
    if not ok:
        failures.append((label, path, status, must_contain))
    return body


def main():
    print(f"Target: {BASE}\n")

    status, body = get("/", follow_redirects=False, anonymous=True)
    print(f"[{'OK  ' if status == 302 else 'FAIL'}] {status}  (بدون تسجيل دخول) إعادة توجيه /")
    if status != 302:
        failures.append(("anonymous redirect", "/", status, None))

    login_page = check("صفحة الدخول", "/login/", "تسجيل الدخول")
    match = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"', login_page)
    if not match:
        print("تعذّر العثور على رمز CSRF في صفحة الدخول.")
        return 1

    data = urllib.parse.urlencode({
        "csrfmiddlewaretoken": match.group(1),
        "username": USERNAME,
        "password": PASSWORD,
        "next": "/",
    }).encode()
    request = urllib.request.Request(BASE + "/login/", data=data,
                                     headers={"Referer": BASE + "/login/"})
    with opener.open(request, timeout=20) as response:
        logged_in = response.status == 200 and "الرئيسية" in response.read().decode("utf-8")
    print(f"[{'OK  ' if logged_in else 'FAIL'}] ---   تسجيل الدخول باسم {USERNAME}")
    if not logged_in:
        failures.append(("login", "/login/", None, None))
        return 1

    check("الرئيسية", "/", "الرئيسية")
    check("قائمة الأصناف", "/products/", "الأصناف")
    check("إضافة صنف", "/products/new/", "اسم الصنف")
    check("بحث في الأصناف", "/products/?q=أرز", "أرز")
    check("تعديل صنف", "/products/1/edit/", "حفظ")
    check("تأكيد حذف صنف", "/products/1/delete/", "حذف صنف")
    check("حركات المخزون", "/movements/", "حركات المخزون")
    check("حركة جديدة", "/movements/new/", "حركة مخزون جديدة")
    check("تصفية الحركات", "/movements/?kind=in", "إضافة")
    check("الفواتير", "/invoices/", "الفواتير")
    check("فاتورة جديدة", "/invoices/new/", "بنود الفاتورة")
    check("تصفية الفواتير", "/invoices/?status=paid", "مدفوعة")
    check("تفاصيل فاتورة", "/invoices/1/", "الإجمالي النهائي")
    check("لوحة إدارة دجانجو", "/admin/", "المخزون")

    status, _ = get("/invoices/999999/", follow_redirects=False)
    print(f"[{'OK  ' if status == 404 else 'FAIL'}] {status}  فاتورة غير موجودة (المتوقع 404)")
    if status != 404:
        failures.append(("missing invoice", "/invoices/999999/", status, 404))

    print()
    if failures:
        print(f"فشل {len(failures)} فحص:")
        for label, path, status, expected in failures:
            print(f"  - {label} ({path}) status={status} expected text={expected!r}")
        return 1
    print("كل الفحوص نجحت.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
