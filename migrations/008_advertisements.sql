-- Migration: Tạo bảng advertisements
-- Lưu trữ quảng cáo P2P của merchant

CREATE TABLE IF NOT EXISTS advertisements (
    id SERIAL PRIMARY KEY,
    advert_no BIGINT UNIQUE NOT NULL,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    trade_type INTEGER NOT NULL,  -- 1=MUA, 2=BÁN
    asset VARCHAR(20) DEFAULT 'USDT',
    fiat_unit VARCHAR(10) DEFAULT 'VND',
    price_type INTEGER DEFAULT 1,  -- 1=Cố định, 2=Thả nổi
    price DECIMAL(20, 2) NOT NULL,
    available_amount DECIMAL(20, 8) DEFAULT 0,
    min_amount DECIMAL(20, 2) DEFAULT 0,
    max_amount DECIMAL(20, 2) DEFAULT 0,
    payment_time_limit INTEGER DEFAULT 15,
    payment_methods JSONB DEFAULT '[]',
    status INTEGER DEFAULT 1,  -- 1=Hoạt động, 2=Tắt, 3=Đã xóa
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index cho query thường dùng
CREATE INDEX IF NOT EXISTS idx_advertisements_account ON advertisements(account_id);
CREATE INDEX IF NOT EXISTS idx_advertisements_status ON advertisements(status);
CREATE INDEX IF NOT EXISTS idx_advertisements_trade_type ON advertisements(trade_type);
