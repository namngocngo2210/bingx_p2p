from django.views import View
from django.views.generic import ListView, CreateView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json
from .models import Advertisement
from accounts.models import Account

from django.contrib.auth.decorators import login_required

@login_required
def api_list(request):
    """API trả về danh sách quảng cáo dưới dạng JSON"""
    account_id = request.GET.get('account')
    search_query = request.GET.get('search', '').strip()
    
    ads = Advertisement.objects.filter(account__user=request.user).select_related('account')
    
    if account_id:
        ads = ads.filter(account_id=account_id)
    
    if search_query:
        ads = ads.filter(advert_no__icontains=search_query)
        
    ads = ads.order_by('-id')
    
    data = []
    for ad in ads:
        data.append({
            'id': ad.id,
            'advert_no': str(ad.advert_no),
            'account_label': ad.account.label,
            'trade_type': ad.trade_type,
            'trade_type_display': 'MUA' if ad.trade_type == 1 else 'BÁN',
            'price': ad.price,
            'price_formatted': '{:,.0f}'.format(ad.price) if ad.price else '0',
            'price_step': ad.price_step,
            'status': ad.status,
            'transaction_amount': ad.transaction_amount,
            'transaction_amount_formatted': '{:,.0f}'.format(ad.transaction_amount) if ad.transaction_amount else '0',
        })
        
    return JsonResponse({'success': True, 'ads': data})

class AdsUpdateStepView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            data = json.loads(request.body)
            new_step = data.get('step')
            if new_step is not None:
                ad = get_object_or_404(Advertisement, pk=pk)
                if ad.account.user != request.user:
                    return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
                
                ad.price_step = new_step
                ad.save()
                return JsonResponse({'success': True})
            return JsonResponse({'success': False, 'error': 'Invalid data'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

class AdsUpdateTradeTypeView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            data = json.loads(request.body)
            new_type = data.get('trade_type')
            if new_type in [1, 2]:
                ad = get_object_or_404(Advertisement, pk=pk)
                if ad.account.user != request.user:
                    return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
                
                ad.trade_type = new_type
                ad.save()
                return JsonResponse({'success': True})
            return JsonResponse({'success': False, 'error': 'Invalid data (must be 1 or 2)'})
        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

class AdsToggleStatusView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            ad = get_object_or_404(Advertisement, pk=pk)
            if ad.account.user != request.user:
                return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
            
            # Toggle logic: 1 (Active) <-> 0 (Stopped)
            ad.status = 0 if ad.status == 1 else 1
            ad.save()
            
            return JsonResponse({'success': True, 'new_status': ad.status})
        except Exception as e:
             return JsonResponse({'success': False, 'error': str(e)})



class AdsDeleteView(LoginRequiredMixin, View):
    def post(self, request, pk):
        try:
            ad = get_object_or_404(Advertisement, pk=pk)
            if ad.account.user != request.user:
                return JsonResponse({'success': False, 'error': 'Permission denied'}, status=403)
            
            ad.delete()
            return JsonResponse({'success': True})
        except Exception as e:
             return JsonResponse({'success': False, 'error': str(e)})

from django import forms

class AdvertisementForm(forms.ModelForm):
    class Meta:
        model = Advertisement
        fields = ['account', 'advert_no', 'trade_type', 'price_step']
        labels = {
            'account': 'Tài khoản',
            'advert_no': 'Mã quảng cáo (ID)',
            'trade_type': 'Loại giao dịch',
            'price_step': 'Bước trượt giá (Step)',
        }
        widgets = {
            'account': forms.Select(attrs={'class': 'form-select', 'style': 'width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;'}),
            'advert_no': forms.NumberInput(attrs={'class': 'form-control', 'style': 'width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;'}),
            'trade_type': forms.Select(attrs={'class': 'form-select', 'style': 'width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;'}),
            'price_step': forms.NumberInput(attrs={'class': 'form-control', 'style': 'width: 100%; padding: 8px; border: 1px solid #ddd; border-radius: 4px;', 'step': '1'}),
        }

class AdsListView(LoginRequiredMixin, ListView):
    model = Advertisement
    template_name = 'ads/list.html'
    context_object_name = 'ads'
    paginate_by = 20

    def get_template_names(self):
        # HTMX request -> return partial template only
        if self.request.headers.get('HX-Request'):
            return ['ads/_content.html']
        return [self.template_name]

    def get_queryset(self):
        queryset = super().get_queryset().select_related('account')
        account_id = self.request.GET.get('account')
        search_query = self.request.GET.get('search', '').strip()
        
        if account_id:
            queryset = queryset.filter(account_id=account_id)
        
        if search_query:
            queryset = queryset.filter(advert_no__icontains=search_query)
        
        return queryset.order_by('-id')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['accounts'] = Account.objects.filter(user=self.request.user)
        context['selected_account'] = self.request.GET.get('account')
        context['search_query'] = self.request.GET.get('search', '')
        context['form'] = AdvertisementForm()
        return context

from accounts.encryption import decrypt_value
from core.utils.bingx import BingXClient

class AdsCreateView(LoginRequiredMixin, CreateView):
    model = Advertisement
    template_name = 'ads/form.html'
    form_class = AdvertisementForm
    success_url = reverse_lazy('ads:list')

    def form_valid(self, form):
        account = form.cleaned_data['account']
        advert_no = form.cleaned_data['advert_no']
        
        # Set default values
        form.instance.status = 1 # Active by default logic
        form.instance.price = 0
        form.instance.transaction_amount = 0
        
        # Call API to fetch initial data
        try:
            # Decrypt API keys
            api_key = decrypt_value(account.api_key)
            secret_key = decrypt_value(account.secret_key)

            client = BingXClient(api_key, secret_key)
            info = client.get_ad_detail(advert_no)
            if info:
                form.instance.price = info['price']
                form.instance.transaction_amount = info['transaction_amount']
        except Exception as e:
            print(f"Failed to fetch ad info: {e}")

        self.object = form.save()

        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
             return JsonResponse({'success': True})
        
        return super().form_valid(form)

    def form_invalid(self, form):
        if self.request.headers.get('x-requested-with') == 'XMLHttpRequest':
            return JsonResponse({'success': False, 'errors': form.errors})
        return super().form_invalid(form)
