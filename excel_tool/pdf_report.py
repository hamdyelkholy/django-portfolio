"""بناء تقرير PDF عربي (من اليمين إلى اليسار) من إحصاءات قاعدة البيانات.

reportlab لا يدعم العربية جاهزاً، لذلك نمرّر النص عبر مرحلتين:
  1) arabic_reshaper يصل الحروف ببعضها
  2) python-bidi يعيد ترتيب النص بصرياً من اليمين إلى اليسار
ثم نرسمه بخط DejaVu Sans المرفق مع المشروع.

سبب اختيار DejaVu Sans: خطوط عربية كثيرة (مثل Noto Sans Arabic) لا تحتوي على
الأقواس ولا الحروف اللاتينية، فتظهر الأقواس في أسماء الأصناف وكأنها محذوفة.
DejaVu Sans يغطي العربية واللاتينية والأرقام ورموز الترقيم في ملف واحد.
"""
from __future__ import annotations

import datetime as dt
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

FONT_DIR = Path(__file__).resolve().parent / "assets" / "fonts"
FONT_REGULAR = FONT_DIR / "DejaVuSans.ttf"
FONT_BOLD = FONT_DIR / "DejaVuSans-Bold.ttf"

PRIMARY = colors.HexColor("#0f766e")
INK = colors.HexColor("#1f2933")
MUTED = colors.HexColor("#6b7280")
BORDER = colors.HexColor("#e2e6ea")
ZEBRA = colors.HexColor("#f7f9fa")

_fonts_ready = False


def register_fonts() -> None:
    global _fonts_ready
    if _fonts_ready:
        return
    if not FONT_REGULAR.exists() or not FONT_BOLD.exists():
        raise FileNotFoundError(
            "ملفات الخط غير موجودة في assets/fonts/. "
            "نزّل DejaVuSans.ttf و DejaVuSans-Bold.ttf ثم أعد المحاولة."
        )
    pdfmetrics.registerFont(TTFont("Arabic", str(FONT_REGULAR)))
    pdfmetrics.registerFont(TTFont("Arabic-Bold", str(FONT_BOLD)))
    pdfmetrics.registerFontFamily("Arabic", normal="Arabic", bold="Arabic-Bold",
                                  italic="Arabic", boldItalic="Arabic-Bold")
    _fonts_ready = True


def ar(text) -> str:
    """يحوّل نصاً عربياً إلى الشكل الذي يفهمه reportlab."""
    if text is None:
        return ""
    value = str(text)
    if not value:
        return ""
    return get_display(arabic_reshaper.reshape(value))


def money(cents: int) -> str:
    return f"{cents / 100:,.2f}"


def style(name: str, size: int, bold: bool = False, align=TA_RIGHT,
          color=INK, leading: float | None = None, space: float = 0) -> ParagraphStyle:
    return ParagraphStyle(
        name,
        fontName="Arabic-Bold" if bold else "Arabic",
        fontSize=size,
        leading=leading or size * 1.6,
        alignment=align,
        textColor=color,
        spaceAfter=space,
    )


