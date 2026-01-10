package services

import (
	"database/sql"
	"fmt"

	"github.com/namnn/p2p-backend/internal/models"
	"github.com/namnn/p2p-backend/internal/utils"

	_ "github.com/lib/pq"
)

type DatabaseService struct {
	db *sql.DB
}

func NewDatabaseService(databaseUrl string) (*DatabaseService, error) {
	db, err := sql.Open("postgres", databaseUrl)
	if err != nil {
		return nil, err
	}

	if err := db.Ping(); err != nil {
		return nil, err
	}

	return &DatabaseService{db: db}, nil
}

func (s *DatabaseService) Close() {
	s.db.Close()
}

// GetActiveAds - Lấy ads của mình với status = 1 (Active)
func (s *DatabaseService) GetActiveAds() ([]models.Advertisement, error) {
	query := `
		SELECT id, advert_no, account_id, trade_type, price, 
		       price_step, transaction_amount, status
		FROM advertisements 
		WHERE status = 1
		ORDER BY trade_type, id
	`

	rows, err := s.db.Query(query)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	var ads []models.Advertisement
	for rows.Next() {
		var ad models.Advertisement
		err := rows.Scan(
			&ad.ID, &ad.AdvertNo, &ad.AccountID, &ad.TradeType,
			&ad.Price, &ad.PriceStep, &ad.TransactionAmount, &ad.Status,
		)
		if err != nil {
			return nil, err
		}
		ads = append(ads, ad)
	}

	return ads, nil
}

// GetAccountByID - Lấy thông tin account để gọi API
func (s *DatabaseService) GetAccountByID(accountID int64) (*models.Account, error) {
	query := `
		SELECT id, api_key, secret_key, label
		FROM accounts
		WHERE id = $1
	`

	var acc models.Account
	err := s.db.QueryRow(query, accountID).Scan(
		&acc.ID, &acc.ApiKey, &acc.SecretKey, &acc.Label,
	)
	if err != nil {
		return nil, err
	}

	// Giải mã API Key và Secret Key
	decryptedApiKey, err := utils.DecryptValue(acc.ApiKey)
	if err != nil {
		return nil, fmt.Errorf("decrypt api_key failed: %v", err)
	}
	decryptedSecretKey, err := utils.DecryptValue(acc.SecretKey)
	if err != nil {
		return nil, fmt.Errorf("decrypt secret_key failed: %v", err)
	}

	acc.ApiKey = decryptedApiKey
	acc.SecretKey = decryptedSecretKey

	return &acc, nil
}

// UpdateAdPrice - Cập nhật giá mới vào DB
func (s *DatabaseService) UpdateAdPrice(advertNo string, newPrice float64) error {
	query := `UPDATE advertisements SET price = $1, updated_at = NOW() WHERE advert_no = $2`
	_, err := s.db.Exec(query, newPrice, advertNo)
	return err
}
