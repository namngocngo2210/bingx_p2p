package worker

import (
	"fmt"
	"log"
	"math"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/namnn/p2p-backend/config"
	"github.com/namnn/p2p-backend/internal/models"
	"github.com/namnn/p2p-backend/internal/services"
)

type PriceUpdater struct {
	cfg        *config.Config
	configPath string
	db         *services.DatabaseService
	binance    *services.BinanceService
	bingx      *services.BingxService
}

func NewPriceUpdater(cfg *config.Config, configPath string, db *services.DatabaseService) *PriceUpdater {
	return &PriceUpdater{
		cfg:        cfg,
		configPath: configPath,
		db:         db,
		binance:    services.NewBinanceService(),
		bingx:      services.NewBingxService(cfg.BingxMarketApiKey, cfg.BingxMarketSecretKey),
	}
}

// Run - Chạy worker loop
func (w *PriceUpdater) Run() {
	log.Println("Price Updater started...")

	for {
		start := time.Now()

		// Reload config mỗi loop
		if newCfg, err := config.LoadConfig(w.configPath); err == nil {
			w.cfg = newCfg
			// Update bingx service with new API keys if changed
			w.bingx = services.NewBingxService(newCfg.BingxMarketApiKey, newCfg.BingxMarketSecretKey)
		} else {
			log.Printf("[WARN] Failed to reload config: %v", err)
		}

		if err := w.processOnce(); err != nil {
			log.Printf("Error processing: %v", err)
		}

		elapsed := time.Since(start)
		sleepDuration := time.Duration(w.cfg.LoopMs)*time.Millisecond - elapsed
		if sleepDuration > 0 {
			time.Sleep(sleepDuration)
		}
	}
}

