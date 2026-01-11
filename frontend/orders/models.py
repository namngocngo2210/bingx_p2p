from django.db import models
from accounts.models import Account


class Order(models.Model):
    """Đơn hàng P2P đồng bộ từ sàn"""
    
    STATUS_CHOICES = [
        (1, 'Đang xử lý'),
        (2, 'Người dùng hủy'),
        (3, 'Hết thời gian'),
        (4, 'Đã thanh toán'),
        (5, 'Hoàn thành'),
        (6, 'Khiếu nại'),
    ]
    
    TRADE_TYPE_CHOICES = [
        (1, 'MUA'),
        (2, 'BÁN'),
    ]
    
    exchange_order_id = models.BigIntegerField(unique=True)
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='orders')
    status = models.IntegerField(choices=STATUS_CHOICES, default=1)
    trade_type = models.IntegerField(choices=TRADE_TYPE_CHOICES)
    asset = models.CharField(max_length=20)
    fiat_unit = models.CharField(max_length=10)
    price = models.DecimalField(max_digits=20, decimal_places=8)
    amount_token = models.DecimalField(max_digits=20, decimal_places=8)
    amount_fiat = models.DecimalField(max_digits=20, decimal_places=2)
    created_at_exchange = models.DateTimeField(null=True, blank=True)
    buyer_info = models.JSONField(default=dict, blank=True)
    seller_info = models.JSONField(default=dict, blank=True)
    payment_method_info = models.JSONField(default=dict, blank=True)
    order_detail = models.JSONField(default=dict, blank=True, help_text='Full order detail from API')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'orders'
        managed = False
        ordering = ['-created_at_exchange']

    def __str__(self):
        return f"#{self.exchange_order_id} - {self.get_trade_type_display()}"
    
    @property
    def status_color(self):
        """CSS class cho badge status"""
        colors = {
            1: 'warning',   # Đang xử lý
            2: 'muted',     # Người dùng hủy
            3: 'muted',     # Hết thời gian
            4: 'info',      # Đã thanh toán
            5: 'success',   # Hoàn thành
            6: 'danger',    # Khiếu nại
        }
        return colors.get(self.status, 'muted')


class PendingRelease(models.Model):
    """Queue các order chờ xử lý release sau delay"""
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='pending_releases')
    delay = models.IntegerField(default=60, help_text='Delay tính bằng giây')
    is_processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'pending_releases'
        managed = False
        ordering = ['created_at']

    def __str__(self):
        return f"Pending #{self.order.exchange_order_id}"
