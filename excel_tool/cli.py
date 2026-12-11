#!/usr/bin/env python
"""استيراد فواتير المبيعات من ملف Excel إلى قاعدة SQLite وإخراج تقرير PDF.

الاستخدام:
    python cli.py validate sample_sales.xlsx
    python cli.py import   sample_sales.xlsx --db sales.db
    python cli.py report   --db sales.db --out report.pdf
    python cli.py summary  --db sales.db
"""
from __future__ import annotations

import argparse
import datetime as dt
import re
import sqlite3
import sys
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from openpyxl import load_workbook

REQUIRED_COLUMNS = ["التاريخ", "الصنف", "الكمية", "سعر الوحدة"]
OPTIONAL_COLUMNS = ["رقم الفاتورة", "العميل", "ملاحظات"]

DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d.%m.%Y")

SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_no       TEXT    NOT NULL DEFAULT '',
    customer         TEXT    NOT NULL DEFAULT 'غير محدد',
    product          TEXT    NOT NULL,
    sale_date        TEXT    NOT NULL,          -- YYYY-MM-DD
    quantity         INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    line_total_cents INTEGER NOT NULL,          -- محسوب: الكمية × السعر
    line_seq         INTEGER NOT NULL DEFAULT 1,  -- لتمييز سطرين متطابقين في نفس الفاتورة
    source_file      TEXT    NOT NULL,
    imported_at      TEXT    NOT NULL,
    UNIQUE (invoice_no, product, sale_date, quantity, unit_price_cents, line_seq)
);
CREATE INDEX IF NOT EXISTS idx_sales_date    ON sales (sale_date);
CREATE INDEX IF NOT EXISTS idx_sales_product ON sales (product);
"""


# --------------------------------------------------------------------------- #
#  نماذج البيانات
# --------------------------------------------------------------------------- #
@dataclass
class SaleRow:
    excel_row: int
    invoice_no: str
    customer: str
    product: str
    sale_date: str
    quantity: int
    unit_price_cents: int

    @property
    def line_total_cents(self) -> int:
        return self.quantity * self.unit_price_cents


@dataclass
class Issue:
    excel_row: int
    column: str
    message: str

    def __str__(self) -> str:
        return f"سطر {self.excel_row} | {self.column} | {self.message}"


class ImportAborted(Exception):
    """خطأ يمنع قراءة الملف بالكامل (مثل نقص عمود مطلوب)."""


# --------------------------------------------------------------------------- #
#  تحويل قيم الخلايا
# --------------------------------------------------------------------------- #
def parse_date(value) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        text = value.strip()
        for fmt in DATE_FORMATS:
            try:
                return dt.datetime.strptime(text, fmt).date()
            except ValueError:
                continue
    return None


def parse_quantity(value) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if float(value).is_integer() else None
    if isinstance(value, str):
        text = value.strip().replace(",", "").replace("٫", ".")
        if re.fullmatch(r"\d+", text):
            return int(text)
        if re.fullmatch(r"\d+\.0+", text):
            return int(float(text))
    return None


def parse_money_cents(value) -> int | None:
    """يحوّل أي قيمة إلى قروش (عدد صحيح) لتجنّب أخطاء الكسور العشرية."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        amount = Decimal(str(value))
    elif isinstance(value, str):
        text = value.strip().replace(",", "").replace("ج.م", "").replace("جنيه", "").strip()
        if not text:
            return None
        try:
            amount = Decimal(text)
        except InvalidOperation:
            return None
    else:
        return None
    if amount < 0:
        return None
    return int((amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)) * 100)


def clean_text(value, default: str = "") -> str:
    if value is None:
        return default
    text = str(value).strip()
    return text or default


# --------------------------------------------------------------------------- #
#  قراءة ملف Excel والتحقق منه
# --------------------------------------------------------------------------- #
def read_sheet(path: Path):
    if not path.exists():
        raise ImportAborted(f"الملف غير موجود: {path}")
    if path.suffix.lower() not in (".xlsx", ".xlsm"):
        raise ImportAborted("الملف يجب أن يكون بصيغة .xlsx (احفظه من Excel بصيغة xlsx).")
    workbook = load_workbook(path, data_only=True)
    sheet = workbook.active
    if sheet.max_row < 2:
        raise ImportAborted("الملف فارغ أو لا يحتوي على صفوف بيانات.")

    headers = {}
    for index, cell in enumerate(sheet[1], start=1):
        name = clean_text(cell.value)
        if name:
            headers[name] = index

    missing = [column for column in REQUIRED_COLUMNS if column not in headers]
    if missing:
        message = "أعمدة مطلوبة غير موجودة في الصف الأول: " + "، ".join(missing)
        if headers:
            message += "\nالأعمدة الموجودة: " + "، ".join(headers)
        raise ImportAborted(message)
    return sheet, headers


