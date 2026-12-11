"""نموذج التواصل: تحقق كامل + فخ للرسائل الآلية (honeypot)."""
from django import forms

from .models import ContactMessage

HONEYPOT_FIELD = "website_url"


class ContactForm(forms.ModelForm):
    """حقل مخفي لا يراه الإنسان؛ إن امتلأ فالمرسل روبوت."""

    website_url = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            "class": "hp-field",
            "tabindex": "-1",
            "autocomplete": "off",
            "aria-hidden": "true",
        }),
        label="",
    )

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control",
                                           "placeholder": "اسمك الكامل",
                                           "autocomplete": "name"}),
            "email": forms.EmailInput(attrs={"class": "form-control",
                                             "placeholder": "you@example.com",
                                             "autocomplete": "email"}),
            "phone": forms.TextInput(attrs={"class": "form-control",
                                            "placeholder": "01xxxxxxxxx (اختياري)",
                                            "autocomplete": "tel"}),
            "subject": forms.TextInput(attrs={"class": "form-control",
                                              "placeholder": "موضوع الرسالة"}),
            "message": forms.Textarea(attrs={"class": "form-control", "rows": 6,
                                             "placeholder": "اكتب تفاصيل طلبك هنا"}),
        }
        error_messages = {
            "name": {"required": "اكتب اسمك حتى نعرف من نرد عليه."},
            "email": {"required": "نحتاج بريدك الإلكتروني للرد عليك.",
                      "invalid": "صيغة البريد غير صحيحة، مثال: name@example.com"},
            "message": {"required": "اكتب نص الرسالة."},
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].required = False
        self.fields["subject"].required = False

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if len(name) < 2:
            raise forms.ValidationError("الاسم قصير جداً.")
        return name

    def clean_message(self):
        message = self.cleaned_data["message"].strip()
        if len(message) < 10:
            raise forms.ValidationError("الرسالة قصيرة جداً، اكتب 10 أحرف على الأقل.")
        return message

    def is_spam(self) -> bool:
        """صحيح إذا امتلأ حقل الفخ."""
        return bool(self.data.get(HONEYPOT_FIELD, "").strip())
