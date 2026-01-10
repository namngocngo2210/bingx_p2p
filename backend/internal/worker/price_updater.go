package worker

import (
	"fmt"
	"log"
	"math"
	"sort"
	"strings"
	"sync"
	"time"

	"github.com/namnn/p2p-backend/config"
	"github.com/namnn/p2p-backend/internal/models"
	"github.com/namnn/p2p-backend/internal/services"
)

type PriceUpdater struct {
	cfg     *config.Config
	db      *services.DatabaseService
	binance *services.BinanceService
	bingx   *services.BingxService
}

func NewPriceUpdater(cfg *config.Config, db *services.DatabaseService) *PriceUpdater {
	return &PriceUpdater{
		cfg:     cfg,
		db:      db,
		binance: services.NewBinanceService(),
		bingx:   services.NewBingxService(cfg.BingxMarketApiKey, cfg.BingxMarketSecretKey),
	}
}

// Run - Chạy worker loop
func (w *PriceUpdater) Run() {
	log.Println("Price Updater started...")

	for {
		start := time.Now()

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
			var trace string
			tradeTypeName := "MUA"
			if ad.TradeType == 2 {
				tradeTypeName = "BÁN"
			}

			// In log bắt đầu xử lý ads
			log.Println(strings.Repeat("-", 50))
			log.Printf("BẮT ĐẦU XỬ LÝ AD #%d (%s) - Giá cũ: %.0f", ad.AdvertNo, tradeTypeName, ad.Price)

			if ad.TradeType == 1 { // BUY
				newPrice, trace = w.calculateBuyPrice(refBuyPrice, marketBuyAds, ad.PriceStep)
			} else { // SELL
				newPrice, trace = w.calculateSellPrice(refSellPrice, marketSellAds, ad.PriceStep)
			}

			// In trace chi tiết
			log.Println(trace)

			if newPrice > 0 {
				if newPrice != ad.Price {
					log.Printf("=> KẾT LUẬN: CẦN UPDATE %.0f -> %.0f", ad.Price, newPrice)
					tasks = append(tasks, updateTask{ad: ad, newPrice: newPrice, account: account})
				} else {
					log.Printf("=> KẾT LUẬN: GIỮ NGUYÊN GIÁ %.0f", ad.Price)
				}
			} else {
				log.Println("=> KẾT LUẬN: KHÔNG TÍNH ĐƯỢC GIÁ MỚI")
			}
		}
	}

	if len(tasks) == 0 {
		return nil
	}

	log.Printf("[INFO] Đang gửi %d yêu cầu cập nhật API...", len(tasks))

	// 6. Gửi API update (background)
	var wg sync.WaitGroup
	semaphoreByAccount := make(map[int64]chan struct{})

	for _, task := range tasks {
		if _, ok := semaphoreByAccount[task.account.ID]; !ok {
			semaphoreByAccount[task.account.ID] = make(chan struct{}, 2)
		}

		wg.Add(1)
		go func(task updateTask) {
			defer wg.Done()

			sem := semaphoreByAccount[task.account.ID]
			sem <- struct{}{}
			defer func() { <-sem }()

			err := w.bingx.ModifyAdPrice(task.ad.AdvertNo, task.newPrice, task.account.ApiKey, task.account.SecretKey)
			if err != nil {
				log.Printf("[THẤT BẠI] API Update Ad #%d: %v", task.ad.AdvertNo, err)
				return
			}

			w.db.UpdateAdPrice(task.ad.AdvertNo, task.newPrice)
			log.Printf("[THÀNH CÔNG] Đã update Ad #%d lên giá %.0f", task.ad.AdvertNo, task.newPrice)
		}(task)
	}

	wg.Wait()
	log.Println("[INFO] Hoàn thành vòng cập nhật.")
	log.Println(strings.Repeat("=", 50))

	return nil
}

// calculateBuyPrice - Tính giá BUY mới và trả về log trace
// Logic: (refPrice + step) -> filter ads có price <= limit -> TOP1 + 1
func (w *PriceUpdater) calculateBuyPrice(refPrice float64, marketAds []models.MarketAd, priceStep float64) (float64, string) {
	var steps []string

	// Tính giá giới hạn có trượt giá của từng ad
	limitPrice := refPrice + priceStep
	steps = append(steps, fmt.Sprintf("  1. Giá tham chiếu Binance (MUA): %.0f + Step %.0f = %.0f", refPrice, priceStep, limitPrice))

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
	steps = append(steps, fmt.Sprintf("  1. Giá tham chiếu Binance (BÁN): %.0f - Step %.0f = %.0f", refPrice, priceStep, limitPrice))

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
		// Filter maxAmount
		if ad.MaxAmount < minMaxAmount {
			continue
		}

		// Filter blacklist
		if blacklistMap[ad.Nickname] {
			continue
		}

		result = append(result, ad)
	}

	return result
}
