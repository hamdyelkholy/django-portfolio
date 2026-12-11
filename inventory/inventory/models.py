"""نماذج المخزون والفواتير.

الفكرة الأساسية: كمية الصنف الحالية لا تُخزَّن في عمود، بل تُحسَب من حركات
المخزون (إضافة/صرف). هكذا يبقى الرقم صحيحاً دائماً مهما حدث من تعديلات،
ويستطيع صاحب المحل معرفة سبب كل تغيير.
"""
from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models, transaction
from django.db.models import IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.urls import reverse
from django.utils import timezone

MONEY = Decimal("0.01")


def stock_expression(prefix=""):
    """تعبير ORM يحسب الكمية: مجموع الإضافات ناقص مجموع الصرف.

    prefix فارغ عند الحساب على حركات صنف واحد (self.movements)،
    ويساوي "movements__" عند الحساب داخل استعلام على الأصناف نفسها.
    """
    quantity = f"{prefix}quantity"
    kind = f"{prefix}kind"
    added = Coalesce(
        Sum(quantity, filter=Q(**{kind: StockMovement.IN})),
        Value(0),
        output_field=IntegerField(),
    )
    removed = Coalesce(
        Sum(quantity, filter=Q(**{kind: StockMovement.OUT})),
        Value(0),
        output_field=IntegerField(),
    )
    return added - removed


class ProductQuerySet(models.QuerySet):
    def with_stock(self):
        """يضيف عموداً محسوباً اسمه stock لكل صنف في الاستعلام."""
        return self.annotate(stock=stock_expression("movements__"))

    def active(self):
        return self.filter(is_active=True)


class Product(models.Model):
    name = models.CharField("اسم الصنف", max_length=120)
    sku = models.CharField("كود الصنف", max_length=30, unique=True)
    unit = models.CharField("الوحدة", max_length=20, default="قطعة")
    cost_price = models.DecimalField(
        "سعر التكلفة", max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    sale_price = models.DecimalField(
        "سعر البيع",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    reorder_level = models.PositiveIntegerField("حد إعادة الطلب", default=0)
    is_active = models.BooleanField("مفعّل", default=True)
    created_at = models.DateTimeField("تاريخ الإضافة", auto_now_add=True)

    objects = ProductQuerySet.as_manager()

    class Meta:
        verbose_name = "صنف"
        verbose_name_plural = "الأصناف"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.sku})"

    def get_absolute_url(self):
        return reverse("product-list")

    @property
    def current_quantity(self):
        """الكمية الحالية = مجموع الإضافات ناقص مجموع الصرف."""
        total = self.movements.aggregate(total=stock_expression())["total"]
        return total or 0

    @property
    def is_low_stock(self):
        return self.current_quantity <= self.reorder_level

    @property
    def stock_value(self):
        return (Decimal(self.current_quantity) * self.cost_price).quantize(MONEY)


class StockMovement(models.Model):
    IN = "in"
    OUT = "out"
    KIND_CHOICES = [(IN, "إضافة للمخزون"), (OUT, "صرف من المخزون")]

    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="movements",
        verbose_name="الصنف",
    )
    kind = models.CharField("النوع", max_length=3, choices=KIND_CHOICES, default=IN)
    quantity = models.PositiveIntegerField(
        "الكمية", validators=[MinValueValidator(1)]
    )
    unit_cost = models.DecimalField(
        "تكلفة الوحدة", max_digits=10, decimal_places=2, null=True, blank=True
    )
    reference = models.CharField("المرجع", max_length=60, blank=True,
                                 help_text="اسم المورد أو رقم الفاتورة")
    note = models.CharField("ملاحظات", max_length=200, blank=True)
    created_at = models.DateTimeField("التاريخ", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="stock_movements",
        verbose_name="بواسطة",
    )

    class Meta:
        verbose_name = "حركة مخزون"
        verbose_name_plural = "حركات المخزون"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        sign = "+" if self.kind == self.IN else "-"
        return f"{sign}{self.quantity} {self.product.name}"

    def get_absolute_url(self):
        return reverse("movement-list")

    @property
    def signed_quantity(self):
        return self.quantity if self.kind == self.IN else -self.quantity


