#!/usr/bin/env python
"""أداة سطر الأوامر الخاصة بدجانجو لهذا المشروع."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "shop_admin.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "تعذّر استيراد Django. تأكد من تفعيل البيئة الافتراضية "
            "وتشغيل: pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
