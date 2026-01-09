-- Migration: 001_platforms
-- Description: Bảng lưu thông tin các sàn giao dịch (BingX, Binance...)

CREATE TABLE IF NOT EXISTS platforms (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    code VARCHAR(50) NOT NULL UNIQUE,
    status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Index
CREATE INDEX IF NOT EXISTS idx_platforms_code ON platforms(code);
CREATE INDEX IF NOT EXISTS idx_platforms_status ON platforms(status);

-- Seed data
INSERT INTO platforms (name, code, status) VALUES
    ('BingX', 'BINGX', 'active'),
    ('Binance', 'BINANCE', 'active'),
    ('Remitano', 'REMITANO', 'inactive')
ON CONFLICT (code) DO NOTHING;
