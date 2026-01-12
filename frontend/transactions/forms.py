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
    unlock_delay = forms.IntegerField(
        widget=forms.NumberInput(attrs={'class': 'form-input', 'placeholder': '60', 'min': '0'}),
        label="Thời gian mở khóa (giây)",
        required=False,
        initial=60,
        help_text="Delay trước khi tự động release order"
    )
    max_unlock_amount = forms.DecimalField(
        widget=forms.NumberInput(attrs={'class': 'form-input', 'placeholder': '0', 'min': '0'}),
        label="Số tiền tối đa mở khóa (VND)",
        required=False,
        initial=0,
        help_text="0 = không giới hạn"
    )

    class Meta:
        model = SystemConfig
        fields = ['url_transaction', 'prefix_content', 'unlock_delay', 'max_unlock_amount']

