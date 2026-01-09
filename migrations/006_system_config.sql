-- Migration: 006_system_config
-- Description: Bảng cấu hình hệ thống lưu URL lấy giao dịch và prefix nhận diện

CREATE TABLE IF NOT EXISTS system_config (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES auth_user(id) ON DELETE CASCADE,
    url_transaction TEXT,
    prefix_content VARCHAR(50),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_system_config_user_id ON system_config(user_id);
