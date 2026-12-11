# موقع تعريفي بـ Django

موقع من أربع صفحات (الرئيسية، من نحن، الخدمات، تواصل معنا) بالعربية من اليمين
إلى اليسار. **كل ما يراه الزائر يُعدَّل من لوحة الإدارة**، لا شيء مكتوب داخل
القوالب: اسم النشاط، نصوص الصفحة الرئيسية، نص «من نحن»، قائمة الخدمات،
بيانات التواصل، وملاحظة التذييل.

نموذج التواصل يحفظ الرسائل في قاعدة البيانات، ويُرسل إشعاراً بالبريد،
وفيه فخ خفي يمنع معظم الرسائل الآلية.

---

## المتطلبات

- Python 3.10 أو أحدث (جُرّب على 3.10.12 مع Django 5.2.20)
- لا تحتاج قاعدة بيانات خارجية: SQLite في ملف واحد `db.sqlite3`

## التشغيل (لينكس / ماك)

```bash
cd site
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_site
python manage.py runserver
```

## التشغيل (ويندوز)

```bat
cd site
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_site
python manage.py runserver
```

افتح <http://127.0.0.1:8000/>

| المستخدم | كلمة المرور | الصلاحية |
| --- | --- | --- |
| `admin` | `Admin@12345` | إدارة كل المحتوى |

لوحة الإدارة: <http://127.0.0.1:8000/admin/>

> غيّر كلمة المرور قبل أي استخدام حقيقي:
> `python manage.py changepassword admin`

---

## تعديل المحتوى من لوحة الإدارة

| القسم | ما تعدّله |
| --- | --- |
| **إعدادات الموقع** | اسم النشاط، الوصف المختصر، عنوان الواجهة ونصها وزرها، عنوان ونص «من نحن»، الهاتف، واتساب، البريد، العنوان، مواعيد العمل، ملاحظة التذييل، وبريد استقبال الرسائل |
| **مزايا الرئيسية** | النقاط الثلاث التي تظهر في صندوق «لماذا نحن» |
| **الخدمات** | اسم الخدمة ووصفها المختصر وتفاصيلها وترتيبها وإظهارها |
| **رسائل التواصل** | كل رسالة وصلت من النموذج، مع إمكانية تحديدها كـ «تم الرد» |

إعدادات الموقع صف واحد فقط، ولا يمكن حذفه أو تكراره. أي تعديل يظهر في الموقع
مباشرة بعد الحفظ، بلا إعادة تشغيل ولا نشر.

## نموذج التواصل

- **التحقق:** الاسم (حرفان على الأقل)، بريد صحيح، رسالة (10 أحرف على الأقل)،
  والهاتف اختياري.
- **الحفظ:** كل رسالة تُحفظ في قاعدة البيانات وتظهر في لوحة الإدارة.
- **الفخ (honeypot):** حقل مخفي اسمه `website_url` لا يراه الإنسان. إن امتلأ،
  يُظهر الموقع رسالة نجاح وهمية للروبوت ولا يحفظ شيئاً.
- **الإشعار بالبريد:** يُرسل إلى `notify_email` في إعدادات الموقع، وإن كان فارغاً
  يستخدم `DJANGO_CONTACT_EMAIL` من متغيرات البيئة. فشل البريد لا يفقد الرسالة:
  تبقى محفوظة في قاعدة البيانات ويُسجَّل الخطأ في السجل.
- **في التطوير** تُطبع الرسائل في الطرفية فقط (لا تحتاج SMTP).

### تفعيل البريد الحقيقي

في الإنتاج اضبط متغيرات البيئة التالية (مثال Gmail أو أي مزود SMTP):

```bash
export DJANGO_EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend"
export DJANGO_EMAIL_HOST="smtp.gmail.com"
export DJANGO_EMAIL_PORT="587"
export DJANGO_EMAIL_USER="you@gmail.com"
export DJANGO_EMAIL_PASSWORD="كلمة-مرور-التطبيق"   # App Password وليس كلمة مرور الحساب
export DJANGO_EMAIL_TLS="1"
export DJANGO_FROM_EMAIL="no-reply@yourdomain.com"
export DJANGO_CONTACT_EMAIL="you@gmail.com"
```

## الاختبارات

```bash
python manage.py test          # 18 اختباراً: الصفحات الأربع، النموذج، الفخ، لوحة الإدارة
python manage.py test -v 2     # بتفصيل
```

فحص شامل على سيرفر حقيقي (يرسل رسالة فعلية ويتأكد أنها حُفظت، ثم يحذفها):

```bash
# نافذة أولى
python manage.py runserver
# نافذة ثانية
python scripts/smoke_test.py
```

## النشر على الإنترنت

1. **المفتاح السري:** أنشئ مفتاحاً جديداً وضعه في متغير البيئة:
   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   export DJANGO_SECRET_KEY="المفتاح-الجديد"
   ```
2. **إيقاف وضع التطوير:**
   ```bash
   export DJANGO_DEBUG=0
   export DJANGO_ALLOWED_HOSTS="yourdomain.com,www.yourdomain.com"
   ```
3. **الملفات الثابتة:**
   ```bash
   python manage.py collectstatic --noinput
   ```
   ثم اجعل nginx (أو خادم الاستضافة) يقدّم مجلد `staticfiles/` على المسار `/static/`.
4. **تشغيل التطبيق** بـ gunicorn خلف nginx:
   ```bash
   pip install gunicorn
   gunicorn business_site.wsgi:application --bind 127.0.0.1:8000 --workers 3
   ```
   أو ارفعه على PythonAnywhere للبداية (أسهل خيار لمشروع صغير).
5. **HTTPS:** شهادة Let's Encrypt عبر certbot، ثم أبقِ `DJANGO_HTTPS=1`
   (المتغير الافتراضي) حتى تكون الكوكيز آمنة.
6. **النسخ الاحتياطي:** `db.sqlite3` ملف واحد، خذه نسخة يومية.

## بنية المشروع

```
site/
├── manage.py
├── requirements.txt
├── business_site/        الإعدادات والروابط العامة
├── website/              التطبيق
│   ├── models.py         SiteSettings / Highlight / Service / ContactMessage
│   ├── forms.py          نموذج التواصل + الفخ
│   ├── views.py          الصفحات الأربع وإرسال البريد
│   ├── admin.py          لوحة الإدارة
│   ├── tests.py          18 اختباراً
│   └── management/commands/seed_site.py
├── templates/            القوالب (RTL)
├── static/css/site.css   كل التنسيقات في ملف واحد
└── scripts/smoke_test.py
```

## حدود معروفة

- أربع صفحات ثابتة. لا مدونة ولا صفحات تُنشأ من لوحة الإدارة (يمكن إضافتها).
- لا نسخة إنجليزية ولا مبدّل لغة.
- لا رفع صور من لوحة الإدارة (الشعار حالياً حرف واحد من اسم النشاط).
- الفخ يوقف الروبوتات الساذجة فقط، لا يوقف الرسائل البشرية المزعجة.
  لا يوجد حد لعدد الرسائل من نفس العنوان (Rate limiting).
- لا تحقق مزدوج (double opt-in) من صحة البريد، ولا CAPTCHA.
- تصميم واحد فقط، لا قوالب متعددة للاختيار بينها.
- لا تحسين تلقائي لمحركات البحث (sitemap، Schema، Open Graph).
