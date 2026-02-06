from rest_framework import serializers
from .models import Advertisement
from accounts.serializers import AccountSerializer


class AdvertisementSerializer(serializers.ModelSerializer):
    account_label = serializers.CharField(source='account.label', read_only=True)
    trade_type_display = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    price_formatted = serializers.SerializerMethodField()
    transaction_amount_formatted = serializers.SerializerMethodField()
    
    # Fix JS precision loss for BigInteger
    advert_no = serializers.CharField()

    
    class Meta:
        model = Advertisement
        fields = [
            'id', 'advert_no', 'account', 'account_label',
            'trade_type', 'trade_type_display',
            'price', 'price_formatted', 'price_step',
            'transaction_amount', 'transaction_amount_formatted',
            'status', 'status_display',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'price', 'transaction_amount', 'created_at', 'updated_at']
    
    def get_trade_type_display(self, obj):
        return 'MUA' if obj.trade_type == 1 else 'BÁN'
    
    def get_status_display(self, obj):
        return 'Hoạt động' if obj.status == 1 else 'Tắt'
    
    def get_price_formatted(self, obj):
        return '{:,.0f}'.format(obj.price) if obj.price else '0'
    
    def get_transaction_amount_formatted(self, obj):
        return '{:,.0f}'.format(obj.transaction_amount) if obj.transaction_amount else '0'


class AdvertisementCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating advertisement"""
    
    class Meta:
        model = Advertisement
        fields = ['account', 'advert_no', 'trade_type', 'price_step']
    
    def create(self, validated_data):
        from accounts.encryption import decrypt_value
        from core.utils.bingx import BingXClient
        
        # Set default values
        validated_data['status'] = 1
        validated_data['price'] = 0
        validated_data['transaction_amount'] = 0
        
        account = validated_data['account']
        advert_no = validated_data['advert_no']
        
        # Fetch initial data from BingX API
        try:
            api_key = decrypt_value(account.api_key)
            secret_key = decrypt_value(account.secret_key)
            client = BingXClient(api_key, secret_key)
            info = client.get_ad_detail(advert_no)
            if info:
                validated_data['price'] = info.get('price', 0)
                validated_data['transaction_amount'] = info.get('transaction_amount', 0)
        except Exception as e:
            print(f"Failed to fetch ad info: {e}")
        
        return super().create(validated_data)
