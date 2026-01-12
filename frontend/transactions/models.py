from django.db import models
from django.contrib.auth.models import User
from orders.models import Order

class SystemConfig(models.Model):
    """Cấu hình hệ thống lưu URL transaction và prefix"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='system_configs')
    url_transaction = models.TextField(null=True, blank=True)
    prefix_content = models.CharField(max_length=50, null=True, blank=True)
    unlock_delay = models.IntegerField(default=60, help_text='Thời gian delay trước khi release (giây)')
    max_unlock_amount = models.DecimalField(max_digits=20, decimal_places=2, default=0, help_text='Số tiền tối đa để tự động release (0=không giới hạn)')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'system_config'
        managed = False

    def __str__(self):
        return f"Config for {self.user.username}"


class Transaction(models.Model):
    """Lịch sử giao dịch ngân hàng"""
    TRANSACTION_TYPE_CHOICES = [
        ('IN', 'Tiền vào'),
        ('OUT', 'Tiền ra'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='transactions')
    transaction_id = models.CharField(max_length=100, unique=True)
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    transaction_type = models.CharField(max_length=10, choices=TRANSACTION_TYPE_CHOICES)
    content = models.TextField(null=True, blank=True)
    order = models.ForeignKey(Order, on_delete=models.SET_NULL, null=True, blank=True, related_name='transactions')
    bank_account_number = models.CharField(max_length=50, null=True, blank=True)
    transaction_date = models.DateTimeField()
    is_processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'transactions'
        managed = False
        ordering = ['-transaction_date']

    def __str__(self):
        return f"{self.transaction_id} - {self.amount}"
