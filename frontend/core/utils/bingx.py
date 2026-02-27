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

    def _to_query_string(self, params):
         sorted_keys = sorted(params.keys())
         parts = []
         for k in sorted_keys:
             val = params[k]
             if isinstance(val, (list, dict)):
                 # Serialize to compact JSON string for consistency
                 val = json.dumps(val, separators=(',', ':'))
             parts.append(f"{k}={val}")
         return "&".join(parts)

    def _sign(self, params):
        query_string = self._to_query_string(params)
        return hmac.new(
            self.secret_key.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()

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
                            'advert_no': ad.get('advertNo'),
                            'price': price,
                            'transaction_amount': amount,
                            'price_type': ad.get('priceType'),
                            'trade_type': ad.get('tradeType'),
                            'fiat_unit': ad.get('fiatUnit'),
                            'asset': ad.get('asset'),
                            'asset': ad.get('asset'),
                            # List of IDs (Integers) extracted from Objects
                            'payment_methods': [
                                pm.get('userPaymentMethodId') 
                                for pm in ad.get('paymentMethods', []) 
                                if pm.get('userPaymentMethodId')
                            ],
                            'min_amount': ad.get('minAmount'),
                            'max_amount': ad.get('maxAmount'),
                            'payment_time_limit': ad.get('paymentTimeLimit'),
                            'terms_desc': ad.get('termsDesc'),
                            'auto_reply_msg': ad.get('autoReplyMsg'),
                            'hide_payment_info': ad.get('hidePaymentInfo'),
                            'user_match_conditions': ad.get('userMatchConditions', []),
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

    def modify_ad(self, params):
        """
        Edit P2P Ad.
        Endpoint: /openApi/p2p/v1/merchant/advert/modify
        """
        endpoint = "/openApi/p2p/v1/merchant/advert/modify"
        # Force fresh timestamp for every request
        timestamp = int(time.time() * 1000)
        params["timestamp"] = timestamp
        params["recWindow"] = 60000 
        
        # 1. Sign
        # BingX requires signature on QUERY STRING format even for Form Data or JSON body
        # Keys sorted alphabetically
        sorted_keys = sorted(params.keys())
        parts = []
        for k in sorted_keys:
            val = params[k]
             # Note: params values are already strings/ints or json-dumped strings
            parts.append(f"{k}={val}")
        
        params_str = "&".join(parts)
        
        signature = hmac.new(
            self.secret_key.encode('utf-8'),
            params_str.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        # 2. Construct final URL (base endpoint)
        url = f"{self.BASE_URL}{endpoint}"
        
        # 3. Body: JSON
        # We tried Form Data (charset issue) and Empty Body (missing body error).
        # We now return to JSON Buffer, but with the Correct Signature (Query String style) and Timestamp.
        final_body = params.copy()
        final_body['signature'] = signature
        
        headers = {
            "X-BX-APIKEY": self.api_key,
            "Content-Type": "application/json"
        }
        
        print(f"DEBUG: BingX Modify Ad URL: {url}")
        print(f"DEBUG: BingX Modify Ad Headers: {headers}")
        print(f"DEBUG: BingX Modify Ad Body: {final_body}")
        
        try:
            # Send as JSON
            response = requests.post(url, json=final_body, headers=headers, timeout=10)
            print(f"DEBUG: Modify response: {response.text}")
            return response.json()
        except Exception as e:
            print(f"Error modifying ad: {e}")
            return {"code": -1, "msg": str(e)}
            print(f"DEBUG: Modify response: {response.text}")
            return response.json()
        except Exception as e:
            print(f"Error modifying ad: {e}")
            return {"code": -1, "msg": str(e)}
