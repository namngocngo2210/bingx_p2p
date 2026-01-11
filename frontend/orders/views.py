from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .models import Order
from accounts.models import Account
import urllib.parse


@login_required
def order_list(request):
    """Danh sách orders với filter theo account"""
    # Lấy danh sách accounts của user
    accounts = list(Account.objects.filter(user=request.user, is_active=True).select_related('platform'))
    
    # Lấy account được chọn (mặc định là tất cả)
    selected_account_id = request.GET.get('account', '')
    selected_status = request.GET.get('status', '')
    search_query = request.GET.get('search', '').strip()
    
    # Thêm is_selected cho template
    for acc in accounts:
        acc.is_selected = str(acc.id) == selected_account_id
    
    # Status choices với is_selected
    status_choices = [(val, label, str(val) == selected_status) for val, label in Order.STATUS_CHOICES]
    
    # Query orders
    orders = Order.objects.select_related('account', 'account__platform')
    
    # Filter theo accounts của user
    user_account_ids = [acc.id for acc in accounts]
    orders = orders.filter(account_id__in=user_account_ids)
    
    # Filter theo account cụ thể
    if selected_account_id:
        orders = orders.filter(account_id=selected_account_id)
    
    # Filter theo status
    if selected_status:
        orders = orders.filter(status=selected_status)
    
    # Search theo mã lệnh
    if search_query:
        orders = orders.filter(exchange_order_id__icontains=search_query)
    
    # Sort by created_at_exchange descending
    orders = orders.order_by('-created_at_exchange', '-id')
    
    # Pagination
    from django.core.paginator import Paginator
    paginator = Paginator(orders, 20) # 20 orders per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    # Pre-format fields to match API logic
    for o in page_obj:
        o.formatted_price = '{:,.0f}'.format(o.price) if o.price else '0'
        o.formatted_amount_token = '{:,.2f}'.format(o.amount_token) if o.amount_token else '0'
        o.formatted_amount_fiat = '{:,.0f}'.format(o.amount_fiat) if o.amount_fiat else '0'
    
    context = {
        'page_obj': page_obj,
        'orders': page_obj, # Keep compatibility
        'accounts': accounts,
        'status_choices': status_choices,
    }
    return render(request, 'orders/list.html', context)


@login_required
def order_list_api(request):
    """API endpoint để refresh orders qua AJAX"""
    accounts = Account.objects.filter(user=request.user, is_active=True)
    user_account_ids = list(accounts.values_list('id', flat=True))
    
    selected_account_id = request.GET.get('account', '')
    selected_status = request.GET.get('status', '')
    
    orders = Order.objects.select_related('account', 'account__platform')
    orders = orders.filter(account_id__in=user_account_ids)
    
    if selected_account_id:
        orders = orders.filter(account_id=selected_account_id)
    if selected_status:
        orders = orders.filter(status=selected_status)
    
    # Sort descenting with stable tie-breaker
    orders = orders.order_by('-created_at_exchange', '-id')
    
    # Pagination for API (match standard view)
    from django.core.paginator import Paginator
    paginator = Paginator(orders, 20)
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    data = [{
        'id': str(o.id),
        'exchange_order_id': str(o.exchange_order_id),
        'account_label': o.account.label or 'Không tên',
        'platform': o.account.platform.name,
        'status': o.status,
        'status_display': o.get_status_display(),
        'status_color': o.status_color,
        'trade_type': o.trade_type,
        'trade_type_display': o.get_trade_type_display(),
        'asset': o.asset,
        'fiat_unit': o.fiat_unit,
        'price': '{:,.0f}'.format(o.price) if o.price else '0',
        'amount_token': '{:,.2f}'.format(o.amount_token) if o.amount_token else '0',
        'amount_fiat': '{:,.0f}'.format(o.amount_fiat) if o.amount_fiat else '0',
        'created_at_exchange': o.created_at_exchange.strftime('%d/%m/%Y %H:%M') if o.created_at_exchange else '',
    } for o in page_obj]
    
    return JsonResponse({'orders': data})