def validate_file(path: Path) -> tuple[list[SaleRow], list[Issue]]:
    sheet, headers = read_sheet(path)
    rows: list[SaleRow] = []
    issues: list[Issue] = []

    def cell(row, column):
        index = headers.get(column)
        return None if index is None else row[index - 1].value

    for number, row in enumerate(sheet.iter_rows(min_row=2), start=2):
        if all(clean_text(item.value) == "" for item in row):
            continue  # سطر فارغ تماماً

        row_issues: list[Issue] = []

        sale_date = parse_date(cell(row, "التاريخ"))
        if sale_date is None:
            row_issues.append(Issue(number, "التاريخ", "تاريخ غير صالح (استخدم 2026-01-31 أو 31/01/2026)"))

        product = clean_text(cell(row, "الصنف"))
        if not product:
            row_issues.append(Issue(number, "الصنف", "اسم الصنف مطلوب"))

        quantity = parse_quantity(cell(row, "الكمية"))
        if quantity is None:
            row_issues.append(Issue(number, "الكمية", "الكمية يجب أن تكون عدداً صحيحاً موجباً"))
        elif quantity <= 0:
            row_issues.append(Issue(number, "الكمية", "الكمية يجب أن تكون أكبر من صفر"))

        price_cents = parse_money_cents(cell(row, "سعر الوحدة"))
        if price_cents is None:
            row_issues.append(Issue(number, "سعر الوحدة", "سعر الوحدة يجب أن يكون رقماً غير سالب"))

        if row_issues:
            issues.extend(row_issues)
            continue

        rows.append(SaleRow(
            excel_row=number,
            invoice_no=clean_text(cell(row, "رقم الفاتورة")),
            customer=clean_text(cell(row, "العميل"), "غير محدد"),
            product=product,
            sale_date=sale_date.isoformat(),
            quantity=quantity,
            unit_price_cents=price_cents,
        ))
    return rows, issues


