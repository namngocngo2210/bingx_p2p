package models

type Advertisement struct {
	ID                int64   `json:"id"`
	AdvertNo          string  `json:"advert_no"`
	AccountID         int64   `json:"account_id"`
	TradeType         int     `json:"trade_type"` // 1=BUY, 2=SELL
	Price             float64 `json:"price"`
	PriceStep         float64 `json:"price_step"`
	TransactionAmount float64 `json:"transaction_amount"`
	Status            int     `json:"status"` // 1=active
}

// MarketAd - Quảng cáo trên thị trường (BingX/Binance)
type MarketAd struct {
	AdvertNo        int64   `json:"advertNo"`
	TradeType       int     `json:"tradeType"`
	Price           float64 `json:"price"`
	AvailableAmount float64 `json:"availableAmount"`
	MinAmount       float64 `json:"minAmount"`
	MaxAmount       float64 `json:"maxAmount"`
	Nickname        string  `json:"nickname"`
}

// Account - Thông tin tài khoản để gọi API
type Account struct {
	ID        int64  `json:"id"`
	ApiKey    string `json:"api_key"`
	SecretKey string `json:"secret_key"`
	Label     string `json:"label"`
}
