-- Drop table cũ nếu tồn tại
DROP TABLE IF EXISTS advertisements;

-- Tạo lại bảng với schema tối giản
CREATE TABLE advertisements (
    id SERIAL PRIMARY KEY,
    account_id BIGINT REFERENCES accounts(id) ON DELETE CASCADE,
    advert_no BIGINT UNIQUE NOT NULL,
    trade_type INTEGER NOT NULL, -- 1: BUY, 2: SELL
    price DECIMAL(20, 2) DEFAULT 0,
    price_step DECIMAL(20, 2) DEFAULT 0,
    transaction_amount DECIMAL(20, 8) DEFAULT 0,
    status INTEGER DEFAULT 1, -- 1: Active, 0: Inactive
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index cho query nhanh
CREATE INDEX idx_ads_status ON advertisements(status);
CREATE INDEX idx_ads_account ON advertisements(account_id);
