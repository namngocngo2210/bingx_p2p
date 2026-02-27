from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
import json

from .models import Advertisement
from .serializers import AdvertisementSerializer, AdvertisementCreateSerializer
from accounts.models import Account


class AdvertisementViewSet(viewsets.ModelViewSet):
    """API endpoint for advertisements"""
    serializer_class = AdvertisementSerializer
    
    def get_queryset(self):
        queryset = Advertisement.objects.filter(
            account__user=self.request.user
        ).select_related('account')
        
        # Filter by account
        account_id = self.request.query_params.get('account')
        if account_id:
            queryset = queryset.filter(account_id=account_id)
        
        # Search by advert_no
        search = self.request.query_params.get('search', '').strip()
        if search:
            queryset = queryset.filter(advert_no__icontains=search)
        
        return queryset.order_by('-id')
    
    def get_serializer_class(self):
        if self.action == 'create':
            return AdvertisementCreateSerializer
        return AdvertisementSerializer
    
    @action(detail=True, methods=['post'])
    def toggle_status(self, request, pk=None):
        """Toggle advertisement status (active/inactive)"""
        ad = self.get_object()
        ad.status = 0 if ad.status == 1 else 1
        ad.save()
        return Response({'success': True, 'new_status': ad.status})
    
    @action(detail=True, methods=['post'])
    def update_step(self, request, pk=None):
        """Update price step"""
        ad = self.get_object()
        new_step = request.data.get('step')
        if new_step is not None:
            ad.price_step = new_step
            ad.save()
            return Response({'success': True})
        return Response({'error': 'Invalid data'}, status=status.HTTP_400_BAD_REQUEST)
    
    @action(detail=True, methods=['post'])
    def update_trade_type(self, request, pk=None):
        """Update trade type (1=BUY, 2=SELL)"""
        ad = self.get_object()
        new_type = request.data.get('trade_type')
        if new_type in [1, 2]:
            ad.trade_type = new_type
            ad.save()
            return Response({'success': True})
        return Response({'error': 'Invalid data (must be 1 or 2)'}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=True, methods=['get'])
    def fetch_bingx_detail(self, request, pk=None):
        """Fetch live details from BingX API"""
        from accounts.encryption import decrypt_value
        from core.utils.bingx import BingXClient
        
        ad = self.get_object()
        try:
            api_key = decrypt_value(ad.account.api_key)
            secret_key = decrypt_value(ad.account.secret_key)
            client = BingXClient(api_key, secret_key)
            
            detail = client.get_ad_detail(ad.advert_no)
            if detail:
                return Response({'success': True, 'data': detail})
            return Response({'error': 'Ad not found on BingX'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=True, methods=['post'])
    def update_bingx(self, request, pk=None):
        """Update Ad on BingX"""
        from accounts.encryption import decrypt_value
        from core.utils.bingx import BingXClient
        
        ad = self.get_object()
        data = request.data
        
        try:
            api_key = decrypt_value(ad.account.api_key)
            secret_key = decrypt_value(ad.account.secret_key)
            client = BingXClient(api_key, secret_key)
            ad_detail = client.get_ad_detail(ad.advert_no) or {}
            
            # Map frontend fields to BingX params
            # Frontend sends: { price, totalNumber, minAmount, maxAmount, paymentMethods: [ids], ... }
            params = {
                'advertNo': ad.advert_no, # User suggests Int for advertNo
                'priceType': data.get('price_type', 1), # 1: Fixed
                'fixedPrice': str(data.get('price')),
                # 'floatRatio': ... if priceType=2
                'minAmount': str(data.get('min_amount')),
                'maxAmount': str(data.get('max_amount')),
                # Payment Methods: User suggests List of Integers (Actual Array) in JSON Body
            }
            
            # Remove totalNumber as per user suggestion (causes validation error if 0)
            # if 'total_number' in data: params['totalNumber'] = str(data.get('total_number'))

            if 'payment_methods' in data:
                # userPaymentMethods: MUST be a JSON String "[123, 456]" (not array, not plain string)
                # BingX API inconsistency: modify endpoint expects stringified array.
                params['userPaymentMethods'] = json.dumps([int(pid) for pid in data['payment_methods']])
            
            # Add other optional fields
            if 'terms_desc' in data: params['termDesc'] = data['terms_desc'] # Renamed to termDesc per user example
            if 'auto_reply_msg' in data: params['autoReplyMsg'] = data['auto_reply_msg']
            if 'payment_time_limit' in data: params['paymentTimeLimit'] = data['payment_time_limit']
            
            # Match BingX doc fields and avoid unintended behavior changes:
            # - hidePaymentInfo: set 0 (off)
            # - userMatchConditions: keep current conditions then enforce:
            #   + disable security verification (remove isBindPhone)
            #   + enable partner prerequisite (keep/add isTradeSpotOrStdContract)
            hide_payment_info = data.get('hide_payment_info', 0)
            params['hidePaymentInfo'] = int(hide_payment_info)

            if 'user_match_conditions' in data:
                raw_conditions = data.get('user_match_conditions') or []
            else:
                raw_conditions = ad_detail.get('user_match_conditions') or []

            if isinstance(raw_conditions, str):
                try:
                    raw_conditions = json.loads(raw_conditions)
                except Exception:
                    raw_conditions = []

            normalized = []
            seen = set()
            for item in raw_conditions if isinstance(raw_conditions, list) else []:
                if not isinstance(item, dict):
                    continue
                name = item.get('conditionName')
                if not name:
                    continue
                if name == 'isBindPhone':
                    continue
                if name in seen:
                    continue
                seen.add(name)
                condition = {'conditionName': name}
                if 'conditionValue' in item and item.get('conditionValue') not in [None, '']:
                    condition['conditionValue'] = str(item.get('conditionValue'))
                normalized.append(condition)

            if 'isTradeSpotOrStdContract' not in seen:
                normalized.append({'conditionName': 'isTradeSpotOrStdContract'})

            params['userMatchConditions'] = json.dumps(normalized, separators=(',', ':'))
            
            # Restore totalNumber
            if 'total_number' in data:
                 val = data.get('total_number')
                 # If it is 0, maybe send it anyway as user example had "6668". 
                 # If it was failing before with 0, maybe it was due to other errors.
                 params['totalNumber'] = str(val)

            
            resp = client.modify_ad(params)
            
            if resp.get('code') == 0:
                # Update local DB if success
                if 'price' in data: ad.price = data['price']
                # if 'total_number' in data: ad.transaction_amount = ... # We don't track totalNumber, only amount?
                ad.save()
                return Response({'success': True})
            else:
                return Response({'error': resp.get('msg', 'API Error'), 'debug': resp}, status=status.HTTP_400_BAD_REQUEST)
                
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
