"""شاشات الموقع الأربع."""
import logging

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from .forms import ContactForm
from .models import Highlight, Service, SiteSettings

logger = logging.getLogger(__name__)


def _client_ip(request):
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


@require_GET
def home(request):
    context = {
        "highlights": Highlight.objects.filter(is_active=True)[:3],
        "services": Service.objects.filter(is_active=True)[:3],
    }
    return render(request, "website/home.html", context)


@require_GET
def about(request):
    return render(request, "website/about.html",
                  {"services_count": Service.objects.filter(is_active=True).count()})


@require_GET
def services(request):
    return render(request, "website/services.html",
                  {"services": Service.objects.filter(is_active=True)})


def _notify(message_obj):
    """إشعار بالبريد. فشل البريد لا يُفشل إرسال الرسالة."""
    site = SiteSettings.load()
    recipient = site.notify_email or getattr(settings, "CONTACT_NOTIFY_EMAIL", "")
    if not recipient:
        logger.info("لا يوجد بريد إشعار مضبوط، تم حفظ الرسالة في قاعدة البيانات فقط.")
        return False
    body = (
        "رسالة جديدة من نموذج التواصل\n\n"
        f"الاسم: {message_obj.name}\n"
        f"البريد: {message_obj.email}\n"
        f"الهاتف: {message_obj.phone or 'غير مذكور'}\n"
        f"الموضوع: {message_obj.subject or 'بدون موضوع'}\n"
        f"الوقت: {message_obj.created_at:%Y-%m-%d %H:%M}\n\n"
        f"{message_obj.message}\n"
    )
    try:
        send_mail(
            subject=f"رسالة جديدة من {message_obj.name}",
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[recipient],
            fail_silently=False,
        )
        return True
    except Exception:  # noqa: BLE001 - لا نريد إظهار خطأ SMTP للزائر
        logger.exception("تعذّر إرسال إشعار البريد للرسالة رقم %s", message_obj.pk)
        return False


@require_http_methods(["GET", "POST"])
def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_spam():
            # روبوت: نفس رسالة النجاح دون حفظ أي شيء
            logger.warning("تم تجاهل رسالة آلية (honeypot) من %s", _client_ip(request))
            messages.success(request, "تم إرسال رسالتك، وسنتواصل معك قريباً.")
            return redirect("contact")
        if form.is_valid():
            message_obj = form.save(commit=False)
            message_obj.ip_address = _client_ip(request)
            message_obj.save()
            _notify(message_obj)
            messages.success(request, "تم إرسال رسالتك، وسنتواصل معك قريباً.")
            return redirect("contact")
        messages.error(request, "راجع الحقول المظللة بالأحمر ثم أعد الإرسال.")
    else:
        form = ContactForm()
    return render(request, "website/contact.html", {"form": form})
