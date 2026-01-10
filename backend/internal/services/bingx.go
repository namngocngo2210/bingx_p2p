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
			MaxAmount       string `json:"maxAmount"`
			NickName        string `json:"nickName"`
		} `json:"result"`
	} `json:"data"`
	Msg string `json:"msg"`
}

// GetMarketAds - Lấy danh sách ads trên thị trường BingX
// tradeType: 1=BUY, 2=SELL
func (s *BingxService) GetMarketAds(tradeType int, pageSize int) ([]models.MarketAd, error) {
	baseURL := "https://open-api.bingx.com"
	endpoint := "/openApi/p2p/v1/ads/list"

	params := map[string]string{
		"asset":     "USDT",
		"fiatUnit":  "VND",
		"tradeType": strconv.Itoa(tradeType),
		"pageId":    "0",
		"pageSize":  strconv.Itoa(pageSize),
		"timestamp": strconv.FormatInt(time.Now().UnixMilli(), 10),
	}

	signature := s.sign(params)

	// Build URL with params
	var queryParts []string
	for k, v := range params {
		queryParts = append(queryParts, fmt.Sprintf("%s=%s", k, v))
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

// ModifyAdPrice - Cập nhật giá quảng cáo trên BingX
func (s *BingxService) ModifyAdPrice(advertNo int64, newPrice float64, accApiKey, accSecretKey string) error {
	baseURL := "https://open-api.bingx.com"
	endpoint := "/openApi/p2p/v1/merchant/advert/modify"

	params := map[string]string{
		"advertNo":   strconv.FormatInt(advertNo, 10),
		"fixedPrice": strconv.FormatFloat(newPrice, 'f', 0, 64), // Bỏ số thập phân
		"timestamp":  strconv.FormatInt(time.Now().UnixMilli(), 10),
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

	params["signature"] = signature

	// Build request body
	jsonBody, err := json.Marshal(params)
	if err != nil {
		return err
	}

	req, err := http.NewRequest("POST", baseURL+endpoint, strings.NewReader(string(jsonBody)))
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
		return fmt.Errorf("modify ad error: %s", result.Msg)
	}

	return nil
}
