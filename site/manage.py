#!/usr/bin/env python
"""أداة سطر الأوامر الخاصة بدجانجو لهذا الموقع."""
import os
import sys


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "business_site.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "تعذّر استيراد Django. فعّل البيئة الافتراضية ثم: pip install -r requirements.txt"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