def build_report(stats: dict, out_path: Path, title: str = "تقرير المبيعات") -> Path:
    register_fonts()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    title_style = style("title", 20, bold=True, space=2)
    subtitle_style = style("subtitle", 10, color=MUTED)
    section_style = style("section", 13, bold=True, space=6)
    cell_style = style("cell", 9, leading=13)
    head_style = style("head", 9, bold=True, align=TA_CENTER, color=colors.white)
    number_style = style("number", 9, align=TA_CENTER, leading=13)
    stat_value = style("statv", 15, bold=True, align=TA_CENTER, color=PRIMARY)
    stat_label = style("statl", 8, align=TA_CENTER, color=MUTED)

    story = []

    # ---------------- الترويسة ----------------
    generated = dt.datetime.now().strftime("%Y-%m-%d")
    period = ""
    if stats["first_date"] and stats["last_date"]:
        period = f"من {stats['first_date']} إلى {stats['last_date']}"

    header = Table(
        [[Paragraph(ar(title), title_style),
          Paragraph(ar("تاريخ الإصدار: " + generated), subtitle_style)],
         [Paragraph(ar(period), subtitle_style),
          Paragraph(ar("عدد البنود: " + str(stats["lines"])), subtitle_style)]],
        colWidths=[10.5 * cm, 6.5 * cm],
    )
    header.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 0),
        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
        ("LINEBELOW", (0, -1), (-1, -1), 1.2, PRIMARY),
    ]))
    story.append(header)
    story.append(Spacer(1, 0.5 * cm))

    # ---------------- أرقام رئيسية ----------------
    average = stats["revenue"] // stats["lines"] if stats["lines"] else 0
    stat_cells = [
        ("إجمالي المبيعات (ج.م)", money(stats["revenue"])),
        ("إجمالي الكميات", f"{stats['quantity']:,}"),
        ("عدد البنود", f"{stats['lines']:,}"),
        ("متوسط البند (ج.م)", money(average)),
    ]
    stat_table = Table(
        [[Paragraph(ar(label), stat_label) for label, _ in stat_cells],
         [Paragraph(ar(value), stat_value) for _, value in stat_cells]],
        colWidths=[4.25 * cm] * 4,
    )
    stat_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f4f9f8")),
        ("BOX", (0, 0), (-1, -1), 0.8, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.8, colors.white),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, 0), 8),
        ("BOTTOMPADDING", (0, 1), (-1, 1), 8),
    ]))
    story.append(stat_table)
    story.append(Spacer(1, 0.7 * cm))

    def make_table(header_cells, body_rows, widths, numeric_from=1):
        """جدول من اليمين إلى اليسار: نعكس ترتيب الأعمدة حتى يظهر الأول يميناً."""
        data = [[Paragraph(cell, head_style) for cell in reversed(header_cells)]]
        for row in body_rows:
            data.append([
                Paragraph(cell, number_style if index < numeric_from else cell_style)
                for index, cell in enumerate(reversed(row))
            ])
        result = Table(data, colWidths=list(reversed(widths)), repeatRows=1)
        commands = [
            ("BACKGROUND", (0, 0), (-1, 0), PRIMARY),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.5, BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        for index in range(2, len(data), 2):
            commands.append(("BACKGROUND", (0, index), (-1, index), ZEBRA))
        result.setStyle(TableStyle(commands))
        return result

    # ---------------- حسب الصنف ----------------
    story.append(Paragraph(ar("المبيعات حسب الصنف"), section_style))
    product_rows = []
    for row in stats["by_product"]:
        share = (row["revenue"] / stats["revenue"] * 100) if stats["revenue"] else 0
        product_rows.append([
            ar(row["product"]),
            ar(f"{row['lines']:,}"),
            ar(f"{row['quantity']:,}"),
            ar(money(row["revenue"])),
            ar(f"{share:.1f}%"),
        ])
    product_rows.append([
        ar("الإجمالي"),
        ar(f"{stats['lines']:,}"),
        ar(f"{stats['quantity']:,}"),
        ar(money(stats["revenue"])),
        ar("100.0%"),
    ])
    product_table = make_table(
        [ar("الصنف"), ar("عدد البنود"), ar("الكمية"), ar("الإجمالي (ج.م)"), ar("النسبة")],
        product_rows,
        widths=[5.6 * cm, 2.6 * cm, 2.4 * cm, 3.2 * cm, 2.2 * cm],
        numeric_from=4,
    )
    product_table.setStyle(TableStyle([
        ("BACKGROUND", (0, len(product_rows)), (-1, len(product_rows)),
         colors.HexColor("#e6f4f2")),
    ]))
    story.append(product_table)
    story.append(Spacer(1, 0.7 * cm))

    # ---------------- حسب الشهر ----------------
    month_rows = [[ar(row["month"]), ar(f"{row['lines']:,}"),
                   ar(f"{row['quantity']:,}"), ar(money(row["revenue"]))]
                  for row in stats["by_month"]]
    story.append(KeepTogether([Paragraph(ar("المبيعات حسب الشهر"), section_style), make_table(
        [ar("الشهر"), ar("عدد البنود"), ar("الكمية"), ar("الإجمالي (ج.م)")],
        month_rows,
        widths=[4.4 * cm, 3.4 * cm, 3.2 * cm, 5.0 * cm],
        numeric_from=3,
    )]))
    story.append(Spacer(1, 0.7 * cm))

    # ---------------- أفضل العملاء ----------------
    if stats["by_customer"]:
        customer_rows = [[ar(row["customer"]), ar(f"{row['lines']:,}"), ar(money(row["revenue"]))]
                         for row in stats["by_customer"]]
        story.append(KeepTogether([
            Paragraph(ar("أعلى العملاء قيمةً"), section_style),
            make_table(
                [ar("العميل"), ar("عدد البنود"), ar("الإجمالي (ج.م)")],
                customer_rows,
                widths=[8.0 * cm, 3.4 * cm, 4.6 * cm],
                numeric_from=2,
            ),
        ]))

    story.append(Spacer(1, 0.8 * cm))
    story.append(Paragraph(
        ar("الأرقام محسوبة من قاعدة البيانات: الإجمالي = مجموع (الكمية × سعر الوحدة) لكل بند."),
        style("note", 8, color=MUTED),
    ))

    doc = SimpleDocTemplate(
        str(out_path), pagesize=A4,
        rightMargin=2 * cm, leftMargin=2 * cm,
        topMargin=1.8 * cm, bottomMargin=1.8 * cm,
        title=str(title), author="excel_tool",
    )

    def decorate(canvas, document):
        canvas.saveState()
        canvas.setFont("Arabic", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(2 * cm, 1.1 * cm, ar("تقرير مبيعات — excel_tool"))
        canvas.drawRightString(A4[0] - 2 * cm, 1.1 * cm, str(document.page))
        canvas.restoreState()

    doc.build(story, onFirstPage=decorate, onLaterPages=decorate)
    return out_path