@login_required
def order_detail_api(request, order_no):
    """API endpoint gọi BingX để lấy chi tiết order realtime"""
    import time
    import hmac
    import hashlib
    import requests
    import json
    from accounts.encryption import decrypt_value
    
    # Tìm order trong DB để lấy account
    try:
        order = Order.objects.select_related('account', 'account__platform').get(exchange_order_id=order_no)
    except Order.DoesNotExist:
        return JsonResponse({'error': 'Order không tồn tại'}, status=404)
    
    # Kiểm tra quyền
    if order.account.user != request.user:
        return JsonResponse({'error': 'Không có quyền truy cập'}, status=403)
    
    account = order.account
    api_key = decrypt_value(account.api_key)
    secret_key = decrypt_value(account.secret_key)

    # Call BingX API
    base_url = 'https://open-api.bingx.com'
    endpoint = '/openApi/p2p/v1/order/detail'
    
    params = {
        'timestamp': int(time.time() * 1000),
        'orderNo': order_no,
    }
    
    # Sort và tạo signature
    sorted_keys = sorted(params.keys())
    params_str = "&".join([f"{k}={urllib.parse.quote(str(params[k]))}" for k in sorted_keys])
    sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
    
    url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
    headers = {'X-BX-APIKEY': api_key, 'Accept': 'application/json'}
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        # Keep raw text for debug (as string to avoid JS BigInt issues)
        raw_text = response.text
        data = response.json()
        
        if data.get('code') == 0:
            order_data = data.get('data', {})
            
            # Debug log for BUY orders (trade_type = 1)
            if order_data.get('tradeType') == 1:
                print(f"[DEBUG] BUY Order #{order_no} Raw Response: {raw_text}")
            
            # Xử lý payment info từ userPaymentMethods nếu có
            payment_info = order_data.get('paymentInfo', {}) or order_data.get('paymentMethod', {})
            user_payment_methods = order_data.get('userPaymentMethods', [])
            
            # Ưu tiên lấy từ userPaymentMethods (cấu trúc mới)
            if user_payment_methods:
                for method in user_payment_methods:
                    if method.get('name') == 'Bank Transfer (Vietnam)' or 'Bank Transfer' in method.get('name', ''):
                        fields = method.get('fields', [])
                        # Map fields
                        p_info = {}
                        for f in fields:
                            f_name = f.get('name', '').lower()
                            f_val = f.get('value', '')
                            if 'bank name' in f_name:
                                p_info['bankName'] = f_val
                                p_info['bankCode'] = f_val  # Dùng tên ngân hàng làm bankCode cho VietQR
                            elif 'bank account' in f_name:
                                p_info['accountNo'] = f_val
                            elif 'full name' in f_name or 'account name' in f_name:
                                p_info['accountName'] = f_val
                        
                        if p_info:
                            payment_info = p_info
                            break
            
            response_data = {
                'success': True,
                'raw_response': raw_text,  # Return as string to preserve BigInt precision
                'order': {
                    # IMPORTANT: Always use order_no from URL (string) - NOT from API response
                    # API may return it as int which causes JS BigInt precision loss
                    'orderNo': str(order_no),
                    'status': order_data.get('orderStatus', order.status),
                    'statusDisplay': dict(Order.STATUS_CHOICES).get(order_data.get('orderStatus', order.status), 'Unknown'),
                    'tradeType': order_data.get('tradeType', order.trade_type),
                    'tradeTypeDisplay': 'MUA' if order_data.get('tradeType', order.trade_type) == 1 else 'BÁN',
                    'asset': order_data.get('asset', order.asset),
                    'fiatUnit': order_data.get('fiatUnit', order.fiat_unit),
                    'price': str(order_data.get('price', order.price)),
                    'number': str(order_data.get('number', order.amount_token)),
                    'amount': str(order_data.get('amount', order.amount_fiat)),
                    'createTime': order_data.get('createTime', ''),
                    'paymentInfo': payment_info,
                    'buyerNickname': order_data.get('buyerInfo', {}).get('nickname', '') or order_data.get('buyerNickname', ''),
                    'buyerRealName': order_data.get('buyerInfo', {}).get('realName', ''),
                    'sellerNickname': order_data.get('sellerInfo', {}).get('nickname', '') or order_data.get('sellerNickname', ''),
                    'sellerRealName': order_data.get('sellerInfo', {}).get('realName', ''),
                    'remainingExpirySeconds': order_data.get('remainingOrderExpirySeconds', 0),
                    'expiryMinutes': order_data.get('expiryMinutes', 30),
                }
            }
            
            return JsonResponse(response_data)
        else:
            return JsonResponse({'error': data.get('msg', 'API error')}, status=400)
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def send_qr_api(request, order_no):
    """Gửi QR code vào chat theo flow: Download QR → Upload to BingX → Send IM"""
    import time
    import hmac
    import hashlib
    import requests
    import json
    from accounts.encryption import decrypt_value