func (w *PriceUpdater) processOnce() error {
	// 1. Lấy ads của mình từ DB (status=1)
	myAds, err := w.db.GetActiveAds()
	if err != nil {
		return err
	}

	if len(myAds) == 0 {
		log.Println("[INFO] Không có quảng cáo nào đang hoạt động")
		return nil
	}

	log.Printf("[INFO] Tìm thấy %d quảng cáo của mình", len(myAds))

	// 2. Lấy giá tham chiếu từ Binance
	refBuyPrice, err := w.binance.GetReferencePrice("BUY", w.cfg.BinanceRows, w.cfg.BinanceBuyIndex)
	if err != nil {
		log.Printf("[LỖI] Không lấy được giá Binance MUA: %v", err)
		return err
	}

	refSellPrice, err := w.binance.GetReferencePrice("SELL", w.cfg.BinanceRows, w.cfg.BinanceSellIndex)
	if err != nil {
		log.Printf("[LỖI] Không lấy được giá Binance BÁN: %v", err)
		return err
	}

	log.Printf("[INFO] Giá tham chiếu Binance: MUA=%.0f, BÁN=%.0f", refBuyPrice, refSellPrice)

	// 3. Lấy ads BingX trên thị trường
	marketBuyAds, err := w.bingx.GetMarketAds(1, w.cfg.BingxPageSize)
	if err != nil {
		log.Printf("[LỖI] Không lấy được ads BingX MUA: %v", err)
	}

	marketSellAds, err := w.bingx.GetMarketAds(2, w.cfg.BingxPageSize)
	if err != nil {
		log.Printf("[LỖI] Không lấy được ads BingX BÁN: %v", err)
	}

	// Filter và log giá BingX top 1
	filteredBuyAds := w.filterAds(marketBuyAds, float64(w.cfg.MinMaxAmount))
	filteredSellAds := w.filterAds(marketSellAds, float64(w.cfg.MinMaxAmount))

	var bingxBuyTop, bingxSellTop float64
	if len(filteredBuyAds) > 0 {
		bingxBuyTop = filteredBuyAds[0].Price
	}
	if len(filteredSellAds) > 0 {
		bingxSellTop = filteredSellAds[0].Price
	}
	log.Printf("[INFO] BingX Market Top1: MUA=%.0f (%d ads), BÁN=%.0f (%d ads)",
		bingxBuyTop, len(filteredBuyAds), bingxSellTop, len(filteredSellAds))

	// 4. Nhóm ads theo account
	adsByAccount := make(map[int64][]models.Advertisement)
	for _, ad := range myAds {
		adsByAccount[ad.AccountID] = append(adsByAccount[ad.AccountID], ad)
	}

	// 5. Tính giá và log chi tiết
	type updateTask struct {
		ad       models.Advertisement
		newPrice float64
		account  *models.Account
	}
	var tasks []updateTask

	for accountID, ads := range adsByAccount {
		account, err := w.db.GetAccountByID(accountID)
		if err != nil {
			log.Printf("[LỖI] Không lấy được tài khoản %d: %v", accountID, err)
			continue
		}

		for _, ad := range ads {
			var newPrice float64
			tradeTypeName := "MUA"
			if ad.TradeType == 2 {
				tradeTypeName = "BÁN"
			}

			// In log bắt đầu xử lý ads (simplified)
			// log.Println(strings.Repeat("-", 50))
			// log.Printf("BẮT ĐẦU XỬ LÝ AD #%s (%s) - Giá cũ: %.0f", ad.AdvertNo, tradeTypeName, ad.Price)

			if ad.TradeType == 1 { // BUY
				// User BUY -> lấy Market SELL (Tab Bán) + Binance SELL
				newPrice, _ = w.calculateBuyPrice(refSellPrice, marketSellAds, ad.PriceStep)
			} else { // SELL
				// User SELL -> lấy Market BUY (Tab Mua) + Binance BUY
				newPrice, _ = w.calculateSellPrice(refBuyPrice, marketBuyAds, ad.PriceStep)
			}

			// Trace đã bỏ
			// log.Println(trace)

			if newPrice > 0 {
				if newPrice != ad.Price {
					log.Printf("[AD #%s %s] Giá cũ: %.0f -> Giá mới: %.0f", ad.AdvertNo, tradeTypeName, ad.Price, newPrice)
					tasks = append(tasks, updateTask{ad: ad, newPrice: newPrice, account: account})
				}
				// Bỏ log giữ nguyên giá
			} else {
				log.Printf("[AD #%s] Không tính được giá mới", ad.AdvertNo)
			}
		}
	}

	if len(tasks) == 0 {
		return nil
	}

	log.Printf("[INFO] Đang gửi %d yêu cầu cập nhật API...", len(tasks))

	// 6. Gửi API update (background với rate limit 2 req/s per account = 500ms interval)
	rateLimiters := make(map[int64]*time.Ticker)
	rateLimitMutex := sync.Mutex{}

	for _, task := range tasks {
		task := task // Capture for goroutine

		// Log thành công ngay khi queue
		tradeTypeName := "MUA"
		if task.ad.TradeType == 2 {
			tradeTypeName = "BÁN"
		}
		log.Printf("[THÀNH CÔNG] Ad #%s (%s): %.0f -> %.0f", task.ad.AdvertNo, tradeTypeName, task.ad.Price, task.newPrice)

		// Background goroutine xử lý thực sự (silent)
		go func() {
			// Rate limit: 500ms giữa mỗi request per account
			rateLimitMutex.Lock()
			if _, ok := rateLimiters[task.account.ID]; !ok {
				rateLimiters[task.account.ID] = time.NewTicker(500 * time.Millisecond)
			}
			ticker := rateLimiters[task.account.ID]
			rateLimitMutex.Unlock()

			// Wait for rate limit
			<-ticker.C

			err := w.bingx.ModifyAdPrice(task.ad.AdvertNo, task.newPrice, task.account.ApiKey, task.account.SecretKey)
			if err != nil {
				// Chỉ log lỗi nếu thất bại
				log.Printf("[THẤT BẠI] Ad #%s: %v", task.ad.AdvertNo, err)
				return
			}

			// Update database (silent)
			adDetail, err := w.bingx.GetMyAdDetail(task.ad.AdvertNo, task.account.ApiKey, task.account.SecretKey)
			if err != nil {
				w.db.UpdateAdPrice(task.ad.AdvertNo, task.newPrice)
			} else {
				actualPrice, _ := strconv.ParseFloat(adDetail.FixedPrice, 64)
				w.db.UpdateAdPrice(task.ad.AdvertNo, actualPrice)
			}
		}()
	}

	log.Println("[INFO] Hoàn thành vòng cập nhật.")

	return nil
}

// calculateBuyPrice - Tính giá BUY mới và trả về log trace
// Logic: (refPrice + step) -> filter ads có price <= limit -> TOP1 + 1
func (w *PriceUpdater) calculateBuyPrice(refPrice float64, marketAds []models.MarketAd, priceStep float64) (float64, string) {
	var steps []string

	// Tính giá giới hạn có trượt giá của từng ad
	limitPrice := refPrice + priceStep
	steps = append(steps, fmt.Sprintf("  1. Giá tham chiếu Binance: %.0f + Step %.0f = %.0f", refPrice, priceStep, limitPrice))

	// Filter
	filtered := w.filterAds(marketAds, w.cfg.MinMaxAmount)
	steps = append(steps, fmt.Sprintf("  2. Ads BingX Market (sau lọc minAmount >= %.0f & blacklist): %d ads", w.cfg.MinMaxAmount, len(filtered)))

	if len(filtered) == 0 {
		steps = append(steps, "  3. Không có đối thủ nào -> Bỏ qua.")
		return 0, strings.Join(steps, "\n")
	}

	// Sort giảm dần (giá cao nhất trước)
	sort.Slice(filtered, func(i, j int) bool {
		return filtered[i].Price > filtered[j].Price
	})

	// Tìm TOP1 <= limitPrice
	var top1Ad models.MarketAd
	found := false
	for _, ad := range filtered {
		if ad.Price <= limitPrice {
			top1Ad = ad
			found = true
			break
		}
	}

	var finalPrice float64
	if found {
		steps = append(steps, fmt.Sprintf("  3. Tìm thấy đối thủ top 1 (giá <= %.0f): %.0f (của %s)", limitPrice, top1Ad.Price, top1Ad.Nickname))
		finalPrice = math.Floor(top1Ad.Price + 1)
		steps = append(steps, fmt.Sprintf("  4. Công thức (Top1 + 1): %.0f + 1 = %.0f", top1Ad.Price, finalPrice))
	} else {
		// Lấy giá thấp nhất trong list nếu không có ai <= limitPrice
		top1Ad = filtered[len(filtered)-1]
		steps = append(steps, fmt.Sprintf("  3. Không có đối thủ <= %.0f. Lấy đối thủ giá thấp nhất: %.0f (của %s)", limitPrice, top1Ad.Price, top1Ad.Nickname))
		finalPrice = math.Floor(top1Ad.Price + 1)
		steps = append(steps, fmt.Sprintf("  4. Công thức (Top1 + 1): %.0f + 1 = %.0f", top1Ad.Price, finalPrice))
	}

	return finalPrice, strings.Join(steps, "\n")
}

