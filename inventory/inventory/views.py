"""شاشات لوحة التحكم."""
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import InvoiceForm, InvoiceLineFormSet, ProductForm, StockMovementForm
from .models import Invoice, Product, StockMovement


@login_required
def dashboard(request):
    today = timezone.localdate()
    first_of_month = today.replace(day=1)

    products = list(Product.objects.with_stock().filter(is_active=True))
    low_stock = [p for p in products if p.stock <= p.reorder_level]
    stock_value = sum((p.stock_value for p in products), Decimal("0.00"))

    month_invoices = (
        Invoice.objects.filter(issue_date__gte=first_of_month)
        .exclude(status=Invoice.DRAFT)
        .prefetch_related("lines")
    )
    month_total = sum((inv.total for inv in month_invoices), Decimal("0.00"))

    context = {
        "products_count": len(products),
        "low_stock": low_stock[:8],
        "low_stock_count": len(low_stock),
        "stock_value": stock_value,
        "month_invoices_count": month_invoices.count(),
        "month_total": month_total,
        "recent_invoices": Invoice.objects.all()[:6],
        "recent_movements": StockMovement.objects.select_related("product")[:8],
        "draft_count": Invoice.objects.filter(status=Invoice.DRAFT).count(),
    }
    return render(request, "inventory/dashboard.html", context)


@login_required
def product_list(request):
    query = request.GET.get("q", "").strip()
    products = Product.objects.with_stock()
    if query:
        products = products.filter(Q(name__icontains=query) | Q(sku__icontains=query))
    products = products.order_by("name")

    paginator = Paginator(products, 15)
    page = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "inventory/product_list.html",
        {"page_obj": page, "products": page.object_list, "query": query,
         "total_count": paginator.count},
    )


@login_required
def product_create(request):
    form = ProductForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        product = form.save()
        messages.success(request, f"تمت إضافة الصنف «{product.name}».")
        return redirect("product-list")
    return render(request, "inventory/product_form.html",
                  {"form": form, "title": "إضافة صنف جديد"})


@login_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    form = ProductForm(request.POST or None, instance=product)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "تم تحديث بيانات الصنف.")
        return redirect("product-list")
    return render(
        request,
        "inventory/product_form.html",
        {"form": form, "title": f"تعديل: {product.name}", "product": product},
    )


@login_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    has_history = product.movements.exists() or product.invoice_lines.exists()
    if request.method == "POST":
        if has_history:
            messages.error(
                request,
                "لا يمكن حذف صنف له حركات مخزون أو فواتير. أوقف تفعيله بدلاً من ذلك.",
            )
            return redirect("product-list")
        name = product.name
        product.delete()
        messages.success(request, f"تم حذف الصنف «{name}».")
        return redirect("product-list")
    return render(
        request,
        "inventory/product_confirm_delete.html",
        {"product": product, "has_history": has_history},
    )


@login_required
def movement_list(request):
    movements = StockMovement.objects.select_related("product", "created_by")
    product_id = request.GET.get("product")
    kind = request.GET.get("kind")
    if product_id:
        movements = movements.filter(product_id=product_id)
    if kind in (StockMovement.IN, StockMovement.OUT):
        movements = movements.filter(kind=kind)

    paginator = Paginator(movements, 20)
    page = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "inventory/movement_list.html",
        {
            "page_obj": page,
            "movements": page.object_list,
            "products": Product.objects.order_by("name"),
            "selected_product": product_id or "",
            "selected_kind": kind or "",
            "total_count": paginator.count,
        },
    )


@login_required
def movement_create(request):
    initial = {}
    product_id = request.GET.get("product")
    if product_id:
        product = Product.objects.filter(pk=product_id).first()
        if product:
            initial = {"product": product, "unit_cost": product.cost_price}
    form = StockMovementForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        movement = form.save(commit=False)
        movement.created_by = request.user
        movement.save()
        messages.success(
            request,
            f"تم تسجيل {movement.get_kind_display()} للصنف «{movement.product.name}» "
            f"بكمية {movement.quantity}.",
        )
        return redirect("movement-list")
    return render(request, "inventory/movement_form.html", {"form": form})


