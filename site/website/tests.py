"""اختبارات الموقع: الصفحات الأربع، نموذج التواصل، والفخ ضد الروبوتات."""
from unittest import mock

from django.contrib.auth import get_user_model
from django.core import mail
from django.test import TestCase
from django.urls import reverse

from .models import ContactMessage, Highlight, Service, SiteSettings

User = get_user_model()


class PageTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.load()
        self.site.site_name = "مكتب اختبار"
        self.site.hero_title = "عنوان تجريبي للواجهة"
        self.site.about_heading = "من نحن تجريبياً"
        self.site.about_text = "نص التعريف التجريبي للمكتب."
        self.site.phone = "0100 000 0000"
        self.site.email = "test@example.com"
        self.site.save()
        self.service = Service.objects.create(
            title="خدمة تجريبية", summary="وصف مختصر للخدمة",
            description="تفاصيل الخدمة التجريبية.", order=1,
        )
        Highlight.objects.create(title="ميزة", text="نص الميزة", order=1)

    def test_all_four_pages_return_200(self):
        for name in ["home", "about", "services", "contact"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_home_shows_content_from_database(self):
        response = self.client.get(reverse("home"))
        self.assertContains(response, "عنوان تجريبي للواجهة")
        self.assertContains(response, "مكتب اختبار")
        self.assertContains(response, "خدمة تجريبية")
        self.assertContains(response, "نص الميزة")

    def test_about_page_uses_about_text(self):
        response = self.client.get(reverse("about"))
        self.assertContains(response, "من نحن تجريبياً")
        self.assertContains(response, "نص التعريف التجريبي للمكتب.")

    def test_services_page_lists_active_only(self):
        Service.objects.create(title="خدمة موقوفة", summary="لا تظهر", order=2,
                               is_active=False)
        response = self.client.get(reverse("services"))
        self.assertContains(response, "خدمة تجريبية")
        self.assertNotContains(response, "خدمة موقوفة")

    def test_editing_settings_changes_the_page(self):
        self.site.hero_title = "عنوان جديد بعد التعديل"
        self.site.save()
        response = self.client.get(reverse("home"))
        self.assertContains(response, "عنوان جديد بعد التعديل")

    def test_settings_are_a_single_row(self):
        self.site.site_name = "اسم آخر"
        self.site.save()
        SiteSettings.load().save()
        self.assertEqual(SiteSettings.objects.count(), 1)
        self.assertEqual(SiteSettings.load().pk, 1)


class ContactFormTests(TestCase):
    def setUp(self):
        self.site = SiteSettings.load()
        self.site.notify_email = "owner@example.com"
        self.site.save()
        self.valid_data = {
            "name": "أحمد محمد",
            "email": "ahmed@example.com",
            "phone": "01001234567",
            "subject": "استفسار",
            "message": "أريد معرفة تفاصيل الخدمة والسعر المتوقع.",
            "website_url": "",
        }

    def test_contact_page_shows_form(self):
        response = self.client.get(reverse("contact"))
        self.assertContains(response, "أرسل لنا رسالة")
        self.assertContains(response, 'name="message"')

    def test_valid_submission_is_saved_and_emails(self):
        response = self.client.post(reverse("contact"), self.valid_data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 1)
        saved = ContactMessage.objects.first()
        self.assertEqual(saved.name, "أحمد محمد")
        self.assertEqual(saved.email, "ahmed@example.com")
        self.assertIsNotNone(saved.ip_address)
        self.assertContains(response, "تم إرسال رسالتك")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("أحمد محمد", mail.outbox[0].subject)
        self.assertEqual(mail.outbox[0].to, ["owner@example.com"])

    def test_invalid_email_is_rejected(self):
        data = dict(self.valid_data, email="not-an-email")
        response = self.client.post(reverse("contact"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, "صيغة البريد غير صحيحة")
        self.assertEqual(len(mail.outbox), 0)

    def test_missing_name_is_rejected(self):
        data = dict(self.valid_data, name="")
        response = self.client.post(reverse("contact"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, "اكتب اسمك")

    def test_short_message_is_rejected(self):
        data = dict(self.valid_data, message="مرحبا")
        response = self.client.post(reverse("contact"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertContains(response, "قصيرة جداً")

    def test_honeypot_blocks_bots_silently(self):
        data = dict(self.valid_data, website_url="http://spam.example")
        with self.assertLogs("website.views", level="WARNING"):
            response = self.client.post(reverse("contact"), data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)
        # الروبوت يرى نفس رسالة النجاح ولا يعرف أنه حُجب
        self.assertContains(response, "تم إرسال رسالتك")

    def test_message_saved_even_if_email_fails(self):
        with mock.patch("website.views.send_mail", side_effect=OSError("SMTP down")):
            with self.assertLogs("website.views", level="ERROR"):
                response = self.client.post(reverse("contact"), self.valid_data, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertContains(response, "تم إرسال رسالتك")

    def test_no_email_configured_still_saves(self):
        self.site.notify_email = ""
        self.site.save()
        with self.settings(CONTACT_NOTIFY_EMAIL=""):
            self.client.post(reverse("contact"), self.valid_data)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)

    def test_read_only_pages_reject_post(self):
        for name in ["home", "about", "services"]:
            response = self.client.post(reverse(name), {})
            self.assertEqual(response.status_code, 405, name)


class AdminTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username="manager", password="strong-pass-123", is_staff=True, is_superuser=True
        )

    def test_admin_requires_login(self):
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)

    def test_admin_pages_open_for_staff(self):
        self.client.force_login(self.staff)
        for url in ["/admin/", "/admin/website/service/", "/admin/website/contactmessage/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)

    def test_admin_can_edit_settings(self):
        self.client.force_login(self.staff)
        site = SiteSettings.load()
        response = self.client.post(
            reverse("admin:website_sitesettings_change", args=[site.pk]),
            {
                "site_name": "اسم من لوحة الإدارة",
                "tagline": "وصف مختصر",
                "hero_title": "عنوان من الإدارة",
                "hero_subtitle": "نص",
                "hero_cta": "اطلب",
                "about_heading": "من نحن",
                "about_text": "نص",
                "about_note": "",
                "phone": "0100 111 2222",
                "whatsapp": "",
                "email": "a@example.com",
                "address": "القاهرة",
                "working_hours": "",
                "footer_note": "",
                "notify_email": "owner@example.com",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(SiteSettings.load().site_name, "اسم من لوحة الإدارة")
        self.assertContains(self.client.get(reverse("home")), "اسم من لوحة الإدارة")
