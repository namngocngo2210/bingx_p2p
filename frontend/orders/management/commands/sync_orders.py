"""
Management command để sync orders từ BingX API.
Chạy liên tục để cập nhật orders realtime.

Usage:
    python manage.py sync_orders --interval 30
"""
import time
import re
import hmac
import hashlib
import requests
from datetime import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.utils import timezone
from orders.models import Order, PendingRelease
from accounts.models import Account
from accounts.encryption import decrypt_value
from transactions.models import Transaction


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
        
        # Kiểm tra orders trong transactions sau khi sync xong
        self.check_orders_in_transactions()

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
        """Lưu/cập nhật orders vào database - lưu cả BUY (trade_type=1) và SELL (trade_type=2)"""
        for order_data in orders_data:
            try:
                exchange_order_id = int(
                    order_data.get('orderNo') or 
                    order_data.get('orderId') or 
                    order_data.get('id') or 0
                )
                if not exchange_order_id:
                    continue
                
                trade_type = int(order_data.get('tradeType') or 1)
                new_status = int(order_data.get('orderStatus') or order_data.get('status') or 1)
                
                # Kiểm tra order đã tồn tại chưa
                existing_order = Order.objects.filter(exchange_order_id=exchange_order_id).first()
                
                if existing_order:
                    # Luôn cập nhật status từ API
                    update_fields = []
                    if existing_order.status != new_status:
                        self.stdout.write(f'  - Order {exchange_order_id} status changed: {existing_order.status} -> {new_status}')
                    existing_order.status = new_status
                    update_fields.append('status')
                    
                    # Luôn cập nhật detail cho tất cả các lệnh BUY (theo yêu cầu user)
                    order_detail = self.fetch_order_detail(account, exchange_order_id)
                    if order_detail:
                        existing_order.order_detail = order_detail
                        update_fields.append('order_detail')
                        update_fields.append('updated_at')
                        existing_order.updated_at = timezone.now()
                    else:
                        self.stdout.write(self.style.WARNING(f'    - Không lấy được detail cho {exchange_order_id} (có thể bị rate limit)'))
                    
                    if update_fields:
                        existing_order.save(update_fields=update_fields)
                        self.stdout.write(f'  - Updated order {exchange_order_id} (fields: {update_fields})')
                else:
                    # Fetch order detail từ API cho order mới
                    order_detail = self.fetch_order_detail(account, exchange_order_id)
                    if not order_detail:
                        self.stdout.write(self.style.WARNING(f'    - Không lấy được detail cho order mới {exchange_order_id}'))
                    
                    # Tạo mới order
                    create_time = order_data.get('createTime') or order_data.get('createdTime')
                    created_at_exchange = None
                    if create_time:
                        if isinstance(create_time, (int, float, str)):
                            try:
                                created_at_exchange = datetime.fromtimestamp(int(create_time) / 1000, tz=timezone.utc)
                            except:
                                pass
                    
                    Order.objects.create(
                        exchange_order_id=exchange_order_id,
                        account=account,
                        status=new_status,
                        trade_type=trade_type,
                        asset=order_data.get('asset', 'USDT'),
                        fiat_unit=order_data.get('fiatUnit', 'VND'),
                        price=Decimal(str(order_data.get('price', 0))),
                        amount_token=Decimal(str(order_data.get('number') or order_data.get('amount', 0))),
                        amount_fiat=Decimal(str(order_data.get('totalAmount') or order_data.get('amount', 0))),
                        created_at_exchange=created_at_exchange,
                        buyer_info=order_data.get('buyerInfo', {}),
                        seller_info=order_data.get('sellerInfo', {}),
                        payment_method_info=order_data.get('paymentInfo') or order_data.get('paymentMethod', {}),
                        order_detail=order_detail,
                    )
                    self.stdout.write(self.style.SUCCESS(f'  + Created new order {exchange_order_id}'))
            except Exception as e:
                self.stdout.write(self.style.WARNING(f'    Lỗi lưu order: {e}'))

    def fetch_order_detail(self, account, order_no):
        """Gọi API để lấy chi tiết order"""
        try:
            api_key = decrypt_value(account.api_key)
            secret_key = decrypt_value(account.secret_key)
            
            base_url = 'https://open-api.bingx.com'
            endpoint = '/openApi/p2p/v1/order/detail'
            
            params = {
                'orderNo': str(order_no),
                'timestamp': int(time.time() * 1000),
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
                    return data.get('data', {})
                else:
                    self.stdout.write(self.style.WARNING(f'      API Error {order_no}: {data.get("msg")} (code: {data.get("code")})'))
            else:
                self.stdout.write(self.style.WARNING(f'      HTTP Error {order_no}: {response.status_code}'))
            
            return {}
        except Exception as e:
            self.stdout.write(self.style.WARNING(f'    Lỗi fetch order detail: {e}'))
            return {}

    def remove_accents(self, text):
        """Bỏ dấu tiếng Việt và chuẩn hóa text"""
        import unicodedata
        if not text:
            return ''
        # Xử lý riêng ký tự Đ/đ (không phải dấu combining)
        text = text.replace('Đ', 'D').replace('đ', 'd')
        # Normalize unicode và bỏ dấu
        nfkd = unicodedata.normalize('NFD', text)
        result = ''.join(c for c in nfkd if not unicodedata.combining(c))
        # Uppercase và bỏ khoảng trắng thừa
        return result.upper().strip()

    def get_payment_remarks(self, order):
        """Lấy Payment remarks từ order_detail"""
        if not order.order_detail:
            return None
        
        payment_methods = order.order_detail.get('userPaymentMethods', [])
        for method in payment_methods:
            fields = method.get('fields', [])
            for field in fields:
                if field.get('id') == 0 and field.get('name') == 'Payment remarks':
                    return field.get('value')
        return None

    def check_orders_in_transactions(self):
        """
        Kiểm tra các sell orders có status=4 có Payment remarks nằm trong content của transactions không.
        - Match theo Payment remarks (không dấu) từ order_detail
        - Nếu tổng số tiền transactions >= số tiền lệnh: thêm vào pending_releases
        - Nếu tổng số tiền transactions < số tiền lệnh: skip, chờ chuyển bổ sung
        """
        from decimal import Decimal
        from transactions.models import SystemConfig
        
        # Lấy config từ database
        sys_config = SystemConfig.objects.first()
        unlock_delay = sys_config.unlock_delay if sys_config and sys_config.unlock_delay else 60
        max_unlock_amount = sys_config.max_unlock_amount if sys_config and sys_config.max_unlock_amount else Decimal('0')
        
        self.stdout.write(f'Config: unlock_delay={unlock_delay}s, max_unlock_amount={max_unlock_amount:,.0f}')
        
        # Lấy 50 transactions gần nhất và chuẩn hóa content
        recent_transactions = list(Transaction.objects.all()[:50])
        
        # Lấy sell orders có status=4 (đã thanh toán, trade_type=2 là sell)
        sell_orders = Order.objects.filter(trade_type=2, status=4).select_related('account')
        sell_orders_list = list(sell_orders)
        
        self.stdout.write(f'Số sell orders có status=4: {len(sell_orders_list)}')
        
        matched_orders = []
        skipped_orders = []
        no_remarks_orders = []
        
        for order in sell_orders:
            order_code = str(order.exchange_order_id)
            
            # Lấy Payment remarks từ order_detail
            payment_remarks = self.get_payment_remarks(order)
            if not payment_remarks:
                no_remarks_orders.append(order)
                self.stdout.write(self.style.WARNING(f'  Order {order_code}: Không có Payment remarks trong order_detail'))
                continue
            
            # Chuẩn hóa Payment remarks (bỏ dấu)
            remarks_normalized = self.remove_accents(payment_remarks)
            self.stdout.write(f'  Order {order_code}: Payment remarks = "{payment_remarks}" -> "{remarks_normalized}"')
            
            # Kiểm tra max_unlock_amount
            if max_unlock_amount > 0 and order.amount_fiat > max_unlock_amount:
                self.stdout.write(self.style.WARNING(
                    f'    Số tiền {order.amount_fiat:,.0f} > max {max_unlock_amount:,.0f}. Skip auto-release.'
                ))
                continue
            
            # Tìm transactions có content chứa Payment remarks (không dấu)
            matching_txns = []
            for txn in recent_transactions:
                if txn.content:
                    content_normalized = self.remove_accents(txn.content)
                    if remarks_normalized in content_normalized:
                        matching_txns.append(txn)
            
            if not matching_txns:
                self.stdout.write(f'    Không tìm thấy transaction nào khớp')
                continue
            
            # Tính tổng số tiền của các transactions khớp
            total_txn_amount = sum(txn.amount for txn in matching_txns)
            order_amount = order.amount_fiat
            
            self.stdout.write(f'    Lệnh={order_amount:,.0f}, Transactions={total_txn_amount:,.0f} ({len(matching_txns)} giao dịch)')
            
            if total_txn_amount >= order_amount:
                # Đủ tiền -> thêm vào queue pending_releases
                existing_pending = PendingRelease.objects.filter(order=order).exists()
                if not existing_pending:
                    pending = PendingRelease.objects.create(order=order, delay=unlock_delay)
                    matched_orders.append(order)
                    self.stdout.write(self.style.SUCCESS(
                        f'    -> ĐỦ TIỀN. Insert pending_releases: id={pending.id}, order_id={order.id}, '
                        f'exchange_order_id={order_code}, delay={unlock_delay}s, created_at={pending.created_at}'
                    ))
                else:
                    self.stdout.write(f'    -> Đã có trong queue pending_releases, bỏ qua.')
            else:
                # Chưa đủ tiền -> skip
                skipped_orders.append(order)
                diff = order_amount - total_txn_amount
                self.stdout.write(self.style.WARNING(f'    -> THIẾU {diff:,.0f}. Skip, chờ chuyển bổ sung.'))
        
        self.stdout.write(f'Tổng: {len(matched_orders)} orders thêm vào queue, {len(skipped_orders)} orders chờ bổ sung, {len(no_remarks_orders)} orders không có remarks')
        return matched_orders

    def call_modify_status(self, order, action):
        """
        Gọi BingX API modifyStatus cho order.
        action=3: Release/Complete
        """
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
            
            # Sort và tạo signature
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
                self.stdout.write(self.style.SUCCESS(f'    ModifyStatus thành công cho order {order.exchange_order_id}'))
            else:
                self.stdout.write(self.style.ERROR(f'    ModifyStatus lỗi: {data.get("msg")}'))
                
        except Exception as e:
            self.stdout.write(self.style.ERROR(f'    Lỗi gọi modifyStatus: {e}'))
