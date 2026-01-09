-- Migration: 005_auto_unlocks
-- Description: Bảng cấu hình tự động mở khóa đơn hàng

CREATE TABLE IF NOT EXISTS auto_unlocks (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES auth_user(id) ON DELETE CASCADE,
    transaction_url TEXT NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index
CREATE INDEX IF NOT EXISTS idx_auto_unlocks_user_id ON auto_unlocks(user_id);
CREATE INDEX IF NOT EXISTS idx_auto_unlocks_is_active ON auto_unlocks(is_active);
