from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
import time
import hmac
import hashlib
import requests
import urllib.parse

from .models import Order, PendingRelease
from .serializers import OrderSerializer, OrderDetailSerializer, PendingReleaseSerializer
from accounts.models import Account
from accounts.encryption import decrypt_value


class OrderViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for orders (read-only, actions via custom endpoints)"""
    serializer_class = OrderSerializer
    
    def get_queryset(self):
        user_accounts = Account.objects.filter(user=self.request.user, is_active=True)
        user_account_ids = list(user_accounts.values_list('id', flat=True))
        
        queryset = Order.objects.filter(
            account_id__in=user_account_ids,
            trade_type=1  # Only BUY orders
        ).exclude(status=4).select_related('account', 'account__platform')
        
        # Filter by account
        account_id = self.request.query_params.get('account')
        if account_id:
            queryset = queryset.filter(account_id=account_id)
        
        # Filter by status (default: 1 = Processing)
        order_status = self.request.query_params.get('status', '1')
        if order_status == '4':
            order_status = ''
        if order_status:
            queryset = queryset.filter(status=order_status)
        
        # Search by order ID
        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(exchange_order_id__icontains=search)
        
        return queryset.order_by('-created_at_exchange', '-id')
    
    def get_serializer_class(self):
        if self.action == 'retrieve':
            return OrderDetailSerializer
        return OrderSerializer
    
    def retrieve(self, request, *args, **kwargs):
        """Get order detail by exchange_order_id"""
        order_no = kwargs.get('pk')
        try:
            # Try to get by exchange_order_id first, then by pk
            try:
                order = Order.objects.select_related('account', 'account__platform').get(
                    exchange_order_id=order_no
                )
            except (Order.DoesNotExist, ValueError):
                order = Order.objects.select_related('account', 'account__platform').get(pk=order_no)
            
            if order.account.user != request.user:
                return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
            
            serializer = self.get_serializer(order)
            return Response(serializer.data)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
    
    @action(detail=True, methods=['post'])
    def confirm(self, request, pk=None):
        """Confirm order (Release for BUY orders)"""
        try:
            order = Order.objects.select_related('account').get(exchange_order_id=pk)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        
        if order.account.user != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        if order.trade_type != 1:
            return Response({'error': 'Only BUY orders can be confirmed'}, status=status.HTTP_400_BAD_REQUEST)
        
        account = order.account
        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        # Call BingX API
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
        
        timestamp = int(time.time() * 1000)
        params = {
            'orderNo': int(pk),
            'action': 3,  # Release
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        body_params = params.copy()
        body_params['signature'] = sign
        
        headers = {
            'X-BX-APIKEY': api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.post(f'{base_url}{endpoint}', json=body_params, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            # Sync status
            order.status = 5  # Completed
            order.save()
            return Response({'success': True})
        else:
            return Response({'error': data.get('msg', 'API error')}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'], url_path='modify-status/(?P<action_code>[0-9]+)')
    def modify_status(self, request, pk=None, action_code=None):
        """
        Modify order status
        action=2: Confirm Paid
        action=3: Release/Complete
        """
        action_code = int(action_code)
        if action_code not in [2, 3]:
            return Response({'error': 'Invalid action. Use 2 or 3'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            order = Order.objects.select_related('account').get(exchange_order_id=pk)
        except Order.DoesNotExist:
            return Response({'error': 'Order not found'}, status=status.HTTP_404_NOT_FOUND)
        
        if order.account.user != request.user:
            return Response({'error': 'Permission denied'}, status=status.HTTP_403_FORBIDDEN)
        
        account = order.account
        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/merchant/order/modifyStatus'
        
        timestamp = int(time.time() * 1000)
        params = {
            'orderNo': int(pk),
            'action': action_code,
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        body_params = params.copy()
        body_params['signature'] = sign
        
        headers = {
            'X-BX-APIKEY': api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.post(f'{base_url}{endpoint}', json=body_params, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            return Response({'success': True, 'message': f'Action {action_code} executed'})
        else:
            return Response({'error': data.get('msg', 'API error')}, status=status.HTTP_400_BAD_REQUEST)


class PendingReleaseViewSet(viewsets.ReadOnlyModelViewSet):
    """API endpoint for pending releases"""
    serializer_class = PendingReleaseSerializer
    
    def get_queryset(self):
        return PendingRelease.objects.filter(
            order__account__user=self.request.user
        ).select_related('order')
