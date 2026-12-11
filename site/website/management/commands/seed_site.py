"""يملأ الموقع بمحتوى تجريبي عربي ويُنشئ مستخدم إدارة.

الاستخدام:
    python manage.py seed_site
    python manage.py seed_site --password "كلمة-مرور-قوية"
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from website.models import ContactMessage, Highlight, Service, SiteSettings

User = get_user_model()

HIGHLIGHTS = [
    ("خبرة عملية", "نعمل مع شركات صغيرة ومتوسطة، ونعرف أن الوقت والوضوح أهم من المصطلحات."),
    ("تسليم مكتوب", "كل مشروع ينتهي بتقرير مكتوب تشرح الأرقام والخطوات التي أوصلتنا إليها."),
    ("متابعة بعد التسليم", "أسبوعان من الأسئلة والمراجعات مجاناً بعد تسليم أي مشروع."),
]

SERVICES = [
    ("دراسات الجدوى الاقتصادية",
     "دراسة مكتوبة تحدد التكاليف المتوقعة والإيرادات ونقطة التعادل قبل أن تبدأ.",
     "نبدأ بجمع أرقامك الحقيقية: أسعار الموردين، الإيجار، الأجور، وحجم المبيعات المتوقع. "
     "ثم نبني نموذجاً مالياً بسيطاً يوضح التكاليف الثابتة والمتغيرة، والإيراد المتوقع شهرياً، "
     "ونقطة التعادل، وأسوأ سيناريو. التسليم ملف PDF من 12 إلى 20 صفحة مع ملف Excel "
     "تستطيع تعديل أرقامه بنفسك لاحقاً."),
    ("تحليل البيانات ولوحات المؤشرات",
     "تحويل ملفات المبيعات المبعثرة إلى لوحة واحدة تظهر لك ما يحدث فعلاً.",
     "ننظّف بياناتك من التكرار والأخطاء، ثم نبني لوحة مؤشرات تعرض المبيعات حسب الشهر والصنف "
     "والعميل، وأفضل وأضعف الأصناف، ومعدل النمو. تعمل على Excel أو Power BI حسب ما تستخدمه، "
     "مع جلسة تدريب قصيرة لشرح طريقة القراءة والتحديث."),
    ("تدريب فرق العمل على Excel و SQL",
     "تدريب عملي على بيانات فريقك أنت، لا على أمثلة عامة.",
     "ست جلسات تدريبية (ساعتان لكل جلسة) على بيانات شركتك الفعلية: المعادلات، الجداول المحورية، "
     "تنظيف البيانات، وأساسيات SQL للتقارير. يحصل كل مشارك على ملف تمارين ومرجع مختصر، "
     "وتحصل الإدارة على تقرير بمستوى الفريق قبل التدريب وبعده."),
]

MESSAGES = [
    ("محمود عبد العال", "mahmoud@example.com", "01234567890",
     "استفسار عن دراسة جدوى",
     "السلام عليكم، عندي مشروع صغير لتوزيع المواد الغذائية وأحتاج دراسة جدوى قبل أن أستأجر المخزن. "
     "هل يمكن أن نبدأ الأسبوع القادم؟"),
    ("سارة فتحي", "sara@example.com", "",
     "تدريب فريق المبيعات",
     "نحتاج تدريب فريق من خمسة أشخاص على تحليل بيانات المبيعات في Excel. "
     "ما المدة المتوقعة والتكلفة؟"),
]


class Command(BaseCommand):
    help = "يملأ الموقع بمحتوى تجريبي عربي ويُنشئ مستخدم إدارة"

    def add_arguments(self, parser):
        parser.add_argument("--password", default="Admin@12345",
                            help="كلمة مرور مستخدم الإدارة")

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]

        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"first_name": "مدير", "last_name": "الموقع",
                      "email": "admin@example.com", "is_staff": True, "is_superuser": True},
        )
        admin.set_password(password)
        admin.is_staff = True
        admin.is_superuser = True
        admin.save()
        self.stdout.write(
            ("تم إنشاء مستخدم admin" if created else "تم تحديث مستخدم admin")
            + f" بكلمة مرور: {password}"
        )

        site = SiteSettings.load()
        site.site_name = "مكتب أفق للاستشارات"
        site.tagline = "استشارات ودراسات للشركات الصغيرة"
        site.hero_title = "قرارات مبنية على أرقام، لا على التخمين"
        site.hero_subtitle = (
            "نساعد الشركات الصغيرة والمتوسطة على فهم أرقامها: دراسات جدوى مكتوبة، "
            "تحليل بيانات المبيعات، وتدريب لفريق العمل على الأدوات التي يستخدمها فعلاً."
        )
        site.hero_cta = "اطلب استشارة"
        site.about_heading = "من نحن"
        site.about_text = (
            "مكتب أفق للاستشارات مكتب مصري صغير يعمل مع أصحاب المشاريع الذين يريدون رؤية "
            "أرقامهم بوضوح قبل أن يتخذوا قراراً: التوسع، أو تغيير النشاط، أو توظيف فريق جديد.\n\n"
            "لا نبيع تقارير جاهزة. نبدأ بجلسة نفهم فيها نشاطك، ثم نجمع أرقامك الحقيقية، "
            "ثم نسلّمك دراسة أو لوحة مؤشرات تشرح نفسها بنفسها، ونبقى متاحين للأسئلة بعد التسليم."
        )
        site.about_note = (
            "نعمل عن بُعد مع عملاء في القاهرة والإسكندرية والمنصورة، "
            "ونستقبل جلسات مباشرة عند الحاجة."
        )
        site.phone = "01001234567"
        site.whatsapp = "01001234567"
        site.email = "info@ofoq.example"
        site.address = "القاهرة، مصر"
        site.working_hours = "السبت - الخميس، 9 صباحاً - 6 مساءً"
        site.footer_note = "الأسعار والمدد تُحدَّد بعد جلسة تعريفية قصيرة مع كل عميل."
        site.notify_email = "owner@ofoq.example"
        site.save()

        Highlight.objects.all().delete()
        for index, (title, text) in enumerate(HIGHLIGHTS, start=1):
            Highlight.objects.create(title=title, text=text, order=index)

        Service.objects.all().delete()
        for index, (title, summary, description) in enumerate(SERVICES, start=1):
            Service.objects.create(title=title, summary=summary,
                                   description=description, order=index)

        ContactMessage.objects.all().delete()
        for name, email, phone, subject, message in MESSAGES:
            ContactMessage.objects.create(name=name, email=email, phone=phone,
                                          subject=subject, message=message)

        self.stdout.write(self.style.SUCCESS(
            f"تمت التهيئة: إعدادات الموقع، {Highlight.objects.count()} ميزة، "
            f"{Service.objects.count()} خدمة، {ContactMessage.objects.count()} رسالة تجريبية."
        ))
