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
        Endpoint: /openApi/P2P/v1/merchant/myAdvert
        """
        endpoint = "/openApi/p2p/v1/merchant/myAdvert"
        page_id = 0
        page_size = 50
        
        while True:
            params = {
                "pageId": page_id,
                "pageSize": page_size,
                "timestamp": int(time.time() * 1000)
            }
            
            signature = self._sign(params)
            url = f"{self.BASE_URL}{endpoint}?{self._to_query_string(params)}&signature={signature}"
            
            headers = {
                "X-BX-APIKEY": self.api_key,
            }
            
            try:
                print(f"DEBUG: Fetching Ad Info - Page {page_id}")
                response = requests.get(url, headers=headers)
                print(f"DEBUG: Raw Response: {response.text}")
                data = response.json()
                
                if data.get('code') != 0:
                    print(f"BingX API Error: {data.get('msg')}")
                    return None
                
                results = data.get('data', {}).get('result', [])
                if not results:
                    print(f"DEBUG: No results on page {page_id}. Stop.")
                    break

                for ad in results:
                    if str(ad.get('advertNo')) == str(advert_no):
                        # Use fixedPrice as per user instruction
                        price = float(ad.get('fixedPrice', 0))
                        amount = float(ad.get('availableAmount', 0))
                        print(f"DEBUG: Found Ad {advert_no} on page {page_id}! Price: {price}, Amount: {amount}")
                        return {
                            'price': price,
                            'transaction_amount': amount
                        }
                
                # Check if we should continue
                total = data.get('data', {}).get('total', 0)
                print(f"DEBUG: Page {page_id} scanned. Total items: {total}. Continuing...")
                
                if len(results) < page_size:
                    print("DEBUG: End of list reached.")
                    break
                    
                page_id += 1
                if page_id > 50: # Safety limit
                    print("DEBUG: Safety limit reached (50 pages).")
                    break
                    
            except Exception as e:
                print(f"Error fetching ad detail: {e}")
                return None
        
        print("DEBUG: Ad not found in any page")
        return None
