"""
Management command để sync orders từ BingX API.
Chạy liên tục để cập nhật orders realtime.

Usage:
    python manage.py sync_orders --interval 30
"""
import time
import hmac
import hashlib
import requests
from datetime import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from orders.models import Order
from accounts.models import Account
from accounts.encryption import decrypt_value


class Command(BaseCommand):
    help = 'Sync orders từ BingX API'

    def add_arguments(self, parser):
        parser.add_argument(
            '--interval',
            type=int,
            default=30,
            help='Khoảng thời gian giữa các lần sync (giây)'
        )
        parser.add_argument(
            '--once',
            action='store_true',
            help='Chỉ chạy một lần rồi thoát'
        )

    def handle(self, *args, **options):
        interval = options['interval']
        once = options['once']
        
        self.stdout.write(self.style.SUCCESS(f'Bắt đầu sync orders (interval: {interval}s)'))
        
        while True:
            try:
                self.sync_all_accounts()
            except Exception as e:
                self.stdout.write(self.style.ERROR(f'Lỗi sync: {e}'))
            
            if once:
                break
                
            self.stdout.write(f'Đợi {interval}s trước lần sync tiếp theo...')
            time.sleep(interval)

    def sync_all_accounts(self):
        """Sync orders cho tất cả accounts active"""
        accounts = Account.objects.filter(is_active=True).select_related('platform')
        
        for account in accounts:
            if account.platform.code == 'BINGX':
                self.sync_bingx_orders(account)

    def get_sign(self, api_secret: str, payload: str) -> str:
        """
        Tạo HMAC SHA256 signature theo BingX official sample code.
        
        Args:
            api_secret: API Secret Key
            payload: Query string đã sorted theo alphabet
        Returns:
            Signature hex string
        """
        signature = hmac.new(
            api_secret.encode("utf-8"), 
            payload.encode("utf-8"), 
            digestmod=hashlib.sha256
        ).hexdigest()
        return signature

    def prepare_params(self, params_map: dict) -> str:
        """
        Sort params theo alphabet và tạo query string.
        Theo BingX docs: sort keys alphabetically (a-z)
        """
        sorted_keys = sorted(params_map.keys())
        params_str = "&".join([f"{k}={params_map[k]}" for k in sorted_keys])
        return params_str

    def sync_bingx_orders(self, account):
        """Sync orders từ BingX Merchant API"""
        try:
            api_key = decrypt_value(account.api_key)
            secret_key = decrypt_value(account.secret_key)
            
            base_url = 'https://open-api.bingx.com'
            endpoint = '/openApi/p2p/v1/merchant/order/list'
            
            total_synced = 0
            
            # pageId=0 (zero-indexed)
            params = {
                'timestamp': int(time.time() * 1000),
                'pageId': 0,
                'pageSize': 100,
            }
            
            params_str = self.prepare_params(params)
            sign = self.get_sign(secret_key, params_str)
            url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
            
            headers = {
                'X-BX-APIKEY': api_key,
                'Accept': 'application/json',
            }
            
            response = requests.get(url, headers=headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    orders = data.get('data', {}).get('result', [])
                    if orders:
                        self.save_orders(account, orders)
                        total_synced += len(orders)
            
            if total_synced > 0:
                self.stdout.write(f'  [{account.label}] Synced {total_synced} orders')
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'  Lỗi sync {account.label}: {e}'))

    def save_orders(self, account, orders_data):
        """Lưu/cập nhật orders vào database"""
        for order_data in orders_data:
            try:
                exchange_order_id = int(
                    order_data.get('orderNo') or 
                    order_data.get('orderId') or 
                    order_data.get('id') or 0
                )
                if not exchange_order_id:
                    continue
                
                create_time = order_data.get('createTime') or order_data.get('createdTime')
                created_at_exchange = None
                if create_time:
                    if isinstance(create_time, (int, float)):
                        created_at_exchange = datetime.fromtimestamp(
                            create_time / 1000, tz=timezone.utc
                        )
                
                defaults = {
                    'account': account,
                    'status': int(order_data.get('orderStatus') or order_data.get('status') or 1),
                    'trade_type': int(order_data.get('tradeType') or 1),
                    'asset': order_data.get('asset', 'USDT'),
                    'fiat_unit': order_data.get('fiatUnit', 'VND'),
                    'price': Decimal(str(order_data.get('price', 0))),
                    'amount_token': Decimal(str(order_data.get('number') or order_data.get('amount', 0))),
                    'amount_fiat': Decimal(str(order_data.get('totalAmount') or order_data.get('amount', 0))),
                    'created_at_exchange': created_at_exchange,
                    'buyer_info': order_data.get('buyerInfo', {}),
                    'seller_info': order_data.get('sellerInfo', {}),
                    'payment_method_info': order_data.get('paymentInfo') or order_data.get('paymentMethod', {}),
                }
                
                Order.objects.update_or_create(
                    exchange_order_id=exchange_order_id,
                    defaults=defaults
                )
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'    Lỗi lưu order: {e}'))
