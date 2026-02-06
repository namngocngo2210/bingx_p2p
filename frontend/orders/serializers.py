from rest_framework import serializers
from .models import Order, PendingRelease
from accounts.serializers import AccountSerializer


class OrderSerializer(serializers.ModelSerializer):
    account_label = serializers.CharField(source='account.label', read_only=True)
    platform_name = serializers.CharField(source='account.platform.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    trade_type_display = serializers.CharField(source='get_trade_type_display', read_only=True)
    trade_type_display = serializers.CharField(source='get_trade_type_display', read_only=True)
    status_color = serializers.CharField(read_only=True)
    
    # Fix JS precision loss for BigInteger
    exchange_order_id = serializers.CharField()

    
    # Formatted fields
    price_formatted = serializers.SerializerMethodField()
    amount_token_formatted = serializers.SerializerMethodField()
    amount_fiat_formatted = serializers.SerializerMethodField()
    created_at_exchange_formatted = serializers.SerializerMethodField()
    seller_nickname = serializers.SerializerMethodField()
    remaining_seconds = serializers.SerializerMethodField()
    
    class Meta:
        model = Order
        fields = [
            'id', 'exchange_order_id', 'account', 'account_label', 'platform_name',
            'status', 'status_display', 'status_color',
            'trade_type', 'trade_type_display',
            'asset', 'fiat_unit',
            'price', 'price_formatted',
            'amount_token', 'amount_token_formatted',
            'amount_fiat', 'amount_fiat_formatted',
            'created_at_exchange', 'created_at_exchange_formatted',
            'buyer_info', 'seller_info', 'payment_method_info',
            'seller_nickname', 'remaining_seconds',
            'created_at', 'updated_at'
        ]
        read_only_fields = fields
    
    def get_price_formatted(self, obj):
        return '{:,.0f}'.format(obj.price) if obj.price else '0'
    
    def get_amount_token_formatted(self, obj):
        return '{:,.2f}'.format(obj.amount_token) if obj.amount_token else '0'
    
    def get_amount_fiat_formatted(self, obj):
        return '{:,.0f}'.format(obj.amount_fiat) if obj.amount_fiat else '0'
    
    def get_created_at_exchange_formatted(self, obj):
        if obj.created_at_exchange:
            return obj.created_at_exchange.strftime('%d/%m/%Y %H:%M')
        return ''
    
    def get_seller_nickname(self, obj):
        detail = obj.order_detail or {}
        seller_info = obj.seller_info or {}
        detail_seller = detail.get('sellerInfo', {})
        return (
            seller_info.get('realName') or
            detail_seller.get('realName') or
            seller_info.get('nickname') or
            detail_seller.get('nickname') or
            detail.get('sellerNickname', '')
        )
    
    def get_remaining_seconds(self, obj):
        try:
            detail = obj.order_detail or {}
            return int(detail.get('remainingOrderExpirySeconds', 0))
        except:
            return 0



class OrderDetailSerializer(OrderSerializer):
    """Extended serializer with full order_detail"""
    payment_info = serializers.SerializerMethodField()
    buyer_nickname = serializers.SerializerMethodField()
    buyer_real_name = serializers.SerializerMethodField()
    seller_real_name = serializers.SerializerMethodField()
    expiry_minutes = serializers.SerializerMethodField()
    
    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + [
            'order_detail', 'payment_info',
            'buyer_nickname', 'buyer_real_name', 'seller_real_name',
            'expiry_minutes'
        ]
    
    def get_payment_info(self, obj):
        order_data = obj.order_detail or {}
        payment_info = order_data.get('paymentInfo', {}) or order_data.get('paymentMethod', {})
        user_payment_methods = order_data.get('userPaymentMethods', [])
        
        if user_payment_methods:
            for method in user_payment_methods:
                if 'Bank Transfer' in method.get('name', ''):
                    fields = method.get('fields', [])
                    p_info = {}
                    for f in fields:
                        f_name = f.get('name', '').lower()
                        f_val = f.get('value', '')
                        if 'bank name' in f_name:
                            p_info['bankName'] = f_val
                            p_info['bankCode'] = f_val
                        elif 'bank account' in f_name:
                            p_info['accountNo'] = f_val
                        elif 'full name' in f_name or 'account name' in f_name:
                            p_info['accountName'] = f_val
                    if p_info:
                        return p_info
        return payment_info
    
    def get_buyer_nickname(self, obj):
        detail = obj.order_detail or {}
        return detail.get('buyerInfo', {}).get('nickname', '') or detail.get('buyerNickname', '')
    
    def get_buyer_real_name(self, obj):
        detail = obj.order_detail or {}
        return detail.get('buyerInfo', {}).get('realName', '')
    
    def get_seller_real_name(self, obj):
        detail = obj.order_detail or {}
        return detail.get('sellerInfo', {}).get('realName', '')
    
    def get_expiry_minutes(self, obj):
        detail = obj.order_detail or {}
        return detail.get('expiryMinutes', 30)


class PendingReleaseSerializer(serializers.ModelSerializer):
    order_no = serializers.CharField(source='order.exchange_order_id', read_only=True)
    
    class Meta:
        model = PendingRelease
        fields = ['id', 'order', 'order_no', 'delay', 'is_processed', 'created_at', 'processed_at']
        read_only_fields = ['id', 'created_at', 'processed_at']