class Invoice(models.Model):
    DRAFT = "draft"
    ISSUED = "issued"
    PAID = "paid"
    STATUS_CHOICES = [
        (DRAFT, "مسودة"),
        (ISSUED, "صادرة"),
        (PAID, "مدفوعة"),
    ]

    number = models.CharField("رقم الفاتورة", max_length=20, unique=True,
                              editable=False, blank=True)
    customer_name = models.CharField("اسم العميل", max_length=120)
    customer_phone = models.CharField("هاتف العميل", max_length=20, blank=True)
    issue_date = models.DateField("تاريخ الفاتورة", default=timezone.localdate)
    status = models.CharField("الحالة", max_length=10, choices=STATUS_CHOICES,
                              default=DRAFT)
    discount = models.DecimalField(
        "الخصم", max_digits=10, decimal_places=2, default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    notes = models.CharField("ملاحظات", max_length=200, blank=True)
    stock_applied = models.BooleanField("تم خصم الكميات من المخزون", default=False)
    created_at = models.DateTimeField("تاريخ الإنشاء", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="invoices",
        verbose_name="أنشأها",
    )

    class Meta:
        verbose_name = "فاتورة"
        verbose_name_plural = "الفواتير"
        ordering = ["-issue_date", "-id"]

    def __str__(self):
        return f"{self.number} - {self.customer_name}"

    def get_absolute_url(self):
        return reverse("invoice-detail", args=[self.pk])

    def save(self, *args, **kwargs):
        if self.number:
            return super().save(*args, **kwargs)
        # توليد رقم تسلسلي آمن داخل معاملة واحدة: INV-2026-0001
        with transaction.atomic():
            year = (self.issue_date or timezone.localdate()).year
            prefix = f"INV-{year}-"
            last = (
                Invoice.objects.select_for_update()
                .filter(number__startswith=prefix)
                .order_by("-number")
                .first()
            )
            seq = int(last.number.rsplit("-", 1)[1]) + 1 if last else 1
            self.number = f"{prefix}{seq:04d}"
            return super().save(*args, **kwargs)

    @property
    def subtotal(self):
        """مجموع البنود قبل الخصم."""
        total = sum((line.line_total for line in self.lines.all()), Decimal("0.00"))
        return total.quantize(MONEY)

    @property
    def total(self):
        """الإجمالي النهائي = مجموع البنود ناقص الخصم، ولا يكون سالباً."""
        value = self.subtotal - (self.discount or Decimal("0.00"))
        return max(value, Decimal("0.00")).quantize(MONEY)

    @property
    def items_count(self):
        return sum(line.quantity for line in self.lines.all())

    def stock_problems(self):
        """يعيد قائمة بالبنود التي لا يكفيها المخزون الحالي."""
        needed = {}
        for line in self.lines.all():
            if line.product_id:
                needed[line.product_id] = needed.get(line.product_id, 0) + line.quantity
        problems = []
        for product in Product.objects.filter(pk__in=needed.keys()).with_stock():
            if product.stock < needed[product.pk]:
                problems.append(
                    f"{product.name}: المتاح {product.stock} والمطلوب {needed[product.pk]}"
                )
        return problems

    def issue(self, user=None):
        """تحويل المسودة إلى فاتورة صادرة وخصم الكميات من المخزون مرة واحدة فقط."""
        if self.status != self.DRAFT:
            raise ValidationError("لا يمكن إصدار فاتورة غير مسودة.")
        if not self.lines.exists():
            raise ValidationError("لا يمكن إصدار فاتورة بدون بنود.")
        problems = self.stock_problems()
        if problems:
            raise ValidationError("المخزون غير كافٍ: " + " | ".join(problems))
        with transaction.atomic():
            for line in self.lines.all():
                if not line.product_id:
                    continue
                StockMovement.objects.create(
                    product=line.product,
                    kind=StockMovement.OUT,
                    quantity=line.quantity,
                    unit_cost=line.unit_price,
                    reference=self.number,
                    note=f"فاتورة {self.customer_name}",
                    created_by=user,
                )
            self.status = self.ISSUED
            self.stock_applied = True
            self.save(update_fields=["status", "stock_applied"])

    def mark_paid(self):
        if self.status == self.PAID:
            return
        self.status = self.PAID
        self.save(update_fields=["status"])


class InvoiceLine(models.Model):
    invoice = models.ForeignKey(
        Invoice, on_delete=models.CASCADE, related_name="lines",
        verbose_name="الفاتورة",
    )
    product = models.ForeignKey(
        Product, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="invoice_lines", verbose_name="الصنف",
    )
    description = models.CharField("الوصف", max_length=140, blank=True)
    quantity = models.PositiveIntegerField(
        "الكمية", default=1, validators=[MinValueValidator(1)]
    )
    unit_price = models.DecimalField(
        "سعر الوحدة", max_digits=10, decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    class Meta:
        verbose_name = "بند فاتورة"
        verbose_name_plural = "بنود الفاتورة"

    def __str__(self):
        return f"{self.description} × {self.quantity}"

    @property
    def line_total(self):
        return (Decimal(self.quantity) * self.unit_price).quantize(MONEY)

    def save(self, *args, **kwargs):
        # نحفظ اسم الصنف وقت البيع، حتى لو تغيّر اسمه لاحقاً تبقى الفاتورة صحيحة
        if not self.description and self.product_id:
            self.description = self.product.name
        super().save(*args, **kwargs)
