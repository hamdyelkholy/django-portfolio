from django.contrib import admin
from django.shortcuts import redirect
from django.utils.html import format_html

from .models import ContactMessage, Highlight, Service, SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = (
        ("الهوية", {"fields": ("site_name", "tagline")}),
        ("الصفحة الرئيسية", {"fields": ("hero_title", "hero_subtitle", "hero_cta")}),
        ("من نحن", {"fields": ("about_heading", "about_text", "about_note")}),
        ("بيانات التواصل", {"fields": ("phone", "whatsapp", "email", "address",
                                        "working_hours", "notify_email")}),
        ("التذييل", {"fields": ("footer_note",)}),
    )

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        SiteSettings.load()
        return redirect("admin:website_sitesettings_change", 1)


@admin.register(Highlight)
class HighlightAdmin(admin.ModelAdmin):
    list_display = ("title", "text", "order", "is_active")
    list_editable = ("order", "is_active")
    list_display_links = ("title",)


@admin.register(Service)
class ServiceAdmin(admin.ModelAdmin):
    list_display = ("title", "summary", "order", "is_active")
    list_editable = ("order", "is_active")
    list_display_links = ("title",)
    search_fields = ("title", "summary", "description")


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "subject", "email", "phone", "created_at", "status_badge")
    list_filter = ("is_handled", "created_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("name", "email", "phone", "subject", "message",
                       "created_at", "ip_address")
    date_hierarchy = "created_at"
    actions = ["mark_handled"]

    @admin.display(description="الحالة")
    def status_badge(self, obj):
        if obj.is_handled:
            return format_html('<span style="color:#15803d">تم الرد</span>')
        return format_html('<span style="color:#b45309">جديدة</span>')

    @admin.action(description="تحديد الرسائل المختارة كـ «تم الرد»")
    def mark_handled(self, request, queryset):
        updated = queryset.update(is_handled=True)
        self.message_user(request, f"تم تحديث {updated} رسالة.")

    def has_add_permission(self, request):
        return False
