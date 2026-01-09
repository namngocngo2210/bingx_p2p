from django import forms
from .models import SystemConfig

class SystemConfigForm(forms.ModelForm):
    url_transaction = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'https://script.google.com/...'}),
        label="URL Transaction (Google Script)",
        required=False
    )
    prefix_content = forms.CharField(
        widget=forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'GD'}),
        label="Prefix nội dung chuyển khoản",
        required=False,
        help_text="Tiền tố để nhận diện giao dịch tự động"
    )

    class Meta:
        model = SystemConfig
        fields = ['url_transaction', 'prefix_content']
