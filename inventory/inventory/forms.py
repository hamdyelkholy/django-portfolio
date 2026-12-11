"""نماذج الإدخال (Forms) مع التحقق من صحة البيانات."""
from django import forms
from django.forms import inlineformset_factory

from .models import Invoice, InvoiceLine, Product, StockMovement


class ProductForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = ["name", "sku", "unit", "cost_price", "sale_price",
                  "reorder_level", "is_active"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control",
                                           "placeholder": "مثال: أرز مصري ١ كجم"}),
            "sku": forms.TextInput(attrs={"class": "form-control",
                                          "placeholder": "مثال: RICE-1KG"}),
            "unit": forms.TextInput(attrs={"class": "form-control",
                                           "placeholder": "قطعة / كيلو / علبة"}),
            "cost_price": forms.NumberInput(attrs={"class": "form-control",
                                                   "step": "0.01", "min": "0"}),
            "sale_price": forms.NumberInput(attrs={"class": "form-control",
                                                   "step": "0.01", "min": "0"}),
            "reorder_level": forms.NumberInput(attrs={"class": "form-control",
                                                      "min": "0"}),
        }

    def clean_sku(self):
        sku = self.cleaned_data["sku"].strip().upper()
        return sku

    def clean(self):
        cleaned = super().clean()
        cost = cleaned.get("cost_price")
        sale = cleaned.get("sale_price")
        if cost is not None and sale is not None and sale < cost:
            self.add_warning = True
        return cleaned


class StockMovementForm(forms.ModelForm):
    class Meta:
        model = StockMovement
        fields = ["product", "kind", "quantity", "unit_cost", "reference", "note"]
        widgets = {
            "product": forms.Select(attrs={"class": "form-select"}),
            "kind": forms.Select(attrs={"class": "form-select"}),
            "quantity": forms.NumberInput(attrs={"class": "form-control", "min": "1"}),
            "unit_cost": forms.NumberInput(attrs={"class": "form-control",
                                                  "step": "0.01", "min": "0"}),
            "reference": forms.TextInput(attrs={"class": "form-control",
                                                "placeholder": "اسم المورد أو رقم الفاتورة"}),
            "note": forms.TextInput(attrs={"class": "form-control"}),
        }

    def clean(self):
        cleaned = super().clean()
        product = cleaned.get("product")
        kind = cleaned.get("kind")
        quantity = cleaned.get("quantity")
        if product and kind == StockMovement.OUT and quantity:
            available = product.current_quantity
            if quantity > available:
                raise forms.ValidationError(
                    f"الكمية المطلوب صرفها ({quantity}) أكبر من المتاح "
                    f"في المخزون ({available})."
                )
        return cleaned


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ["customer_name", "customer_phone", "issue_date", "discount", "notes"]
        widgets = {
            "customer_name": forms.TextInput(attrs={"class": "form-control",
                                                    "placeholder": "اسم العميل"}),
            "customer_phone": forms.TextInput(attrs={"class": "form-control",
                                                     "placeholder": "01xxxxxxxxx"}),
            "issue_date": forms.DateInput(attrs={"class": "form-control",
                                                 "type": "date"}, format="%Y-%m-%d"),
            "discount": forms.NumberInput(attrs={"class": "form-control",
                                                 "step": "0.01", "min": "0"}),
            "notes": forms.TextInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["issue_date"].input_formats = ["%Y-%m-%d"]


class InvoiceLineForm(forms.ModelForm):
    class Meta:
        model = InvoiceLine
        fields = ["product", "description", "quantity", "unit_price"]
        widgets = {
            "product": forms.Select(attrs={"class": "form-select line-product"}),
            "description": forms.TextInput(attrs={"class": "form-control",
                                                  "placeholder": "الوصف (يُملأ تلقائياً)"}),
            "quantity": forms.NumberInput(attrs={"class": "form-control line-qty",
                                                 "min": "1"}),
            "unit_price": forms.NumberInput(attrs={"class": "form-control line-price",
                                                   "step": "0.01", "min": "0"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            # الأسطر الفارغة تظهر خالية تماماً بدل أن تعرض كمية ١
            self.initial["quantity"] = None
        self.fields["quantity"].required = False
        self.fields["unit_price"].required = False

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("DELETE"):
            return cleaned

        product = cleaned.get("product")
        description = (cleaned.get("description") or "").strip()
        quantity = cleaned.get("quantity")
        price = cleaned.get("unit_price")

        # سطر لم يلمسه المستخدم: يُتجاهل بصمت
        if not product and not description and quantity is None and price is None:
            return cleaned

        if quantity is None or quantity < 1:
            self.add_error("quantity", "أدخل كمية أكبر من صفر.")
        if price is None:
            self.add_error("unit_price", "أدخل سعر الوحدة لهذا البند.")
        return cleaned


InvoiceLineFormSet = inlineformset_factory(
    Invoice,
    InvoiceLine,
    form=InvoiceLineForm,
    extra=3,
    can_delete=True,
    min_num=0,
    validate_min=False,
)
