import hmac
import hashlib
import time
import requests
import json

class BingXClient:
    BASE_URL = "https://open-api.bingx.com"

    def __init__(self, api_key, secret_key):
        self.api_key = api_key
        self.secret_key = secret_key

    def _sign(self, params):
        sorted_keys = sorted(params.keys())
        query_string = "&".join([f"{k}={params[k]}" for k in sorted_keys])
        return hmac.new(
            self.secret_key.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

    def _to_query_string(self, params):
         sorted_keys = sorted(params.keys())
         return "&".join([f"{k}={params[k]}" for k in sorted_keys])

    def get_ad_detail(self, advert_no):
        """
        Lấy thông tin chi tiết quảng cáo từ BingX.
        Endpoint: /openApi/p2p/v1/merchant/advert/list
        """
        endpoint = "/openApi/p2p/v1/merchant/advert/list"
        params = {
            "pageId": 1,
            "pageSize": 100,
            "timestamp": int(time.time() * 1000)
        }
        
        signature = self._sign(params)
        url = f"{self.BASE_URL}{endpoint}?{self._to_query_string(params)}&signature={signature}"
        
        headers = {
            "X-BX-APIKEY": self.api_key,
        }
        
        try:
            response = requests.get(url, headers=headers)
            data = response.json()
            
            if data.get('code') != 0:
                print(f"BingX API Error: {data.get('msg')}")
                return None
            
            # Tìm ad có advertNo khớp
            results = data.get('data', {}).get('result', [])
            if not results:
                return None

            for ad in results:
                if str(ad.get('advertNo')) == str(advert_no):
                    return {
                        'price': float(ad.get('price', 0)),
                        'transaction_amount': float(ad.get('availableAmount', 0)) # Mặc định là availableAmount
                    }
            return None
        except Exception as e:
            print(f"Error fetching ad detail: {e}")
            return None
