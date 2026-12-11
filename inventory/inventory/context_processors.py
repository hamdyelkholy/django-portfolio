"""قيم مشتركة تُرسَل لكل القوالب (اسم المحل مثلاً)."""


def shop_settings(request):
    return {
        "SHOP_NAME": "محل البركة",
        "SHOP_PHONE": "0100 000 0000",
    }