def debug_order_api(request, order_no):
    """Debug API: Test order/detail and im/group/msgList"""
    import time
    import hmac
    import hashlib
    import requests
    from accounts.encryption import decrypt_value
    
    try:
        order = Order.objects.select_related('account').get(exchange_order_id=order_no)
    except Order.DoesNotExist:
        return JsonResponse({'error': 'Order not found in DB'}, status=404)
    
    if order.account.user != request.user:
        return JsonResponse({'error': 'Permission denied'}, status=403)
    
    account = order.account
    api_key = decrypt_value(account.api_key)
    secret_key = decrypt_value(account.secret_key)
    base_url = 'https://open-api.bingx.com'
    
    results = {}
    
    # Test 1: order/detail
    params1 = {'timestamp': int(time.time() * 1000), 'orderNo': order_no}
    sorted_keys1 = sorted(params1.keys())
    params_str1 = "&".join([f"{k}={params1[k]}" for k in sorted_keys1])
    sign1 = hmac.new(secret_key.encode(), params_str1.encode(), hashlib.sha256).hexdigest()
    url1 = f'{base_url}/openApi/p2p/v1/order/detail?{params_str1}&signature={sign1}'
    
    try:
        resp1 = requests.get(url1, headers={'X-BX-APIKEY': api_key}, timeout=10)
        data1 = resp1.json()
        results['order_detail'] = {
            'code': data1.get('code'),
            'msg': data1.get('msg'),
            'orderStatus': data1.get('data', {}).get('orderStatus') if data1.get('code') == 0 else None,
            'tradeType': data1.get('data', {}).get('tradeType') if data1.get('code') == 0 else None
        }
    except Exception as e:
        results['order_detail'] = {'error': str(e)}
    
    # Test 2: im/group/msgList without tradeType
    params2 = {'timestamp': int(time.time() * 1000), 'orderNo': order_no, 'count': 1, 'direction': 'backward'}
    sorted_keys2 = sorted(params2.keys())
    params_str2 = "&".join([f"{k}={params2[k]}" for k in sorted_keys2])
    sign2 = hmac.new(secret_key.encode(), params_str2.encode(), hashlib.sha256).hexdigest()
    url2 = f'{base_url}/openApi/p2p/v1/im/group/msgList?{params_str2}&signature={sign2}'
    
    try:
        resp2 = requests.get(url2, headers={'X-BX-APIKEY': api_key}, timeout=10)
        data2 = resp2.json()
        results['msgList_no_tradeType'] = {
            'code': data2.get('code'),
            'msg': data2.get('msg'),
        }
    except Exception as e:
        results['msgList_no_tradeType'] = {'error': str(e)}
    
    # Test 3: im/group/msgList with tradeType=1
    params3 = {'timestamp': int(time.time() * 1000), 'orderNo': order_no, 'count': 1, 'direction': 'backward', 'tradeType': 1}
    sorted_keys3 = sorted(params3.keys())
    params_str3 = "&".join([f"{k}={params3[k]}" for k in sorted_keys3])
    sign3 = hmac.new(secret_key.encode(), params_str3.encode(), hashlib.sha256).hexdigest()
    url3 = f'{base_url}/openApi/p2p/v1/im/group/msgList?{params_str3}&signature={sign3}'
    
    try:
        resp3 = requests.get(url3, headers={'X-BX-APIKEY': api_key}, timeout=10)
        data3 = resp3.json()
        results['msgList_tradeType1'] = {
            'code': data3.get('code'),
            'msg': data3.get('msg'),
        }
    except Exception as e:
        results['msgList_tradeType1'] = {'error': str(e)}
    
    # Test 4: im/group/msgList with tradeType=2
    params4 = {'timestamp': int(time.time() * 1000), 'orderNo': order_no, 'count': 1, 'direction': 'backward', 'tradeType': 2}
    sorted_keys4 = sorted(params4.keys())
    params_str4 = "&".join([f"{k}={params4[k]}" for k in sorted_keys4])
    sign4 = hmac.new(secret_key.encode(), params_str4.encode(), hashlib.sha256).hexdigest()
    url4 = f'{base_url}/openApi/p2p/v1/im/group/msgList?{params_str4}&signature={sign4}'
    
    try:
        resp4 = requests.get(url4, headers={'X-BX-APIKEY': api_key}, timeout=10)
        data4 = resp4.json()
        results['msgList_tradeType2'] = {
            'code': data4.get('code'),
            'msg': data4.get('msg'),
        }
    except Exception as e:
        results['msgList_tradeType2'] = {'error': str(e)}
    
    return JsonResponse(results)


