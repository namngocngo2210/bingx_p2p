package services

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"sort"
	"strconv"
	"strings"
	"time"

	"github.com/namnn/p2p-backend/internal/models"
)

type BingxService struct {
	client    *http.Client
	apiKey    string
	secretKey string
}

func NewBingxService(apiKey, secretKey string) *BingxService {
	return &BingxService{
		client:    &http.Client{Timeout: 10 * time.Second},
		apiKey:    apiKey,
		secretKey: secretKey,
	}
}

func (s *BingxService) sign(params map[string]string) string {
	// Sort keys alphabetically
	keys := make([]string, 0, len(params))
	for k := range params {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	// Build query string
	var parts []string
	for _, k := range keys {
		parts = append(parts, fmt.Sprintf("%s=%s", k, params[k]))
	}
	payload := strings.Join(parts, "&")

	// HMAC SHA256
	h := hmac.New(sha256.New, []byte(s.secretKey))
	h.Write([]byte(payload))
	return hex.EncodeToString(h.Sum(nil))
}

type bingxAdsResponse struct {
	Code int `json:"code"`
	Data struct {
		Total  int `json:"total"`
		Result []struct {
			AdvertNo        int64  `json:"advertNo"`
			TradeType       int    `json:"tradeType"`
			Price           string `json:"price"`
			AvailableAmount string `json:"availableAmount"`
			MinAmount       string `json:"minAmount"`
			MaxAmount       string `json:"maxPerOrderAmount"`
			NickName        string `json:"nickName"`
		} `json:"result"`
	} `json:"data"`
	Msg string `json:"msg"`
}

// GetMarketAds - Lấy danh sách ads trên thị trường BingX
// tradeType: 1=BUY, 2=SELL
// GetMarketAds - Lấy danh sách ads trên thị trường BingX (Advert List)
// tradeType: 1=BUY, 2=SELL
func (s *BingxService) GetMarketAds(tradeType int, pageSize int) ([]models.MarketAd, error) {
	baseURL := "https://open-api.bingx.com"
	endpoint := "/openApi/p2p/v1/advert/list" // User requested endpoint

	params := map[string]string{
		"asset":     "USDT",
		"fiatUnit":  "VND",
		"tradeType": strconv.Itoa(tradeType),
		"pageId":    "0", // User requested 0
		"pageSize":  strconv.Itoa(pageSize),
		"timestamp": strconv.FormatInt(time.Now().UnixMilli(), 10),
	}

	// Docs nói "Verification Required: No", nhưng API thực tế có thể cần.
	// Giữ nguyên logic sign đã fix ở step trước.
	signature := s.sign(params)

	// Build URL with sorted params to match signature payload
	keys := make([]string, 0, len(params))
	for k := range params {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	var queryParts []string
	for _, k := range keys {
		queryParts = append(queryParts, fmt.Sprintf("%s=%s", k, params[k]))
	}
	queryParts = append(queryParts, fmt.Sprintf("signature=%s", signature))
	url := fmt.Sprintf("%s%s?%s", baseURL, endpoint, strings.Join(queryParts, "&"))

	req, err := http.NewRequest("GET", url, nil)
	if err != nil {
		return nil, err
	}

	req.Header.Set("X-BX-APIKEY", s.apiKey)
	req.Header.Set("Accept", "application/json")

	resp, err := s.client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}

	// Log raw body remove
	// fmt.Printf("[DEBUG] Ads Response: %s\n", string(body))

	var result bingxAdsResponse
	if err := json.Unmarshal(body, &result); err != nil {
		return nil, err
	}

	if result.Code != 0 {
		return nil, fmt.Errorf("BingX API error: %s", result.Msg)
	}

	var ads []models.MarketAd
	for _, item := range result.Data.Result {
		price, _ := strconv.ParseFloat(item.Price, 64)
		availAmount, _ := strconv.ParseFloat(item.AvailableAmount, 64)
		minAmount, _ := strconv.ParseFloat(item.MinAmount, 64)
		maxAmount, _ := strconv.ParseFloat(item.MaxAmount, 64)

		ad := models.MarketAd{
			AdvertNo:        item.AdvertNo,
			TradeType:       item.TradeType,
			Price:           price,
			AvailableAmount: availAmount,
			MinAmount:       minAmount,
			MaxAmount:       maxAmount,
			Nickname:        item.NickName,
		}
		ads = append(ads, ad)
	}

	return ads, nil
}

// AdDetail - Thông tin chi tiết quảng cáo từ myAdvert
type AdDetail struct {
	AdvertNo            int64
	PriceType           int
	FixedPrice          string
	FloatRatio          string
	TotalNumber         string
	MinAmount           string
	MaxAmount           string
	PaymentTimeLimit    int
	UserPaymentMethods  []int64 // userPaymentMethodId array
	UserMatchConditions string  // JSON string of conditions
}

// GetMyAdDetail - Lấy thông tin chi tiết quảng cáo của mình
func (s *BingxService) GetMyAdDetail(advertNo string, accApiKey, accSecretKey string) (*AdDetail, error) {
	baseURL := "https://open-api.bingx.com"
	endpoint := "/openApi/p2p/v1/merchant/myAdvert"

	params := map[string]string{
		"pageId":    "0",
		"pageSize":  "50",
		"timestamp": strconv.FormatInt(time.Now().UnixMilli(), 10),
	}

	// Sign with account's secret key
	h := hmac.New(sha256.New, []byte(accSecretKey))
	keys := make([]string, 0, len(params))
	for k := range params {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var parts []string
	for _, k := range keys {
		parts = append(parts, fmt.Sprintf("%s=%s", k, params[k]))
	}
	h.Write([]byte(strings.Join(parts, "&")))
	signature := hex.EncodeToString(h.Sum(nil))

	// Build URL
	var queryParts []string
	for _, k := range keys {
		queryParts = append(queryParts, fmt.Sprintf("%s=%s", k, params[k]))
	}
	queryParts = append(queryParts, fmt.Sprintf("signature=%s", signature))
	url := fmt.Sprintf("%s%s?%s", baseURL, endpoint, strings.Join(queryParts, "&"))

	req, err := http.NewRequest("GET", url, nil)
	if err != nil {
		return nil, err
	}

	req.Header.Set("X-BX-APIKEY", accApiKey)
	req.Header.Set("Accept", "application/json")

	resp, err := s.client.Do(req)
	if err != nil {
		return nil, err
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, err
	}

	// Log raw response for debug (disabled)
	// fmt.Printf("[DEBUG] myAdvert Raw Response: %s\n", string(body))

	var result struct {
		Code int `json:"code"`
		Data struct {
			Result []struct {
				AdvertNo            int64           `json:"advertNo"`
				PriceType           int             `json:"priceType"`
				FixedPrice          string          `json:"fixedPrice"`
				FloatRatio          string          `json:"floatRatio"`
				TotalNumber         string          `json:"totalNumber"`
				MinAmount           string          `json:"minAmount"`
				MaxAmount           string          `json:"maxAmount"`
				PaymentTimeLimit    int             `json:"paymentTimeLimit"`
				UserMatchConditions json.RawMessage `json:"userMatchConditions"`
				PaymentMethods      []struct {
					UserPaymentMethodId int64 `json:"userPaymentMethodId"`
				} `json:"paymentMethods"`
			} `json:"result"`
		} `json:"data"`
		Msg string `json:"msg"`
	}

	if err := json.Unmarshal(body, &result); err != nil {
		return nil, err
	}

	if result.Code != 0 {
		return nil, fmt.Errorf("get my advert error: %s", result.Msg)
	}

	// Tìm quảng cáo theo advertNo
	targetNo, _ := strconv.ParseInt(advertNo, 10, 64)
	for _, ad := range result.Data.Result {
		if ad.AdvertNo == targetNo {
			// Extract payment method IDs
			var paymentMethodIds []int64
			for _, pm := range ad.PaymentMethods {
				paymentMethodIds = append(paymentMethodIds, pm.UserPaymentMethodId)
			}

			// Filter userMatchConditions - chỉ giữ lại các condition có conditionValue
			var conditions []map[string]string
			json.Unmarshal(ad.UserMatchConditions, &conditions)
			var filteredConditions []map[string]string
			for _, cond := range conditions {
				if _, hasValue := cond["conditionValue"]; hasValue {
					filteredConditions = append(filteredConditions, cond)
				}
			}
			filteredConditionsJSON, _ := json.Marshal(filteredConditions)

			return &AdDetail{
				AdvertNo:            ad.AdvertNo,
				PriceType:           ad.PriceType,
				FixedPrice:          ad.FixedPrice,
				FloatRatio:          ad.FloatRatio,
				TotalNumber:         ad.TotalNumber,
				MinAmount:           ad.MinAmount,
				MaxAmount:           ad.MaxAmount,
				PaymentTimeLimit:    ad.PaymentTimeLimit,
				UserPaymentMethods:  paymentMethodIds,
				UserMatchConditions: string(filteredConditionsJSON),
			}, nil
		}
	}

	return nil, fmt.Errorf("ad not found: %s", advertNo)
}

// ModifyAdPrice - Cập nhật giá quảng cáo trên BingX
func (s *BingxService) ModifyAdPrice(advertNo string, newPrice float64, accApiKey, accSecretKey string) error {
	// 1. Lấy thông tin quảng cáo hiện tại
	adDetail, err := s.GetMyAdDetail(advertNo, accApiKey, accSecretKey)
	if err != nil {
		return fmt.Errorf("get ad detail failed: %v", err)
	}

	baseURL := "https://open-api.bingx.com"
	endpoint := "/openApi/p2p/v1/merchant/advert/modify"

	// 2. Build params với đầy đủ field bắt buộc
	// Convert userPaymentMethods array to JSON string for signature
	paymentMethodsJSON, _ := json.Marshal(adDetail.UserPaymentMethods)

	params := map[string]string{
		"advertNo":            advertNo,
		"priceType":           strconv.Itoa(adDetail.PriceType),
		"fixedPrice":          strconv.FormatFloat(newPrice, 'f', 0, 64),
		"totalNumber":         adDetail.TotalNumber,
		"minAmount":           adDetail.MinAmount,
		"maxAmount":           adDetail.MaxAmount,
		"paymentTimeLimit":    strconv.Itoa(adDetail.PaymentTimeLimit),
		"userPaymentMethods":  string(paymentMethodsJSON),   // Array as JSON string
		"userMatchConditions": adDetail.UserMatchConditions, // JSON string from response
		"timestamp":           strconv.FormatInt(time.Now().UnixMilli(), 10),
	}

	// Sign with account's secret key
	h := hmac.New(sha256.New, []byte(accSecretKey))
	keys := make([]string, 0, len(params))
	for k := range params {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	var parts []string
	for _, k := range keys {
		parts = append(parts, fmt.Sprintf("%s=%s", k, params[k]))
	}
	h.Write([]byte(strings.Join(parts, "&")))
	signature := hex.EncodeToString(h.Sum(nil))

	// 3. Build request body với đúng type theo API spec
	ts, _ := strconv.ParseInt(params["timestamp"], 10, 64)
	adNoInt, _ := strconv.ParseInt(advertNo, 10, 64)

	jsonParams := map[string]interface{}{
		"advertNo":            adNoInt,
		"priceType":           adDetail.PriceType,
		"fixedPrice":          strconv.FormatFloat(newPrice, 'f', 0, 64), // String theo spec
		"totalNumber":         adDetail.TotalNumber,
		"minAmount":           adDetail.MinAmount,
		"maxAmount":           adDetail.MaxAmount,
		"paymentTimeLimit":    adDetail.PaymentTimeLimit,
		"userPaymentMethods":  string(paymentMethodsJSON),   // String containing JSON array
		"userMatchConditions": adDetail.UserMatchConditions, // JSON string
		"timestamp":           ts,
		"signature":           signature,
	}

	// Build request body
	jsonBody, err := json.Marshal(jsonParams)
	if err != nil {
		return err
	}

	url := baseURL + endpoint
	// Debug logs disabled
	// fmt.Printf("[DEBUG] Modify Request URL: %s\n", url)
	// fmt.Printf("[DEBUG] Modify Request Body: %s\n", string(jsonBody))

	req, err := http.NewRequest("POST", url, strings.NewReader(string(jsonBody)))
	if err != nil {
		return err
	}

	req.Header.Set("X-BX-APIKEY", accApiKey)
	req.Header.Set("Content-Type", "application/json")

	resp, err := s.client.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return err
	}

	var result struct {
		Code int    `json:"code"`
		Msg  string `json:"msg"`
	}
	if err := json.Unmarshal(body, &result); err != nil {
		return err
	}

	if result.Code != 0 {
		return fmt.Errorf("modify ad error (Code %d): %s (Raw: %s)", result.Code, result.Msg, string(body))
	}

	return nil
}
