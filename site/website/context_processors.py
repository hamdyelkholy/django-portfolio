"""يجعل إعدادات الموقع متاحة في كل القوالب باسم site."""
from .models import SiteSettings


def site_context(request):
    return {"site": SiteSettings.load()}
