from rest_framework import serializers
from .models import Account, Platform
from transactions.models import SystemConfig


class PlatformSerializer(serializers.ModelSerializer):
    class Meta:
        model = Platform
        fields = ['id', 'name', 'code', 'status']
        read_only_fields = ['id']


class AccountSerializer(serializers.ModelSerializer):
    platform_name = serializers.CharField(source='platform.name', read_only=True)
    platform_code = serializers.CharField(source='platform.code', read_only=True)
    created_at_formatted = serializers.SerializerMethodField()
    
    class Meta:
        model = Account
        fields = [
            'id', 'platform', 'platform_name', 'platform_code',
            'api_key', 'secret_key', 'label', 'config', 'is_active',
            'created_at', 'updated_at', 'created_at_formatted'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
        extra_kwargs = {
            'api_key': {'write_only': True},
            'secret_key': {'write_only': True},
        }
    
    def get_created_at_formatted(self, obj):
        if obj.created_at:
            return obj.created_at.strftime('%d/%m/%Y')
        return ''



class AccountCreateUpdateSerializer(serializers.ModelSerializer):
    """Serializer for create/update with encryption handling"""
    
    class Meta:
        model = Account
        fields = ['platform', 'api_key', 'secret_key', 'label', 'config', 'is_active']
        extra_kwargs = {
            'api_key': {'write_only': True, 'required': False, 'allow_blank': True},
            'secret_key': {'write_only': True, 'required': False, 'allow_blank': True},
        }

    def validate(self, attrs):
        # Check required fields for Create
        if not self.instance:
            if not attrs.get('api_key'):
                raise serializers.ValidationError({'api_key': 'This field is required.'})
            if not attrs.get('secret_key'):
                raise serializers.ValidationError({'secret_key': 'This field is required.'})
        return attrs
    
    def create(self, validated_data):
        from .encryption import encrypt_value
        validated_data['api_key'] = encrypt_value(validated_data['api_key'])
        validated_data['secret_key'] = encrypt_value(validated_data['secret_key'])
        validated_data['user'] = self.context['request'].user
        return super().create(validated_data)
    
    def update(self, instance, validated_data):
        from .encryption import encrypt_value
        
        # Only encrypt if value changed (not masked/empty)
        if validated_data.get('api_key'):
            validated_data['api_key'] = encrypt_value(validated_data['api_key'])
        else:
            validated_data.pop('api_key', None)
        
        if validated_data.get('secret_key'):
            validated_data['secret_key'] = encrypt_value(validated_data['secret_key'])
        else:
            validated_data.pop('secret_key', None)
        
        return super().update(instance, validated_data)


class SystemConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = SystemConfig
        fields = [
            'id', 'url_transaction', 'prefix_content', 
            'unlock_delay', 'max_unlock_amount',
            'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']
