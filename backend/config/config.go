package config

import (
	"encoding/json"
	"os"
)

type DatabaseConfig struct {
	Host     string `json:"host"`
	Port     int    `json:"port"`
	User     string `json:"user"`
	Password string `json:"password"`
	DBName   string `json:"dbname"`
}

type Config struct {
	LoopMs                 int      `json:"loopMs"`
	BatchSize              int      `json:"batchSize"`
	BingxPageSize          int      `json:"bingxPageSize"`
	NicknameBlacklist      []string `json:"nicknameBlacklist"`
	BingxMarketApiKey      string   `json:"bingxMarketApiKey"`
	BingxMarketSecretKey   string   `json:"bingxMarketSecretKey"`
	BinanceMarketApiKey    string   `json:"binanceMarketApiKey"`
	BinanceMarketSecretKey string   `json:"binanceMarketSecretKey"`
	BinanceRows            int      `json:"binanceRows"`
	BinanceBuyIndex        int      `json:"binanceBuyIndex"`
	BinanceSellIndex       int      `json:"binanceSellIndex"`
	MinMaxAmount           float64  `json:"minMaxAmount"`
	PriceBuyFilter         float64  `json:"priceBuyFilter"`
	PriceSellFilter        float64  `json:"priceSellFilter"`
	PriceStep              float64  `json:"priceStep"`
	DbWaitMs               int      `json:"dbWaitMs"`
	DatabaseUrl            string   `json:"databaseUrl"`
}

func LoadConfig(path string) (*Config, error) {
	file, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	defer file.Close()

	var cfg Config
	decoder := json.NewDecoder(file)
	if err := decoder.Decode(&cfg); err != nil {
		return nil, err
	}

	return &cfg, nil
}
