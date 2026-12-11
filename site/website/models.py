"""نماذج الموقع: كل ما يراه الزائر يُعدَّل من لوحة الإدارة، لا شيء مكتوب في القوالب."""
from django.core.validators import RegexValidator
from django.db import models

PHONE_VALIDATOR = RegexValidator(
    regex=r"^[0-9+\-\s()]{6,20}$",
    message="أدخل رقم هاتف صحيحاً (أرقام ورموز + - ( ) فقط).",
)


class SiteSettings(models.Model):
    """صف واحد فقط يحمل هوية الموقع ونصوصه الأساسية."""

    site_name = models.CharField("اسم الموقع", max_length=80, default="اسم الموقع")
    tagline = models.CharField("الوصف المختصر", max_length=120, blank=True,
                               default="خدمات احترافية لعملك")
    hero_title = models.CharField("عنوان الواجهة", max_length=140,
                                  default="نقدّم لك خدمة تبدأ من فهم احتياجك")
    hero_subtitle = models.TextField("نص الواجهة", blank=True,
                                     default="اكتب هنا جملتين تشرحان ما تقدمه ولمن.")
    hero_cta = models.CharField("زر الواجهة", max_length=40, default="اطلب استشارة")

    about_heading = models.CharField("عنوان صفحة من نحن", max_length=140, default="من نحن")
    about_text = models.TextField("نص من نحن", default="اكتب هنا تعريفاً بنشاطك.")
    about_note = models.TextField("فقرة إضافية (اختياري)", blank=True)

    phone = models.CharField("الهاتف", max_length=20, blank=True, validators=[PHONE_VALIDATOR])
    whatsapp = models.CharField("واتساب", max_length=20, blank=True, validators=[PHONE_VALIDATOR])
    email = models.EmailField("البريد المعروض للزوار", blank=True)
    address = models.CharField("العنوان", max_length=200, blank=True)
    working_hours = models.CharField("مواعيد العمل", max_length=140, blank=True)
    footer_note = models.CharField("ملاحظة التذييل", max_length=200, blank=True)

    notify_email = models.EmailField(
        "بريد استقبال رسائل التواصل",
        blank=True,
        help_text="إن تركته فارغاً تُستخدم القيمة الموجودة في إعدادات المشروع.",
    )

    class Meta:
        verbose_name = "إعدادات الموقع"
        verbose_name_plural = "إعدادات الموقع"

    def __str__(self):
        return self.site_name or "إعدادات الموقع"

    def save(self, *args, **kwargs):
        self.pk = 1  # صف واحد دائماً
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        settings_row, _ = cls.objects.get_or_create(pk=1)
        return settings_row

    def delete(self, *args, **kwargs):
        return  # لا يُسمح بحذف الصف الوحيد


class Highlight(models.Model):
    """نقاط سريعة تظهر في الصفحة الرئيسية."""

    title = models.CharField("العنوان", max_length=80)
    text = models.CharField("النص", max_length=220)
    order = models.PositiveSmallIntegerField("الترتيب", default=0)
    is_active = models.BooleanField("ظاهر", default=True)

    class Meta:
        verbose_name = "ميزة في الرئيسية"
        verbose_name_plural = "مزايا الرئيسية"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class Service(models.Model):
    title = models.CharField("اسم الخدمة", max_length=100)
    summary = models.CharField("وصف مختصر", max_length=200,
                               help_text="سطر واحد يظهر في الصفحة الرئيسية.")
    description = models.TextField("الوصف التفصيلي", blank=True,
                                   help_text="يظهر في صفحة الخدمات.")
    order = models.PositiveSmallIntegerField("الترتيب", default=0)
    is_active = models.BooleanField("ظاهرة", default=True)

    class Meta:
        verbose_name = "خدمة"
        verbose_name_plural = "الخدمات"
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class ContactMessage(models.Model):
    name = models.CharField("الاسم", max_length=80)
    email = models.EmailField("البريد الإلكتروني")
    phone = models.CharField("الهاتف", max_length=20, blank=True, validators=[PHONE_VALIDATOR])
    subject = models.CharField("الموضوع", max_length=140, blank=True)
    message = models.TextField("الرسالة")
    created_at = models.DateTimeField("وقت الإرسال", auto_now_add=True)
    is_handled = models.BooleanField("تم الرد", default=False)
    ip_address = models.GenericIPAddressField("عنوان IP", null=True, blank=True)

    class Meta:
        verbose_name = "رسالة تواصل"
        verbose_name_plural = "رسائل التواصل"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.name} - {self.created_at:%Y-%m-%d %H:%M}"
