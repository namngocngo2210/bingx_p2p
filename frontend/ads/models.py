from django.db import models
from accounts.models import Account


class Advertisement(models.Model):
    """Quảng cáo P2P của merchant"""
    
    STATUS_CHOICES = [
        (1, 'Hoạt động'),
        (0, 'Tắt'),
    ]
    
    TRADE_TYPE_CHOICES = [
        (1, 'MUA'),
        (2, 'BÁN'),
    ]
    
    advert_no = models.BigIntegerField(unique=True)
    account = models.ForeignKey(Account, on_delete=models.CASCADE, related_name='advertisements')
    trade_type = models.IntegerField(choices=TRADE_TYPE_CHOICES)
    price = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    price_step = models.DecimalField(max_digits=20, decimal_places=2, default=0, help_text='Bước trượt giá (Step)')
    transaction_amount = models.DecimalField(max_digits=20, decimal_places=8, default=0, help_text='Số lượng giao dịch (Coin)')
    status = models.IntegerField(choices=STATUS_CHOICES, default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'advertisements'
        managed = False
        ordering = ['-created_at']

    def __str__(self):
        return f"#{self.advert_no} - {self.get_trade_type_display()}"
    
    @property
    def status_color(self):
        """CSS class cho badge status"""
        return 'success' if self.status == 1 else 'muted'
