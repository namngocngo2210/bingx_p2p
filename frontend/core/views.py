"""
Dashboard views với API BingX realtime
"""
from django.shortcuts import render
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from accounts.models import Account
from accounts.encryption import decrypt_value
import time
import hmac
import hashlib
import requests
from datetime import datetime, timedelta
import pytz


@login_required
def dashboard_view(request):
    """Dashboard page với account selector"""
    accounts = Account.objects.filter(user=request.user, is_active=True).select_related('platform')
    context = {'accounts': list(accounts)}
    
    # HTMX request -> return partial template only
    if request.headers.get('HX-Request'):
        return render(request, 'dashboard/_content.html', context)
    
    return render(request, 'dashboard.html', context)


@login_required
def dashboard_api(request):
    """API lấy KPI theo account từ BingX order/list"""
    account_id = request.GET.get('account_id')
    
    if not account_id:
        return JsonResponse({'error': 'Chưa chọn account'}, status=400)
    
    try:
        account = Account.objects.get(pk=account_id, user=request.user, is_active=True)
    except Account.DoesNotExist:
        return JsonResponse({'error': 'Account không tồn tại'}, status=404)
    
    api_key = decrypt_value(account.api_key)
    secret_key = decrypt_value(account.secret_key)
    
    # Get today start (UTC+7)
    tz = pytz.timezone('Asia/Ho_Chi_Minh')
    now = datetime.now(tz)
    start_of_day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    start_of_day_ms = int(start_of_day.timestamp() * 1000)
    
    # Init KPIs
    kpi = {
        'buy_total': 0,
        'buy_done': 0,
        'buy_cancel': 0,
        'buy_usdt': 0.0,
        'buy_volume': 0.0,  # price * number
        'sell_total': 0,
        'sell_done': 0,
        'sell_cancel': 0,
        'sell_usdt': 0.0,
        'sell_volume': 0.0,
    }
    
    # Fetch orders from BingX - type=5 (completed only)
    base_url = 'https://open-api.bingx.com'
    endpoint = '/openApi/p2p/v1/merchant/order/list'
    page_id = 0
    page_size = 50
    
    while True:
        params = {
            'type': 5,  # completed orders only
            'pageId': page_id,
            'pageSize': page_size,
            'timestamp': int(time.time() * 1000)
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
        headers = {'X-BX-APIKEY': api_key}
        
        try:
            response = requests.get(url, headers=headers, timeout=10)
            data = response.json()
            
            # Debug: Log raw response
            print(f"[DEBUG] Dashboard API - Page {page_id}")
            print(f"[DEBUG] Response code: {data.get('code')}, msg: {data.get('msg')}")
            print(f"[DEBUG] Orders count: {len(data.get('data', {}).get('result', []))}")
            
            if data.get('code') != 0:
                print(f"[DEBUG] API Error: {data}")
                return JsonResponse({'error': data.get('msg', 'API error')}, status=400)
            
            orders = data.get('data', {}).get('result', [])
            if not orders:
                print(f"[DEBUG] No more orders, breaking loop")
                break
            
            should_stop = False
            orders_processed = 0
            orders_skipped = 0
            
            for idx, order in enumerate(orders):
                create_time_raw = order.get('createTime', 0)
                
                # Debug first 3 orders
                if idx < 3:
                    print(f"[DEBUG] Order {idx}: createTime={create_time_raw}, tradeType={order.get('tradeType')}, number={order.get('number')}")
                
                # Parse createTime - có thể là timestamp (int/str) hoặc date string
                try:
                    if isinstance(create_time_raw, (int, float)):
                        create_time_ms = int(create_time_raw)
                    elif isinstance(create_time_raw, str):
                        if create_time_raw.isdigit():
                            create_time_ms = int(create_time_raw)
                        else:
                            # Parse date string like "Sun Jan 11 13:22:12 CST 2026"
                            # Format: "%a %b %d %H:%M:%S %Z %Y"
                            # Note: CST = China Standard Time (UTC+8) in BingX context
                            clean_str = create_time_raw.replace('CST', '').strip()
                            parsed_dt = datetime.strptime(clean_str, "%a %b %d %H:%M:%S %Y")
                            # Assume CST = UTC+8, convert to UTC+7 for comparison
                            parsed_dt = parsed_dt.replace(tzinfo=pytz.timezone('Asia/Shanghai'))
                            create_time_ms = int(parsed_dt.timestamp() * 1000)
                    else:
                        create_time_ms = 0
                except Exception as e:
                    print(f"[DEBUG] Parse error for createTime={create_time_raw}: {e}")
                    create_time_ms = 0
                    create_time_ms = 0
                
                # Debug: compare times
                if idx < 3:
                    print(f"[DEBUG] Order {idx}: parsed_ms={create_time_ms}, start_of_day_ms={start_of_day_ms}, is_today={create_time_ms >= start_of_day_ms}")
                
                # Check if order is before today
                if create_time_ms < start_of_day_ms:
                    orders_skipped += 1
                    if orders_skipped == 1:
                        print(f"[DEBUG] First skipped order: createTime={create_time_raw}, parsed={create_time_ms}")
                    should_stop = True
                    break
                
                trade_type = order.get('tradeType')  # 1=BUY, 2=SELL
                number = float(order.get('number', 0))
                price = float(order.get('price', 0))
                
                if trade_type == 1:  # BUY
                    kpi['buy_total'] += 1
                    kpi['buy_done'] += 1
                    kpi['buy_usdt'] += number
                    kpi['buy_volume'] += number * price
                elif trade_type == 2:  # SELL
                    kpi['sell_total'] += 1
                    kpi['sell_done'] += 1
                    kpi['sell_usdt'] += number
                    kpi['sell_volume'] += number * price
            
            if should_stop or len(orders) < page_size:
                break
            
            page_id += 1
            if page_id > 100:  # Safety limit
                break
                
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)
    
    # Calculate avg prices
    buy_avg_price = kpi['buy_volume'] / kpi['buy_usdt'] if kpi['buy_usdt'] > 0 else 0
    sell_avg_price = kpi['sell_volume'] / kpi['sell_usdt'] if kpi['sell_usdt'] > 0 else 0
    
    context = {
        'buy': {
            'total': kpi['buy_total'],
            'done': kpi['buy_done'],
            'cancel': kpi['buy_cancel'],
            'usdt': round(kpi['buy_usdt'], 2),
            'avg_price': round(buy_avg_price, 0),
        },
        'sell': {
            'total': kpi['sell_total'],
            'done': kpi['sell_done'],
            'cancel': kpi['sell_cancel'],
            'usdt': round(kpi['sell_usdt'], 2),
            'avg_price': round(sell_avg_price, 0),
        },
        'total_usdt': round(kpi['buy_usdt'] + kpi['sell_usdt'], 2),
        'price_diff': round(sell_avg_price - buy_avg_price, 0),
    }
    
    # HTMX request -> return HTML partial
    if request.headers.get('HX-Request'):
        return render(request, 'dashboard/_stats.html', context)
    
    # Regular API call -> return JSON
    return JsonResponse({
        'success': True,
        **context
    })
