from rest_framework import viewsets, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from django.conf import settings
import requests
import time
import hmac
import hashlib
import json
from accounts.models import Account
from accounts.encryption import decrypt_value

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_system_methods(request):
    """
    Get all supported payment methods from BingX system.
    Path: /openAPI/p2p/v1/paymentMethod/list
    """
    try:
        # We need ANY active account to sign the request, usually the first one is fine
        # because this is a public/system API but still requires signature
        account = Account.objects.filter(user=request.user, is_active=True).first()
        if not account:
            return Response({'error': 'No active account found to sign request'}, status=status.HTTP_400_BAD_REQUEST)

        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/paymentMethod/list'
        
        timestamp = int(time.time() * 1000)
        params = {
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
        headers = {'X-BX-APIKEY': api_key}
        
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            return Response(data.get('data', {}))
        else:
            return Response({'error': data.get('msg', 'BingX API Error')}, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def list_user_methods(request):
    """
    Get user's added payment methods.
    Path: /openApi/p2p/v1/userPaymentMethod/list
    """
    try:
        account = Account.objects.filter(user=request.user, is_active=True).first()
        if not account:
            return Response({'error': 'No active account found'}, status=status.HTTP_400_BAD_REQUEST)

        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/userPaymentMethod/list'
        
        timestamp = int(time.time() * 1000)
        params = {
            'timestamp': timestamp,
        }
        
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        url = f'{base_url}{endpoint}?{params_str}&signature={sign}'
        headers = {'X-BX-APIKEY': api_key}
        
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            return Response(data.get('data', {}))
        else:
            return Response({'error': data.get('msg', 'BingX API Error')}, status=status.HTTP_400_BAD_REQUEST)
            
    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def add_user_method(request):
    """
    Add a new payment method for the user.
    Path: /openApi/p2p/v1/userPaymentMethod/add
    """
    try:
        account = Account.objects.filter(user=request.user, is_active=True).first()
        if not account:
            return Response({'error': 'No active account found'}, status=status.HTTP_400_BAD_REQUEST)

        api_key = decrypt_value(account.api_key)
        secret_key = decrypt_value(account.secret_key)
        
        base_url = 'https://open-api.bingx.com'
        endpoint = '/openApi/p2p/v1/userPaymentMethod/add'
        
        body = request.data
        if not body.get('paymentMethodId') or not body.get('fields'):
             return Response({'error': 'Missing required fields'}, status=status.HTTP_400_BAD_REQUEST)

        timestamp = int(time.time() * 1000)
        
        # Serialize fields to JSON string for signature consistency if needed, 
        # but usually for JSON endpoints we just sort top keys. 
        # However, if 'fields' is a list/dict, standard string sorting might fail on backend if format differs.
        # Strategy: Send 'fields' as a JSON object in body, but how to sign?
        # Many BingX endpoints taking lists require the list to be json-stringified IF passed in query.
        # But this is POST JSON.
        # Let's try signing with `json.dumps` for the 'fields' value if it's a list.
        
        fields_value = body['fields']
        # If it's a list, leave it as list for now, relying on requests to serialize.
        # BUT for signature:
        # requestStr: "fields=[{...}]&paymentMethodId=12&timestamp=..."
        # The list string format must match exactly what requests sends.
        # To be safe, we often format `fields` as a JSON string and send it as a string value?
        # Let's try converting `fields` to compact JSON string for both payload and signature.
        
        fields_json_str = json.dumps(fields_value, separators=(',', ':'))
        
        params = {
            'paymentMethodId': int(body['paymentMethodId']),
            'fields': fields_json_str, # Send as string to ensure signature match
            'timestamp': timestamp
        }
        
        # Sort and Sign
        sorted_keys = sorted(params.keys())
        params_str = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        sign = hmac.new(secret_key.encode(), params_str.encode(), hashlib.sha256).hexdigest()
        
        # Construct final body. Note: 'fields' is sent as a JSON ARRAY object in the example?
        # Start with params copy
        body_payload = params.copy()
        body_payload['signature'] = sign
        
        # BUT: The API might expect `fields` to be an actual Array in the JSON body, not a string.
        # If so, the signature verification on their side handles the array?
        # OR they expect the array to be stringified?
        # Let's look at `upload_file` example or similar... 
        # Usually complex types are NOT supported in basic signature unless stringified.
        # Safe bet: Send `fields` as actual JSON array in body, but sign it? 
        # Wait, if we send JSON array, `params_str` construction `f"{k}={params[k]}"` will use Python's str(list), which uses single quotes!
        # JSON uses double quotes. Mismatch!
        # THEREFORE: We MUST use `json.dumps` for the signature calculation of the list.
        # AND we should probably send it as a real list in the JSON body if the API expects structured JSON.
        
        # Re-plan:
        # 1. Signature params: use compact json string for 'fields'.
        # 2. Body params: use actual list object for 'fields'.
        
        sig_params = {
            'paymentMethodId': int(body['paymentMethodId']),
            'fields': fields_json_str, 
            'timestamp': timestamp
        }
        sorted_sig_keys = sorted(sig_params.keys())
        sig_str = "&".join([f"{k}={sig_params[k]}" for k in sorted_sig_keys])
        sign = hmac.new(secret_key.encode(), sig_str.encode(), hashlib.sha256).hexdigest()
        
        # Final payload
        payload = {
            'paymentMethodId': int(body['paymentMethodId']),
            'fields': body['fields'], # Send as object/list
            'timestamp': timestamp,
            'signature': sign
        }
        
        # Headers
        headers = {
            'X-BX-APIKEY': api_key,
            'Content-Type': 'application/json'
        }
        
        response = requests.post(f'{base_url}{endpoint}', json=payload, headers=headers, timeout=10)
        data = response.json()
        
        if data.get('code') == 0:
            return Response(data)
        else:
            # Fallback: Try sending fields as string if the above failed
            # Some APIs actually require the field to be a stringified JSON.
            # But let's return error with debug info if it fails to help troubleshooting.
            return Response({
                'error': data.get('msg', 'API Error'),
                'debug': {'payload': payload, 'sig_str': sig_str, 'response': data}
            }, status=status.HTTP_400_BAD_REQUEST)

    except Exception as e:
        return Response({'error': str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
