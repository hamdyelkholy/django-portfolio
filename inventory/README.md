# لوحة تحكم محل بـ Django

نظام بسيط لإدارة محل صغير: أصناف، حركات مخزون، وفواتير ببنود وإجمالي محسوب.
الواجهة عربية من اليمين إلى اليسار، والتصميم مكتوب يدوياً بدون أي مكتبات خارجية،
فيعمل بدون إنترنت وبدون خطوات بناء إضافية.

---

## المتطلبات

- Python 3.10 أو أحدث (تم بناء المشروع واختباره على Python 3.10.12 و Django 5.2.20)
- لا تحتاج قاعدة بيانات خارجية: المشروع يستخدم SQLite وملف واحد `db.sqlite3`

## خطوات التشغيل (لينكس / ماك)

```bash
cd inventory
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

ثم افتح المتصفح على: <http://127.0.0.1:8000/>

## خطوات التشغيل (ويندوز)

```bat
cd inventory
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

## بيانات الدخول بعد `seed_data`

| المستخدم | كلمة المرور | الصلاحية |
| --- | --- | --- |
| `admin` | `Admin@12345` | مدير (يدخل أيضاً على `/admin/`) |
| `cashier` | `Admin@12345` | كاشير |

> **غيّر كلمة المرور قبل أي استخدام حقيقي.** من صفحة `/admin/` أو بالأمر:
> `python manage.py changepassword admin`

---

## ما الذي تفعله اللوحة

**الأصناف**
- إضافة/تعديل/حذف صنف: الاسم، الكود (SKU)، الوحدة، سعر التكلفة، سعر البيع، حد إعادة الطلب.
- بحث بالاسم أو الكود، وتصفية الحالة (مفعّل/موقوف).
- منع حذف صنف له حركات أو فواتير، مع اقتراح إيقاف تفعيله بدلاً من ذلك.

**حركات المخزون**
- تسجيل إضافة (وصول بضاعة) أو صرف (سحب كمية) مع المرجع والملاحظات.
- **الكمية الحالية لا تُخزَّن في عمود**، بل تُحسَب دائماً من الحركات:
  `المتاح = مجموع الإضافات − مجموع الصرف`.
  لذلك لا يمكن أن يحدث تعارض بين رقم مخزَّن ورقم فعلي.
- رفض أي صرف أكبر من الكمية المتاحة.
- تصفية الحركات بالصنف وبالنوع.

**الفواتير**
- فاتورة ببيانات العميل + بنود (صنف، كمية، سعر وحدة)، والإجمالي يُحسَب في السيرفر
  (`مجموع البنود − الخصم`) ويظهر أيضاً في المتصفح لحظياً أثناء الكتابة.
- رقم فاتورة تسلسلي تلقائي: `INV-2026-0001` ثم `INV-2026-0002` ...
- دورة حياة واضحة: **مسودة** ← **صادرة** ← **مدفوعة**.
  المسودة لا تمسّ المخزون. عند الإصدار تُخصَم الكميات مرة واحدة فقط،
  ويُرفض الإصدار إذا كان المخزون لا يكفي (مع بيان الصنف الناقص).
- الفاتورة الصادرة لا تُعدَّل ولا تُحذَف، حفاظاً على سجل المخزون.
- اسم الصنف يُحفَظ داخل بند الفاتورة وقت البيع، فتظل الفواتير القديمة صحيحة
  حتى لو تغيّر اسم الصنف لاحقاً.
- صفحة الفاتورة قابلة للطباعة (زر «طباعة» يخفي القوائم والأزرار).

**الرئيسية**
- عدد الأصناف، قيمة المخزون، مبيعات الشهر، عدد المسودات.
- تنبيه بالأصناف التي وصلت إلى حد إعادة الطلب.
- آخر الفواتير وآخر حركات المخزون.

---

## البيانات التجريبية (`seed_data`)

الأمر يضيف 14 صنفاً من أصناف البقالة، رصيداً افتتاحياً لكل صنف، و6 فواتير
(مدفوعة/صادرة/مسودة) على أسماء عملاء عربية.

```bash
python manage.py seed_data           # يضيف فوق الموجود بدون تكرار
python manage.py seed_data --reset   # يمسح الأصناف والحركات والفواتير ثم يعيد التهيئة
```

## الاختبارات

```bash
python manage.py test            # 30 اختباراً: حسابات المخزون، الإجماليات، وكل الشاشات
python manage.py test -v 2       # نفس الاختبارات بتفصيل
```

فحص سريع لكل الصفحات على سيرفر حقيقي (قراءة فقط، لا يغيّر البيانات):

```bash
# في نافذة أولى
python manage.py runserver
# في نافذة ثانية
python scripts/smoke_test.py
```

## بنية المشروع

```
inventory/
├── manage.py
├── requirements.txt
├── shop_admin/          إعدادات المشروع والروابط العامة
│   ├── settings.py
│   └── urls.py
├── inventory/           التطبيق نفسه
│   ├── models.py        Product / StockMovement / Invoice / InvoiceLine
│   ├── forms.py         نماذج الإدخال والتحقق (Formset لبنود الفاتورة)
│   ├── views.py         شاشات اللوحة
│   ├── tests.py         30 اختباراً
│   ├── management/commands/seed_data.py
│   └── templatetags/money.py     تنسيق المبالغ 1,234.50
├── templates/           قوالب HTML (RTL)
├── static/css/app.css   كل التنسيقات في ملف واحد
└── scripts/smoke_test.py
```

## النشر على الإنترنت (باختصار)

1. على السيرفر: `export DJANGO_DEBUG=0` و `export DJANGO_SECRET_KEY="مفتاح-طويل-عشوائي"`.
2. أضف دومين الموقع إلى `DJANGO_ALLOWED_HOSTS` (مفصولاً بفواصل).
3. `python manage.py collectstatic` ثم شغّل الموقع بـ gunicorn خلف nginx،
   أو ارفعه على PythonAnywhere للبداية.
4. خُذ نسخة احتياطية من `db.sqlite3` (ملف واحد = قاعدة البيانات كلها).

## حدود معروفة

- لا توجد صلاحيات مفصّلة: أي مستخدم مسجّل يرى ويعدّل كل شيء.
- لا توجد مرتجعات أو إلغاء لفاتورة صادرة (يُعالَج بحركة إضافة يدوية).
- لا توجد تقارير مبيعات بالفترة ولا تصدير Excel (يمكن إضافتها لاحقاً).
- الفواتير لا تُرسَل للعميل؛ تُطبع فقط.
- SQLite مناسبة لمحل واحد. لعدة فروع أو مستخدمين متزامنين كثُر، الأفضل PostgreSQL.

---

## English: quick run

```bash
cd inventory
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

Open http://127.0.0.1:8000/ and log in with `admin` / `Admin@12345`.

A small Arabic-first shop admin: products, stock movements (current quantity is
always computed from movements, never stored), invoices with line items and a
server-side total, and a print-ready invoice page. 30 tests cover the stock math,
the invoice totals and every screen.
