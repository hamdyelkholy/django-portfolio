"""اختبارات المشروع: حسابات المخزون، حساب الفاتورة، والشاشات الأساسية."""
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Invoice, InvoiceLine, Product, StockMovement

User = get_user_model()


class ModelTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="test-pass-123")
        self.product = Product.objects.create(
            name="أرز", sku="RICE", unit="كيلو",
            cost_price=Decimal("28.00"), sale_price=Decimal("35.00"),
            reorder_level=5,
        )

    def test_quantity_is_zero_without_movements(self):
        self.assertEqual(self.product.current_quantity, 0)

    def test_quantity_adds_and_subtracts_movements(self):
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=10)
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=5)
        StockMovement.objects.create(product=self.product, kind=StockMovement.OUT, quantity=4)
        self.assertEqual(self.product.current_quantity, 11)

    def test_with_stock_annotation_matches_property(self):
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=7)
        StockMovement.objects.create(product=self.product, kind=StockMovement.OUT, quantity=2)
        annotated = Product.objects.with_stock().get(pk=self.product.pk)
        self.assertEqual(annotated.stock, 5)
        self.assertEqual(annotated.stock, self.product.current_quantity)

    def test_low_stock_flag(self):
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=5)
        self.assertTrue(self.product.is_low_stock)
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=1)
        self.assertFalse(self.product.is_low_stock)

    def test_invoice_total_is_computed_from_lines(self):
        invoice = Invoice.objects.create(customer_name="عميل تجريبي",
                                         discount=Decimal("10.00"))
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=3, unit_price=Decimal("35.00"))
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=2, unit_price=Decimal("12.50"))
        self.assertEqual(invoice.subtotal, Decimal("130.00"))  # 105 + 25
        self.assertEqual(invoice.total, Decimal("120.00"))     # 130 - 10
        self.assertEqual(invoice.items_count, 5)

    def test_invoice_total_never_negative(self):
        invoice = Invoice.objects.create(customer_name="عميل", discount=Decimal("500.00"))
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=1, unit_price=Decimal("35.00"))
        self.assertEqual(invoice.total, Decimal("0.00"))

    def test_line_description_snapshots_product_name(self):
        invoice = Invoice.objects.create(customer_name="عميل")
        line = InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                          quantity=1, unit_price=Decimal("35.00"))
        self.assertEqual(line.description, "أرز")
        self.product.name = "أرز فاخر"
        self.product.save()
        line.refresh_from_db()
        self.assertEqual(line.description, "أرز")

    def test_invoice_numbers_are_sequential(self):
        year = timezone.localdate().year
        first = Invoice.objects.create(customer_name="أول")
        second = Invoice.objects.create(customer_name="ثانٍ")
        self.assertEqual(first.number, f"INV-{year}-0001")
        self.assertEqual(second.number, f"INV-{year}-0002")

    def test_issue_deducts_stock_once(self):
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=10)
        invoice = Invoice.objects.create(customer_name="عميل")
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=4, unit_price=Decimal("35.00"))
        invoice.issue(user=self.user)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.ISSUED)
        self.assertTrue(invoice.stock_applied)
        self.assertEqual(self.product.current_quantity, 6)
        with self.assertRaises(ValidationError):
            invoice.issue(user=self.user)
        self.assertEqual(self.product.current_quantity, 6)

    def test_issue_blocked_when_stock_is_short(self):
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN, quantity=2)
        invoice = Invoice.objects.create(customer_name="عميل")
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=5, unit_price=Decimal("35.00"))
        with self.assertRaises(ValidationError):
            invoice.issue()
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.DRAFT)
        self.assertEqual(self.product.current_quantity, 2)

    def test_issue_blocked_without_lines(self):
        invoice = Invoice.objects.create(customer_name="عميل")
        with self.assertRaises(ValidationError):
            invoice.issue()


class ViewTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="test-pass-123")
        self.product = Product.objects.create(
            name="سكر", sku="SUGAR", unit="كيلو",
            cost_price=Decimal("26.00"), sale_price=Decimal("32.00"), reorder_level=5,
        )
        StockMovement.objects.create(product=self.product, kind=StockMovement.IN,
                                     quantity=20, unit_cost=Decimal("26.00"))

    def test_pages_require_login(self):
        for name in ["dashboard", "product-list", "movement-list", "invoice-list",
                     "product-create", "movement-create", "invoice-create"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertIn("/login/", response["Location"], name)

    def test_login_page_renders(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "تسجيل الدخول")

    def test_login_flow(self):
        response = self.client.post(reverse("login"),
                                    {"username": "tester", "password": "test-pass-123"})
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 200)

    def test_dashboard_renders(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "الرئيسية")
        self.assertContains(response, "سكر")

    def test_product_pages_render(self):
        self.client.force_login(self.user)
        for name in ["product-list", "product-create", "movement-list", "movement-create",
                     "invoice-list", "invoice-create"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, name)

    def test_product_search(self):
        self.client.force_login(self.user)
        Product.objects.create(name="شاي", sku="TEA", sale_price=Decimal("42.00"))
        response = self.client.get(reverse("product-list"), {"q": "شاي"})
        self.assertContains(response, "شاي")
        self.assertNotContains(response, "سكر")

    def test_create_product(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("product-create"), {
            "name": "لبن", "sku": "milk-1", "unit": "عبوة",
            "cost_price": "30.00", "sale_price": "36.00",
            "reorder_level": "6", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        product = Product.objects.get(sku="MILK-1")  # الكود يُحوَّل لحروف كبيرة
        self.assertEqual(product.name, "لبن")

    def test_update_product(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("product-update", args=[self.product.pk]), {
            "name": "سكر ناعم", "sku": "SUGAR", "unit": "كيلو",
            "cost_price": "26.00", "sale_price": "34.00",
            "reorder_level": "5", "is_active": "on",
        })
        self.assertEqual(response.status_code, 302)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, "سكر ناعم")
        self.assertEqual(self.product.sale_price, Decimal("34.00"))

    def test_delete_product_with_history_is_blocked(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("product-delete", args=[self.product.pk]),
                                    follow=True)
        self.assertTrue(Product.objects.filter(pk=self.product.pk).exists())
        self.assertContains(response, "لا يمكن حذف صنف له حركات مخزون")

    def test_delete_product_without_history_works(self):
        spare = Product.objects.create(name="مؤقت", sku="TMP", sale_price=Decimal("1.00"))
        self.client.force_login(self.user)
        self.client.post(reverse("product-delete", args=[spare.pk]))
        self.assertFalse(Product.objects.filter(pk=spare.pk).exists())

    def test_create_movement_in(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("movement-create"), {
            "product": self.product.pk, "kind": "in", "quantity": "5",
            "unit_cost": "26.00", "reference": "مورد", "note": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.product.current_quantity, 25)

    def test_movement_out_more_than_stock_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("movement-create"), {
            "product": self.product.pk, "kind": "out", "quantity": "999",
            "reference": "", "note": "",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "أكبر من المتاح")
        self.assertEqual(self.product.current_quantity, 20)

    def test_create_invoice_with_lines_and_check_total(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("invoice-create"), {
            "customer_name": "أحمد", "customer_phone": "01000000000",
            "issue_date": timezone.localdate().isoformat(),
            "discount": "5.00", "notes": "",
            "lines-TOTAL_FORMS": "2", "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "0", "lines-MAX_NUM_FORMS": "1000",
            "lines-0-product": self.product.pk, "lines-0-description": "",
            "lines-0-quantity": "3", "lines-0-unit_price": "32.00",
            "lines-1-product": "", "lines-1-description": "",
            "lines-1-quantity": "", "lines-1-unit_price": "",
        })
        self.assertEqual(response.status_code, 302)
        invoice = Invoice.objects.get(customer_name="أحمد")
        self.assertEqual(invoice.lines.count(), 1)
        self.assertEqual(invoice.subtotal, Decimal("96.00"))
        self.assertEqual(invoice.total, Decimal("91.00"))

        detail = self.client.get(reverse("invoice-detail", args=[invoice.pk]))
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "91.00")
        self.assertContains(detail, invoice.number)

    def test_invoice_line_without_price_is_rejected(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse("invoice-create"), {
            "customer_name": "ناقص", "customer_phone": "",
            "issue_date": timezone.localdate().isoformat(),
            "discount": "0", "notes": "",
            "lines-TOTAL_FORMS": "1", "lines-INITIAL_FORMS": "0",
            "lines-MIN_NUM_FORMS": "0", "lines-MAX_NUM_FORMS": "1000",
            "lines-0-product": self.product.pk, "lines-0-description": "",
            "lines-0-quantity": "2", "lines-0-unit_price": "",
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "أدخل سعر الوحدة")
        self.assertFalse(Invoice.objects.filter(customer_name="ناقص").exists())

    def test_issue_invoice_from_view(self):
        self.client.force_login(self.user)
        invoice = Invoice.objects.create(customer_name="سلمى")
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=2, unit_price=Decimal("32.00"))
        response = self.client.post(reverse("invoice-issue", args=[invoice.pk]), follow=True)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.ISSUED)
        self.assertEqual(self.product.current_quantity, 18)
        self.assertContains(response, "تم إصدار الفاتورة")

    def test_pay_invoice(self):
        self.client.force_login(self.user)
        invoice = Invoice.objects.create(customer_name="سلمى")
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=1, unit_price=Decimal("32.00"))
        self.client.post(reverse("invoice-issue", args=[invoice.pk]))
        self.client.post(reverse("invoice-pay", args=[invoice.pk]))
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.PAID)

    def test_issued_invoice_cannot_be_deleted_or_edited(self):
        self.client.force_login(self.user)
        invoice = Invoice.objects.create(customer_name="سلمى")
        InvoiceLine.objects.create(invoice=invoice, product=self.product,
                                   quantity=1, unit_price=Decimal("32.00"))
        self.client.post(reverse("invoice-issue", args=[invoice.pk]))
        self.client.post(reverse("invoice-delete", args=[invoice.pk]), follow=True)
        self.assertTrue(Invoice.objects.filter(pk=invoice.pk).exists())
        response = self.client.get(reverse("invoice-update", args=[invoice.pk]))
        self.assertEqual(response.status_code, 302)

    def test_logout_requires_post_and_works(self):
        self.client.force_login(self.user)
        self.client.post(reverse("logout"))
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)


class SeedCommandTests(TestCase):
    def test_seed_data_creates_products_and_invoices(self):
        from django.core.management import call_command
        from io import StringIO

        call_command("seed_data", stdout=StringIO())
        self.assertGreaterEqual(Product.objects.count(), 10)
        self.assertGreaterEqual(Invoice.objects.count(), 5)
        self.assertTrue(Product.objects.filter(sku="RICE-1KG").exists())
        paid = Invoice.objects.filter(status=Invoice.PAID).first()
        self.assertIsNotNone(paid)
        self.assertGreater(paid.total, Decimal("0.00"))
        # المخزون بعد كل الفواتير الصادرة لا يكون سالباً
        for product in Product.objects.with_stock():
            self.assertGreaterEqual(product.stock, 0, product.name)
