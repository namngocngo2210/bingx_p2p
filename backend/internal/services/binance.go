package services

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"strconv"

	"github.com/namnn/p2p-backend/internal/models"
)

type BinanceService struct {
	client *http.Client
}

func NewBinanceService() *BinanceService {
	return &BinanceService{
		client: &http.Client{},
	}
}

type binanceRequest struct {
	Asset         string   `json:"asset"`
	Fiat          string   `json:"fiat"`
	TradeType     string   `json:"tradeType"` // "BUY" or "SELL"
	Page          int      `json:"page"`
	Rows          int      `json:"rows"`
	PayTypes      []string `json:"payTypes,omitempty"`
	PublisherType string   `json:"publisherType,omitempty"` // "merchant" or null
	TransAmount   string   `json:"transAmount,omitempty"`   // Filter by amount
}

type binanceAdvert struct {
	Adv struct {
		Price                string `json:"price"`
		SurplusAmount        string `json:"surplusAmount"`
		MinSingleTransAmount string `json:"minSingleTransAmount"`
		MaxSingleTransAmount string `json:"maxSingleTransAmount"`
	} `json:"adv"`
	Advertiser struct {
		NickName string `json:"nickName"`
	} `json:"advertiser"`
}

type binanceResponse struct {
	Code    string          `json:"code"`
	Data    []binanceAdvert `json:"data"`
	Message string          `json:"message"`
}

// GetTopAds - Lấy top ads từ Binance P2P
// tradeType: "BUY" (cột đỏ) hoặc "SELL" (cột xanh)
func (s *BinanceService) GetTopAds(tradeType string, rows int) ([]models.MarketAd, error) {
	url := "https://p2p.binance.com/bapi/c2c/v2/friendly/c2c/adv/search"

	reqBody := binanceRequest{
		Asset:         "USDT",
		Fiat:          "VND",
		TradeType:     tradeType,
		Page:          1,
		Rows:          rows,
		PublisherType: "merchant", // Filter only merchant
		TransAmount:   "10000000", // Filter amount >= 10,000,000
	}

	jsonBody, err := json.Marshal(reqBody)
	if err != nil {
		return nil, err
	}

	req, err := http.NewRequest("POST", url, bytes.NewBuffer(jsonBody))
	if err != nil {
		return nil, err
	}

	req.Header.Set("Content-Type", "application/json")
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

	var result binanceResponse
	if err := json.Unmarshal(body, &result); err != nil {
		return nil, err
	}

	if result.Code != "000000" {
		return nil, fmt.Errorf("binance API error: %s", result.Message)
	}

	var ads []models.MarketAd
	for _, item := range result.Data {
		price, _ := strconv.ParseFloat(item.Adv.Price, 64)
		availAmount, _ := strconv.ParseFloat(item.Adv.SurplusAmount, 64)
		minAmount, _ := strconv.ParseFloat(item.Adv.MinSingleTransAmount, 64)
		maxAmount, _ := strconv.ParseFloat(item.Adv.MaxSingleTransAmount, 64)

		ad := models.MarketAd{
			Price:           price,
			AvailableAmount: availAmount,
			MinAmount:       minAmount,
			MaxAmount:       maxAmount,
			Nickname:        item.Advertiser.NickName,
		}
		ads = append(ads, ad)
	}

	return ads, nil
}

// GetReferencePrice - Lấy giá tham chiếu từ Binance
// tradeType: "BUY" hoặc "SELL"
// index: vị trí lấy giá (0-indexed)
func (s *BinanceService) GetReferencePrice(tradeType string, rows int, index int) (float64, error) {
	ads, err := s.GetTopAds(tradeType, rows)
	if err != nil {
		return 0, err
	}

	if len(ads) <= index {
		return 0, fmt.Errorf("not enough ads, got %d but need index %d", len(ads), index)
	}

	return ads[index].Price, nil
}
