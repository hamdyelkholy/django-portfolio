"""أمر إداري يملأ قاعدة البيانات ببيانات عربية واقعية للتجربة.

الاستخدام:
    python manage.py seed_data            # يضيف البيانات فوق الموجود
    python manage.py seed_data --reset    # يمسح بيانات المخزون والفواتير أولاً
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from inventory.models import Invoice, InvoiceLine, Product, StockMovement

User = get_user_model()

PRODUCTS = [
    # (الاسم, الكود, الوحدة, التكلفة, سعر البيع, حد الطلب, كمية أول المدة)
    ("أرز مصري فاخر ١ كجم", "RICE-1KG", "كيلو", "28.00", "35.00", 10, 60),
    ("زيت عباد الشمس ١ لتر", "OIL-1L", "عبوة", "62.00", "72.00", 12, 48),
    ("سكر أبيض ١ كجم", "SUGAR-1KG", "كيلو", "26.00", "32.00", 10, 55),
    ("شاي العروسة ٢٥٠ جم", "TEA-250", "علبة", "34.00", "42.00", 8, 36),
    ("مكرونة إيطالية ٤٠٠ جم", "PASTA-400", "عبوة", "12.00", "16.00", 15, 80),
    ("صلصة طماطم ٣٢٠ جم", "SAUCE-320", "علبة", "9.00", "13.00", 15, 70),
    ("لبن كامل الدسم ١ لتر", "MILK-1L", "عبوة", "30.00", "36.00", 12, 40),
    ("جبن رومي قديم ١ كجم", "CHEESE-R1", "كيلو", "240.00", "285.00", 4, 15),
    ("مسحوق غسيل ٤ كجم", "DET-4KG", "عبوة", "155.00", "180.00", 5, 20),
    ("صابون تواليت ١٢٠ جم", "SOAP-120", "قطعة", "7.00", "10.00", 20, 90),
    ("بطاريات AA (باكيت ٤)", "BATT-AA", "باكيت", "18.00", "25.00", 10, 30),
    ("مياه معدنية ١.٥ لتر", "WATER-15", "عبوة", "4.00", "6.00", 24, 120),
    ("بسكويت شاي ٤٠٠ جم", "BISC-400", "عبوة", "22.00", "28.00", 10, 34),
    ("عدس أصفر ١ كجم", "LENT-1KG", "كيلو", "32.00", "40.00", 8, 26),
]

INVOICES = [
    # (اسم العميل, الهاتف, عدد الأيام للخلف, الحالة, الخصم, [(كود الصنف, الكمية), ...])
    ("عمرو حسن", "01001234567", 18, Invoice.PAID, "0.00",
     [("RICE-1KG", 2), ("OIL-1L", 1), ("SUGAR-1KG", 2)]),
    ("منى عبد الرحمن", "01122334455", 14, Invoice.PAID, "5.00",
     [("TEA-250", 2), ("BISC-400", 3), ("MILK-1L", 2)]),
    ("بقالة النور - شارع الجمهورية", "01233445566", 9, Invoice.ISSUED, "20.00",
     [("PASTA-400", 12), ("SAUCE-320", 10), ("SUGAR-1KG", 5), ("WATER-15", 12)]),
    ("سيد إبراهيم", "01099887766", 5, Invoice.ISSUED, "0.00",
     [("CHEESE-R1", 1), ("LENT-1KG", 2)]),
    ("هدى مصطفى", "01555667788", 2, Invoice.ISSUED, "0.00",
     [("DET-4KG", 1), ("SOAP-120", 6), ("BATT-AA", 1)]),
    ("أسرة أبو زيد - طلب أسبوعي", "01277889900", 0, Invoice.DRAFT, "0.00",
     [("RICE-1KG", 3), ("OIL-1L", 2), ("MILK-1L", 4)]),
]


class Command(BaseCommand):
    help = "يملأ قاعدة البيانات بأصناف وحركات وفواتير عربية للتجربة"

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true",
                            help="يمسح كل الأصناف والحركات والفواتير قبل الإضافة")
        parser.add_argument("--password", default="Admin@12345",
                            help="كلمة مرور المستخدمين التجريبيين")

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]

        if options["reset"]:
            InvoiceLine.objects.all().delete()
            Invoice.objects.all().delete()
            StockMovement.objects.all().delete()
            Product.objects.all().delete()
            self.stdout.write(self.style.WARNING("تم مسح بيانات المخزون والفواتير القديمة."))

        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={"first_name": "مدير", "last_name": "المحل",
                      "email": "admin@example.com", "is_staff": True, "is_superuser": True},
        )
        admin.set_password(password)
        admin.save()
        if created:
            self.stdout.write(f"تم إنشاء مستخدم admin بكلمة مرور: {password}")
        else:
            self.stdout.write("تم تحديث كلمة مرور المستخدم admin.")

        cashier, _ = User.objects.get_or_create(
            username="cashier",
            defaults={"first_name": "كاشير", "last_name": "المحل"},
        )
        cashier.set_password(password)
        cashier.save()

        products = {}
        for name, sku, unit, cost, price, reorder, opening in PRODUCTS:
            product, _ = Product.objects.update_or_create(
                sku=sku,
                defaults={
                    "name": name, "unit": unit,
                    "cost_price": Decimal(cost), "sale_price": Decimal(price),
                    "reorder_level": reorder, "is_active": True,
                },
            )
            products[sku] = product
            if not product.movements.filter(reference="بضاعة أول المدة").exists():
                movement = StockMovement.objects.create(
                    product=product,
                    kind=StockMovement.IN,
                    quantity=opening,
                    unit_cost=Decimal(cost),
                    reference="بضاعة أول المدة",
                    note="رصيد افتتاحي",
                    created_by=admin,
                )
                StockMovement.objects.filter(pk=movement.pk).update(
                    created_at=timezone.now() - timedelta(days=30)
                )

        today = timezone.localdate()
        created_invoices = 0
        for customer, phone, days_ago, status, discount, items in INVOICES:
            issue_date = today - timedelta(days=days_ago)
            if Invoice.objects.filter(customer_name=customer, issue_date=issue_date).exists():
                continue
            invoice = Invoice.objects.create(
                customer_name=customer,
                customer_phone=phone,
                issue_date=issue_date,
                discount=Decimal(discount),
                status=Invoice.DRAFT,
                created_by=admin,
            )
            for sku, quantity in items:
                product = products[sku]
                InvoiceLine.objects.create(
                    invoice=invoice,
                    product=product,
                    description=product.name,
                    quantity=quantity,
                    unit_price=product.sale_price,
                )
            if status != Invoice.DRAFT:
                invoice.issue(user=admin)
                if status == Invoice.PAID:
                    invoice.mark_paid()
                StockMovement.objects.filter(
                    reference=invoice.number
                ).update(created_at=timezone.now() - timedelta(days=days_ago))
            created_invoices += 1

        self.stdout.write(self.style.SUCCESS(
            f"تمت التهيئة: {Product.objects.count()} صنف، "
            f"{StockMovement.objects.count()} حركة مخزون، "
            f"{Invoice.objects.count()} فاتورة (أُضيفت {created_invoices} الآن)."
        ))
        self.stdout.write(f"الدخول: admin / {password}")
