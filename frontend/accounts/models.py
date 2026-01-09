from django.db import models
from django.contrib.auth.models import User


class Platform(models.Model):
    """Các sàn giao dịch (BingX, Binance...)"""
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, unique=True)
    status = models.CharField(max_length=20, default='active')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'platforms'
        managed = False  # Bảng đã tạo từ SQL migrations

    def __str__(self):
        return self.name


class Account(models.Model):
    """API Keys kết nối sàn của user"""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='accounts')
    platform = models.ForeignKey(Platform, on_delete=models.CASCADE)
    api_key = models.TextField()
    secret_key = models.TextField()
    label = models.CharField(max_length=255, blank=True, null=True)
    config = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'accounts'
        managed = False  # Bảng đã tạo từ SQL migrations
        unique_together = ['user', 'platform', 'label']

    def __str__(self):
        return f"{self.label or 'Account'} - {self.platform.name}"
