#!/usr/bin/env python
"""ينشئ ملفَي العيّنة: sample_sales.xlsx (بيانات سليمة) و sample_sales_with_errors.xlsx
(نفس البيانات مع 5 أسطر بها أخطاء متعمّدة لتجربة التحقق)."""
import datetime as dt
import random
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

HEADERS = ["التاريخ", "رقم الفاتورة", "العميل", "الصنف", "الكمية", "سعر الوحدة", "ملاحظات"]

PRODUCTS = [
    ("أرز مصري فاخر ١ كجم", 35),
    ("زيت عباد الشمس ١ لتر", 72),
    ("سكر أبيض ١ كجم", 32),
    ("شاي العروسة ٢٥٠ جم", 42),
    ("مكرونة إيطالية ٤٠٠ جم", 16),
    ("صلصة طماطم ٣٢٠ جم", 13),
    ("لبن كامل الدسم ١ لتر", 36),
    ("جبن رومي قديم ١ كجم", 285),
    ("مسحوق غسيل ٤ كجم", 180),
    ("صابون تواليت ١٢٠ جم", 10),
    ("بطاريات AA (باكيت ٤)", 25),
    ("مياه معدنية ١.٥ لتر", 6),
    ("بسكويت شاي ٤٠٠ جم", 28),
    ("عدس أصفر ١ كجم", 40),
]

CUSTOMERS = [
    "عمرو حسن", "منى عبد الرحمن", "سيد إبراهيم", "هدى مصطفى",
    "بقالة النور", "كافيتيريا الجامعة", "أسرة أبو زيد", "محمد الشريف",
]


def build_rows():
    rng = random.Random(20261211)
    rows = []
    start = dt.date(2026, 9, 1)
    invoice_no = 4100
    for offset in range(91):
        day = start + dt.timedelta(days=offset)
        if day.weekday() == 4:      # الجمعة إجازة
            continue
        for _ in range(rng.randint(1, 3)):
            invoice_no += 1
            customer = rng.choice(CUSTOMERS)
            for _ in range(rng.randint(1, 4)):
                name, price = rng.choice(PRODUCTS)
                quantity = rng.randint(1, 12)
                rows.append([day, f"INV-{invoice_no}", customer, name, quantity, price, ""])
    return rows


def write_workbook(path: Path, rows) -> None:
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "المبيعات"
    sheet.sheet_view.rightToLeft = True

    for column, header in enumerate(HEADERS, start=1):
        cell = sheet.cell(row=1, column=column, value=header)
        cell.font = Font(bold=True, color="FFFFFF", size=11)
        cell.fill = PatternFill("solid", fgColor="0F766E")
        cell.alignment = Alignment(horizontal="center", vertical="center")

    for number, row in enumerate(rows, start=2):
        for column, value in enumerate(row, start=1):
            cell = sheet.cell(row=number, column=column, value=value)
            if column == 1:
                cell.number_format = "yyyy-mm-dd"
            elif column == 6:
                cell.number_format = "#,##0.00"

    widths = [13, 14, 20, 26, 9, 12, 18]
    for index, width in enumerate(widths, start=1):
        sheet.column_dimensions[get_column_letter(index)].width = width
    sheet.freeze_panes = "A2"
    workbook.save(path)


def main():
    folder = Path(__file__).resolve().parent
    rows = build_rows()

    clean_path = folder / "sample_sales.xlsx"
    write_workbook(clean_path, rows)

    broken = [list(row) for row in rows]
    broken[3][0] = "31/02/2026"      # تاريخ غير موجود
    broken[17][4] = "-3"             # كمية سالبة
    broken[29][4] = "خمسة"           # كمية ليست رقماً
    broken[41][5] = ""               # سعر فارغ
    broken[55][3] = ""               # اسم صنف فارغ
    errors_path = folder / "sample_sales_with_errors.xlsx"
    write_workbook(errors_path, broken)

    total = sum(row[4] * row[5] for row in rows)
    print(f"تم إنشاء {clean_path.name}: {len(rows)} سطراً، الإجمالي {total:,.2f} ج.م")
    print(f"تم إنشاء {errors_path.name}: {len(broken)} سطراً (5 أسطر بها أخطاء)")


if __name__ == "__main__":
    main()
