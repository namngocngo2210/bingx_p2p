"""
Management command để xử lý các pending releases sau delay.
Quét các pending chưa xử lý và gọi modifyStatus nếu đã đủ thời gian delay.

Usage:
    python manage.py process_pending_releases --interval 10
"""
import time
import hmac
import hashlib
import requests
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from orders.models import Order, PendingRelease
from accounts.encryption import decrypt_value


class Command(BaseCommand):
    help = 'Xử lý các pending releases sau delay'

    def add_arguments(self, parser):
        parser.add_argument(
            '--interval',
            type=int,
            default=10,
            help='Khoảng thời gian giữa các lần quét (giây)'
        )
        parser.add_argument(
            '--once',
            action='store_true',
            help='Chỉ chạy một lần rồi thoát'
        )

    def handle(self, *args, **options):
        interval = options['interval']
        once = options['once']
        
        self.stdout.write(self.style.SUCCESS(f'Bắt đầu xử lý pending releases (interval: {interval}s)'))
        
        while True:
            try:
                self.process_pending()
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Lỗi: {e}'))
            
            if once:
                break
                
            time.sleep(interval)

    def process_pending(self):
        """Xử lý các pending đã đủ thời gian delay"""
        now = timezone.now()
        
        # Lấy các pending chưa xử lý
        pendings = PendingRelease.objects.filter(is_processed=False).select_related('order', 'order__account')
        
        processed_count = 0
        
        for pending in pendings:
            # Tính thời gian đã trôi qua
            elapsed = (now - pending.created_at).total_seconds()
            
            if elapsed >= pending.delay:
                # Đã đủ delay -> xử lý
                self.stdout.write(f'Processing order {pending.order.exchange_order_id} (elapsed: {elapsed:.0f}s)')
                
                success = self.call_modify_status(pending.order, action=3)
                
                # Đánh dấu đã xử lý
                pending.is_processed = True
                pending.processed_at = now
                pending.save()
                
                if success:
                    processed_count += 1
            else:
                remaining = pending.delay - elapsed
                self.stdout.write(f'Order {pending.order.exchange_order_id}: còn {remaining:.0f}s')
        
        if processed_count > 0:
            self.stdout.write(self.style.SUCCESS(f'Đã xử lý {processed_count} orders'))

    def call_modify_status(self, order, action):
        """Gọi BingX API modifyStatus"""
        try:
            api_key = decrypt_value(order.account.api_key)
            secret_key = decrypt_value(order.account.secret_key)
            
            base_url = 'https://open-api.bingx.com'
            endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
            
            timestamp = int(time.time() * 1000)
            params = {
                'orderNo': int(order.exchange_order_id),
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
                self.stdout.write(self.style.SUCCESS(f'  Release thành công: {order.exchange_order_id}'))
                return True
            else:
                self.stdout.write(self.style.ERROR(f'  Lỗi API: {data.get("msg")}'))
                return False
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'  Lỗi: {e}'))
            return False