# --------------------------------------------------------------------------- #
#  قاعدة البيانات
# --------------------------------------------------------------------------- #
def connect(db_path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.executescript(SCHEMA)
    return connection


def import_rows(connection: sqlite3.Connection, rows: list[SaleRow], source: str) -> tuple[int, int]:
    inserted = duplicates = 0
    now = dt.datetime.now().isoformat(timespec="seconds")
    seen: dict[tuple, int] = {}
    for row in rows:
        # رقم تسلسلي لكل تكرار لنفس البند داخل نفس الملف، حتى تُحفظ السطور
        # المتطابقة فعلاً (نفس الصنف والكمية والسعر مرتين) ولا تُحذف كأنها مكررة.
        key = (row.invoice_no, row.product, row.sale_date,
               row.quantity, row.unit_price_cents)
        seen[key] = seen.get(key, 0) + 1
        cursor = connection.execute(
            """INSERT OR IGNORE INTO sales
               (invoice_no, customer, product, sale_date, quantity,
                unit_price_cents, line_total_cents, line_seq, source_file, imported_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (row.invoice_no, row.customer, row.product, row.sale_date,
             row.quantity, row.unit_price_cents, row.line_total_cents,
             seen[key], source, now),
        )
        if cursor.rowcount == 1:
            inserted += 1
        else:
            duplicates += 1
    connection.commit()
    return inserted, duplicates


def load_stats(db_path: Path) -> dict:
    """يقرأ كل الأرقام التي يحتاجها التقرير من قاعدة البيانات."""
    if not db_path.exists():
        raise ImportAborted(f"قاعدة البيانات غير موجودة: {db_path} — استورد ملفاً أولاً.")
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        total = connection.execute(
            """SELECT COUNT(*) AS lines, COALESCE(SUM(quantity), 0) AS quantity,
                      COALESCE(SUM(line_total_cents), 0) AS revenue,
                      MIN(sale_date) AS first_date, MAX(sale_date) AS last_date
               FROM sales"""
        ).fetchone()
        by_product = connection.execute(
            """SELECT product, COUNT(*) AS lines, SUM(quantity) AS quantity,
                      SUM(line_total_cents) AS revenue
               FROM sales GROUP BY product ORDER BY revenue DESC"""
        ).fetchall()
        by_month = connection.execute(
            """SELECT substr(sale_date, 1, 7) AS month, COUNT(*) AS lines,
                      SUM(quantity) AS quantity, SUM(line_total_cents) AS revenue
               FROM sales GROUP BY month ORDER BY month"""
        ).fetchall()
        by_customer = connection.execute(
            """SELECT customer, COUNT(*) AS lines, SUM(line_total_cents) AS revenue
               FROM sales GROUP BY customer ORDER BY revenue DESC LIMIT 5"""
        ).fetchall()
    finally:
        connection.close()

    return {
        "lines": total["lines"],
        "quantity": total["quantity"],
        "revenue": total["revenue"],
        "first_date": total["first_date"],
        "last_date": total["last_date"],
        "by_product": [dict(row) for row in by_product],
        "by_month": [dict(row) for row in by_month],
        "by_customer": [dict(row) for row in by_customer],
    }


# --------------------------------------------------------------------------- #
#  الأوامر
# --------------------------------------------------------------------------- #
def money(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def command_validate(args) -> int:
    path = Path(args.file)
    try:
        rows, issues = validate_file(path)
    except ImportAborted as exc:
        print(f"خطأ: {exc}")
        return 2

    print(f"الملف: {path}")
    print(f"صفوف صحيحة: {len(rows)}")
    print(f"صفوف بها أخطاء: {len({issue.excel_row for issue in issues})}")
    if issues:
        print("\nالأخطاء:")
        for issue in issues:
            print("  -", issue)
        print("\nلن تُستورد الصفوف التي بها أخطاء؛ صحّحها ثم أعد المحاولة.")
        return 1
    total = sum(row.line_total_cents for row in rows)
    print(f"إجمالي القيمة في الملف: {money(total)}")
    print("الملف سليم وجاهز للاستيراد.")
    return 0


def command_import(args) -> int:
    path = Path(args.file)
    db_path = Path(args.db)
    try:
        rows, issues = validate_file(path)
    except ImportAborted as exc:
        print(f"خطأ: {exc}")
        return 2

    if issues:
        print(f"تجاهل {len({issue.excel_row for issue in issues})} صفاً به أخطاء:")
        for issue in issues:
            print("  -", issue)
        if args.strict:
            print("\nلم يتم الاستيراد (وضع --strict).")
            return 1

    if not rows:
        print("لا توجد صفوف صالحة للاستيراد.")
        return 1

    connection = connect(db_path)
    try:
        inserted, duplicates = import_rows(connection, rows, source=path.name)
    finally:
        connection.close()

    print(f"\nتم الاستيراد إلى: {db_path}")
    print(f"  صفوف جديدة: {inserted}")
    print(f"  صفوف مكررة تم تجاهلها: {duplicates}")
    print(f"  صفوف غير صالحة: {len({issue.excel_row for issue in issues})}")
    print(f"  قيمة الصفوف الصالحة في الملف: {money(sum(row.line_total_cents for row in rows))}")
    return 0


def command_summary(args) -> int:
    try:
        stats = load_stats(Path(args.db))
    except ImportAborted as exc:
        print(f"خطأ: {exc}")
        return 2
    if not stats["lines"]:
        print("قاعدة البيانات فارغة.")
        return 1

    print(f"عدد البنود: {stats['lines']}")
    print(f"إجمالي الكميات: {stats['quantity']}")
    print(f"إجمالي المبيعات: {money(stats['revenue'])}")
    print(f"الفترة: {stats['first_date']} إلى {stats['last_date']}")
    print("\nحسب الصنف:")
    for row in stats["by_product"]:
        print(f"  {row['product']:<28} {row['quantity']:>6}  {money(row['revenue']):>12}")
    print("\nحسب الشهر:")
    for row in stats["by_month"]:
        print(f"  {row['month']}  {row['quantity']:>6}  {money(row['revenue']):>12}")
    return 0


def command_report(args) -> int:
    from pdf_report import build_report  # استيراد متأخر حتى لا يحتاج reportlab لأوامر القراءة

    db_path = Path(args.db)
    out_path = Path(args.out)
    try:
        stats = load_stats(db_path)
    except ImportAborted as exc:
        print(f"خطأ: {exc}")
        return 2
    if not stats["lines"]:
        print("قاعدة البيانات فارغة، لا يوجد ما يُلخَّص في تقرير.")
        return 1

    build_report(stats, out_path, title=args.title)
    size_kb = out_path.stat().st_size / 1024
    print(f"تم إنشاء التقرير: {out_path}  ({size_kb:.1f} كيلوبايت)")
    print(f"إجمالي المبيعات في التقرير: {money(stats['revenue'])}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="استيراد مبيعات من Excel إلى SQLite وإخراج تقرير PDF بالعربية.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="فحص الملف بدون استيراد")
    p_validate.add_argument("file", help="مسار ملف .xlsx")
    p_validate.set_defaults(func=command_validate)

    p_import = sub.add_parser("import", help="استيراد الصفوف الصالحة إلى SQLite")
    p_import.add_argument("file", help="مسار ملف .xlsx")
    p_import.add_argument("--db", default="sales.db", help="ملف قاعدة البيانات (افتراضي: sales.db)")
    p_import.add_argument("--strict", action="store_true",
                          help="لا تستورد شيئاً إذا وُجد أي صف به خطأ")
    p_import.set_defaults(func=command_import)

    p_report = sub.add_parser("report", help="إنشاء تقرير PDF من قاعدة البيانات")
    p_report.add_argument("--db", default="sales.db", help="ملف قاعدة البيانات (افتراضي: sales.db)")
    p_report.add_argument("--out", default="report.pdf", help="ملف PDF الناتج (افتراضي: report.pdf)")
    p_report.add_argument("--title", default="تقرير المبيعات", help="عنوان التقرير")
    p_report.set_defaults(func=command_report)

    p_summary = sub.add_parser("summary", help="طباعة ملخص سريع في الطرفية")
    p_summary.add_argument("--db", default="sales.db", help="ملف قاعدة البيانات (افتراضي: sales.db)")
    p_summary.set_defaults(func=command_summary)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
