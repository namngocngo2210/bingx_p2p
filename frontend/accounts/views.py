from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Account
from .forms import AccountForm, MASKED_VALUE
from .encryption import encrypt_value, decrypt_value
from transactions.models import SystemConfig
from transactions.forms import SystemConfigForm


@login_required
def account_list(request):
    """Danh sách accounts của user và cấu hình hệ thống"""
    # System Config Handling
    sys_config, _ = SystemConfig.objects.get_or_create(user=request.user)
    
    if request.method == 'POST' and 'save_config' in request.POST:
        config_form = SystemConfigForm(request.POST, instance=sys_config)
        if config_form.is_valid():
            config_form.save()
            messages.success(request, 'Cập nhật cấu hình hệ thống thành công!')
            return redirect('accounts:list')
    else:
        config_form = SystemConfigForm(instance=sys_config)

    accounts = Account.objects.filter(user=request.user).select_related('platform')
    
    context = {
        'accounts': accounts,
        'config_form': config_form
    }
    return render(request, 'accounts/list.html', context)


@login_required
def account_create(request):
    """Tạo account mới"""
    if request.method == 'POST':
        form = AccountForm(request.POST)
        if form.is_valid():
            account = form.save(commit=False)
            account.user = request.user
            # Encrypt API keys before saving
            account.api_key = encrypt_value(form.cleaned_data['api_key'])
            account.secret_key = encrypt_value(form.cleaned_data['secret_key'])
            account.save()
            messages.success(request, 'Thêm tài khoản thành công!')
            return redirect('accounts:list')
    else:
        form = AccountForm()
    return render(request, 'accounts/form.html', {'form': form, 'title': 'Thêm tài khoản'})


@login_required
def account_edit(request, pk):
    """Sửa account"""
    account = get_object_or_404(Account, pk=pk, user=request.user)
    if request.method == 'POST':
        form = AccountForm(request.POST, instance=account)
        if form.is_valid():
            account = form.save(commit=False)
            
            # Only encrypt and update if user entered new value (not masked)
            new_api_key = form.cleaned_data.get('api_key', '')
            new_secret_key = form.cleaned_data.get('secret_key', '')
            
            if new_api_key and new_api_key != MASKED_VALUE:
                account.api_key = encrypt_value(new_api_key)
            
            if new_secret_key and new_secret_key != MASKED_VALUE:
                account.secret_key = encrypt_value(new_secret_key)
            
            account.save()
            messages.success(request, 'Cập nhật thành công!')
            return redirect('accounts:list')
    else:
        form = AccountForm(instance=account)
    return render(request, 'accounts/form.html', {'form': form, 'title': 'Sửa tài khoản'})


@login_required
def account_delete(request, pk):
    """Xóa account"""
    account = get_object_or_404(Account, pk=pk, user=request.user)
    if request.method == 'POST':
        account.delete()
        messages.success(request, 'Đã xóa tài khoản!')
        return redirect('accounts:list')
    return render(request, 'accounts/delete.html', {'account': account})