@login_required
def confirm_order_api(request, order_no):
    """Xác nhận hoàn thành order (Buyer: Paid, Seller: Release)"""
    import time
    import hmac
    import hashlib
    import requests
    import json
    from accounts.encryption import decrypt_value
    from django.core.cache import cache
    
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    try:
        # Tìm order
        try:
            order = Order.objects.select_related('account').get(exchange_order_id=order_no)
        except Order.DoesNotExist:
            return JsonResponse({'error': 'Order not found'}, status=404)
            
        if order.account.user != request.user:
            return JsonResponse({'error': 'Permission denied'}, status=403)
            
        # Determine target status
        # Trade Type 1 (Buy) -> Action: Confirm Paid -> Status 4
        # Trade Type 2 (Sell) -> Action: Release -> Status 5
        target_status = 4 if order.trade_type == 1 else 5
            
        account = order.account
        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        # Call BingX API
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
        
        # Params
        params = {
            'timestamp': int(time.time() * 1000),
            'orderNo': order_no,
            'status': target_status
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={urllib.parse.quote(str(params[k]))}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
        headers = {'X-BX-APIKEY': api_key}
        
        # POST with query string params (common pattern in this integration)
        response = requests.post(url, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            # Clear cache
            cache_key = f'p2p_order_detail_{order_no}'
            cache.delete(cache_key)
            return JsonResponse({'success': True})
        else:
            return JsonResponse({'error': data.get('msg', 'API error')}, status=400)
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
def order_detail(request, pk):
    """Chi tiết order với thông tin chuyển khoản và QR code"""
    from django.shortcuts import get_object_or_404
    
    order = get_object_or_404(Order, pk=pk)
    
    # Kiểm tra quyền truy cập - order phải thuộc account của user
    if order.account.user != request.user:
        from django.http import Http404
        raise Http404("Order không tồn tại")
    
    # Lấy thông tin payment từ order
    payment_info = order.payment_method_info or {}
    buyer_info = order.buyer_info or {}
    seller_info = order.seller_info or {}
    
    # Tạo QR code data cho chuyển khoản (VietQR format)
    qr_data = None
    if order.status == 1 and order.trade_type == 2:  # Đang xử lý + SELL = cần chờ buyer chuyển tiền
        # Format: bank info từ payment_method_info
        bank_code = payment_info.get('bankCode', '')
        bank_account = payment_info.get('accountNo', '')
        account_name = payment_info.get('accountName', '')
        amount = int(order.amount_fiat)
        
        if bank_code and bank_account:
            # VietQR URL format
            qr_data = {
                'bank_code': bank_code,
                'bank_account': bank_account,
                'account_name': account_name,
                'amount': amount,
                'memo': f'Order {order.exchange_order_id}',
            }
    
    context = {
        'order': order,
        'payment_info': payment_info,
        'buyer_info': buyer_info,
        'seller_info': seller_info,
        'qr_data': qr_data,
    }
    return render(request, 'orders/detail.html', context)


@login_required
def confirm_order_api(request, order_no):
    """Xác nhận hoàn thành order (Buyer: Paid, Seller: Release)"""
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
        
    import time
    import hmac
    import hashlib
    import requests
    from accounts.encryption import decrypt_value
    from django.core.cache import cache
    
    try:
        # Tìm order
        try:
            order = Order.objects.select_related('account').get(exchange_order_id=order_no)
        except Order.DoesNotExist:
            return JsonResponse({'error': 'Order not found'}, status=404)
            
        if order.account.user != request.user:
            return JsonResponse({'error': 'Permission denied'}, status=403)
            
        # Determine target status and action based on documentation
        # Trade Type 1 (Buy) -> Action: 3 (Release/Complete - User Override)
        # ONLY support Buy orders as per user request
        if order.trade_type == 1:
            action = 3
        else:
             return JsonResponse({'error': 'Only BUY orders can be confirmed via this API'}, status=400)
            
        account = order.account
        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
        
        timestamp = int(time.time() * 1000)
        params = {
            'orderNo': int(order_no),
            'action': action,
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}'
        body_params = params.copy()
        body_params['signature'] = sign
        
        headers = {
            'X-BX-APIKEY': api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.post(url, json=body_params, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            # Sync latest status from API
            try:
                detail_endpoint = '/openApi/p2p/v1/order/detail'
                detail_params = {
                    'orderNo': int(order_no),
                    'timestamp': int(time.time() * 1000)
                }
                detail_params_str = "&".join([f"{k}={detail_params[k]}" for k in sorted(detail_params.keys())])
                detail_sign = hmac.new(secret_key.encode(), detail_params_str.encode(), hashlib.sha256).hexdigest()
                detail_url = f'{base_url}{detail_endpoint}?{detail_params_str}&signature={detail_sign}'
                
                detail_response = requests.get(detail_url, headers=headers, timeout=10)
                detail_data = detail_response.json()
                
                if detail_data.get('code') == 0:
                    new_status = detail_data.get('data', {}).get('orderStatus')
                    if new_status:
                        order.status = new_status
                        order.save()
            except Exception as e:
                # Log error but don't fail the main request since modification was successful
                print(f"Failed to sync status: {e}")
                # Fallback to Paid status if sync fails
                order.status = 4
                order.save()
            
            # Clear cache
            cache_key = f'p2p_order_detail_{order_no}'
            cache.delete(cache_key)
            return JsonResponse({'success': True})
        else:
            return JsonResponse({
                'error': data.get('msg', 'API error'),
                'debug': {
                    'step': 'modifyStatus',
                    'response': data,
                    'request_params': body_params,
                    'signing_str': params_str,
                    'signature_generated': sign
                }
            }, status=400)
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)


@login_required
@csrf_exempt
def modify_status_api(request, order_no, action):
    """
    API để thay đổi trạng thái order.
    action=2: Confirm Paid
    action=3: Release/Complete
    """
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    
    import time
    import hmac
    import hashlib
    import requests
    from accounts.encryption import decrypt_value
    
    try:
        # Validate action
        if action not in [2, 3]:
            return JsonResponse({'error': 'Invalid action. Use 2 (Confirm Paid) or 3 (Release)'}, status=400)
        
        # Tìm order
        try:
            order = Order.objects.select_related('account').get(exchange_order_id=order_no)
        except Order.DoesNotExist:
            return JsonResponse({'error': 'Order not found'}, status=404)
        
        if order.account.user != request.user:
            return JsonResponse({'error': 'Permission denied'}, status=403)
        
        account = order.account
        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
        
        timestamp = int(time.time() * 1000)
        params = {
            'orderNo': int(order_no),
            'action': action,
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}'
        body_params = params.copy()
        body_params['signature'] = sign
        
        headers = {
            'X-BX-APIKEY': api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.post(url, json=body_params, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            return JsonResponse({'success': True, 'message': f'Action {action} executed successfully'})
        else:
            return JsonResponse({'error': data.get('msg', 'API error')}, status=400)
            
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)