@login_required
def invoice_list(request):
    invoices = Invoice.objects.all()
    status = request.GET.get("status", "")
    if status in dict(Invoice.STATUS_CHOICES):
        invoices = invoices.filter(status=status)
    paginator = Paginator(invoices, 15)
    page = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "inventory/invoice_list.html",
        {"page_obj": page, "invoices": page.object_list, "status": status,
         "status_choices": Invoice.STATUS_CHOICES, "total_count": paginator.count},
    )


def _invoice_form_context(request, invoice, form, formset):
    return {
        "form": form,
        "formset": formset,
        "invoice": invoice,
        "products": Product.objects.filter(is_active=True).order_by("name"),
    }


@login_required
def invoice_create(request):
    invoice = Invoice(created_by=request.user)
    if request.method == "POST":
        form = InvoiceForm(request.POST, instance=invoice)
        formset = InvoiceLineFormSet(request.POST, instance=invoice)
        if form.is_valid() and formset.is_valid():
            invoice = form.save(commit=False)
            invoice.created_by = request.user
            invoice.save()
            formset.instance = invoice
            formset.save()
            if not invoice.lines.exists():
                messages.warning(
                    request,
                    "تم إنشاء الفاتورة بدون بنود. أضف بنداً واحداً على الأقل قبل إصدارها.",
                )
            else:
                messages.success(request, f"تم إنشاء الفاتورة {invoice.number}.")
            return redirect("invoice-detail", pk=invoice.pk)
        messages.error(request, "راجع البيانات: توجد حقول غير مكتملة.")
    else:
        form = InvoiceForm(instance=invoice)
        formset = InvoiceLineFormSet(instance=invoice)
    return render(request, "inventory/invoice_form.html",
                  _invoice_form_context(request, invoice, form, formset))


@login_required
def invoice_update(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if invoice.status != Invoice.DRAFT:
        messages.error(request, "لا يمكن تعديل فاتورة صادرة أو مدفوعة.")
        return redirect("invoice-detail", pk=invoice.pk)

    if request.method == "POST":
        form = InvoiceForm(request.POST, instance=invoice)
        formset = InvoiceLineFormSet(request.POST, instance=invoice)
        if form.is_valid() and formset.is_valid():
            invoice = form.save()
            formset.save()
            messages.success(request, "تم تحديث الفاتورة.")
            return redirect("invoice-detail", pk=invoice.pk)
        messages.error(request, "راجع البيانات: توجد حقول غير مكتملة.")
    else:
        form = InvoiceForm(instance=invoice)
        formset = InvoiceLineFormSet(instance=invoice)
    return render(request, "inventory/invoice_form.html",
                  _invoice_form_context(request, invoice, form, formset))


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(
        Invoice.objects.select_related("created_by").prefetch_related("lines__product"),
        pk=pk,
    )
    return render(request, "inventory/invoice_detail.html", {"invoice": invoice})


@login_required
def invoice_issue(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if request.method != "POST":
        return redirect("invoice-detail", pk=invoice.pk)
    try:
        invoice.issue(user=request.user)
        messages.success(
            request,
            f"تم إصدار الفاتورة {invoice.number} وخصم الكميات من المخزون.",
        )
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect("invoice-detail", pk=invoice.pk)


@login_required
def invoice_pay(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if request.method == "POST":
        if invoice.status == Invoice.DRAFT:
            messages.error(request, "أصدر الفاتورة أولاً ثم سجّل الدفع.")
        else:
            invoice.mark_paid()
            messages.success(request, f"تم تسجيل الفاتورة {invoice.number} كمدفوعة.")
    return redirect("invoice-detail", pk=invoice.pk)


@login_required
def invoice_delete(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    if request.method == "POST":
        if invoice.status != Invoice.DRAFT:
            messages.error(
                request,
                "لا يمكن حذف فاتورة صادرة لأنها خصمت كميات من المخزون. "
                "اتركها كسجل أو أنشئ حركة إرجاع.",
            )
        else:
            number = invoice.number
            invoice.delete()
            messages.success(request, f"تم حذف الفاتورة {number}.")
    return redirect("invoice-list")
