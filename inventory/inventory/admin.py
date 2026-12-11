from django.contrib import admin

from .models import Invoice, InvoiceLine, Product, StockMovement


class InvoiceLineInline(admin.TabularInline):
    model = InvoiceLine
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "unit", "sale_price", "reorder_level", "is_active")
    list_filter = ("is_active", "unit")
    search_fields = ("name", "sku")


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ("product", "kind", "quantity", "reference", "created_at")
    list_filter = ("kind",)
    search_fields = ("product__name", "reference")


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ("number", "customer_name", "issue_date", "status", "total")
    list_filter = ("status", "issue_date")
    search_fields = ("number", "customer_name")
    inlines = [InvoiceLineInline]
