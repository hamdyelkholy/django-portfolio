"""فلتر لعرض المبالغ بنفس الشكل في كل الصفحات: 1,234.50"""
from decimal import Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value, decimals=2):
    """يُنسّق رقماً كعملة: فاصلة للآلاف ونقطة للكسور.

    نستخدم فلتراً خاصاً بدل تنسيق دجانجو التلقائي، لأن إعداد اللغة العربية
    يستبدل النقطة بفاصلة عشرية، وهو غير مألوف في الفواتير المصرية.
    """
    if value in (None, ""):
        return "0.00"
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return value
    decimals = int(decimals)
    return f"{amount:,.{decimals}f}"
