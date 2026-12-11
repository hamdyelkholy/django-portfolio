from django.contrib import admin
from django.urls import include, path

admin.site.site_header = "إدارة الموقع"
admin.site.site_title = "إدارة الموقع"
admin.site.index_title = "تعديل محتوى الموقع"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("website.urls")),
]