// calculateSellPrice - Tính giá SELL mới và trả về log trace
// Logic: (refPrice - step) -> filter ads có price >= limit -> TOP1 - 1
func (w *PriceUpdater) calculateSellPrice(refPrice float64, marketAds []models.MarketAd, priceStep float64) (float64, string) {
	var steps []string

	// Tính giá giới hạn có trượt giá của từng ad
	limitPrice := refPrice - priceStep
	steps = append(steps, fmt.Sprintf("  1. Giá tham chiếu Binance: %.0f - Step %.0f = %.0f", refPrice, priceStep, limitPrice))

	// Filter
	filtered := w.filterAds(marketAds, w.cfg.MinMaxAmount)
	steps = append(steps, fmt.Sprintf("  2. Ads BingX Market (sau lọc minAmount >= %.0f & blacklist): %d ads", w.cfg.MinMaxAmount, len(filtered)))

	if len(filtered) == 0 {
		steps = append(steps, "  3. Không có đối thủ nào -> Bỏ qua.")
		return 0, strings.Join(steps, "\n")
	}

	// Sort tăng dần (giá thấp nhất trước)
	sort.Slice(filtered, func(i, j int) bool {
		return filtered[i].Price < filtered[j].Price
	})

	// Tìm TOP1 >= limitPrice
	var top1Ad models.MarketAd
	found := false
	for _, ad := range filtered {
		if ad.Price >= limitPrice {
			top1Ad = ad
			found = true
			break
		}
	}

	var finalPrice float64
	if found {
		steps = append(steps, fmt.Sprintf("  3. Tìm thấy đối thủ top 1 (giá >= %.0f): %.0f (của %s)", limitPrice, top1Ad.Price, top1Ad.Nickname))
		finalPrice = math.Floor(top1Ad.Price - 1)
		steps = append(steps, fmt.Sprintf("  4. Công thức (Top1 - 1): %.0f - 1 = %.0f", top1Ad.Price, finalPrice))
	} else {
		// Lấy giá cao nhất trong list nếu không có ai >= limitPrice
		top1Ad = filtered[len(filtered)-1]
		steps = append(steps, fmt.Sprintf("  3. Không có đối thủ >= %.0f. Lấy đối thủ giá cao nhất: %.0f (của %s)", limitPrice, top1Ad.Price, top1Ad.Nickname))
		finalPrice = math.Floor(top1Ad.Price - 1)
		steps = append(steps, fmt.Sprintf("  4. Công thức (Top1 - 1): %.0f - 1 = %.0f", top1Ad.Price, finalPrice))
	}

	return finalPrice, strings.Join(steps, "\n")
}

// filterAds - Lọc ads theo maxAmount và blacklist
func (w *PriceUpdater) filterAds(ads []models.MarketAd, minMaxAmount float64) []models.MarketAd {
	blacklistMap := make(map[string]bool)
	for _, name := range w.cfg.NicknameBlacklist {
		blacklistMap[name] = true
	}

	var result []models.MarketAd
	for _, ad := range ads {
		// Log debug so sánh (theo yêu cầu user)
		// log.Printf("[DEBUG] Checking Ad %s: MaxPerOrderAmount %.0f vs MinMaxAmount %.0f", ad.Nickname, ad.MaxAmount, minMaxAmount)

		// Filter maxAmount (bỏ debug log)
		if ad.MaxAmount < minMaxAmount {
			// log.Printf("[DEBUG] Loại bỏ Ad %s - Price: %.2f (MaxAmount %.0f < %.0f)", ad.Nickname, ad.Price, ad.MaxAmount, minMaxAmount)
			continue
		}

		// Filter blacklist (Check contains instead of exact match)
		isBlacklisted := false
		for _, blName := range w.cfg.NicknameBlacklist {
			if strings.Contains(ad.Nickname, blName) {
				isBlacklisted = true
				break
			}
		}

		if isBlacklisted {
			// log.Printf("[DEBUG] Loại bỏ Ad %s - Price: %.2f (Blacklist)", ad.Nickname, ad.Price)
			continue
		}

		result = append(result, ad)
	}

	return result
}
