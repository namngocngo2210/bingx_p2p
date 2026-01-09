from django import forms
from .models import Account, Platform


MASKED_VALUE = "********"


class AccountForm(forms.ModelForm):
    class Meta:
        model = Account
        fields = ['platform', 'label', 'api_key', 'secret_key', 'is_active']
        widgets = {
            'platform': forms.Select(attrs={'class': 'form-input'}),
            'label': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Ví dụ: Acc BingX chính'}),
            'api_key': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'API Key'}),
            'secret_key': forms.PasswordInput(attrs={'class': 'form-input', 'placeholder': 'Secret Key', 'autocomplete': 'new-password'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-checkbox'}),
        }
        labels = {
            'platform': 'Sàn giao dịch',
            'label': 'Tên gợi nhớ',
            'api_key': 'API Key',
            'secret_key': 'Secret Key',
            'is_active': 'Kích hoạt',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['platform'].queryset = Platform.objects.filter(status='active')
        
        # Mask values when editing existing account
        if self.instance and self.instance.pk:
            self.fields['api_key'].initial = MASKED_VALUE
            self.fields['secret_key'].initial = MASKED_VALUE
            self.fields['api_key'].widget.attrs['placeholder'] = 'Để trống nếu không muốn thay đổi'
            self.fields['secret_key'].widget.attrs['placeholder'] = 'Để trống nếu không muốn thay đổi'
            self.fields['api_key'].required = False
            self.fields['secret_key'].required = False
