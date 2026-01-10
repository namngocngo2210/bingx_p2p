-- Migration: Thêm cấu hình trượt giá cho quảng cáo
-- Thêm cột price_step vào bảng advertisements

ALTER TABLE advertisements
ADD COLUMN IF NOT EXISTS price_step DECIMAL(20, 2) DEFAULT 0;

COMMENT ON COLUMN advertisements.price_step IS 'Bước trượt giá (Step) cho từng quảng cáo';
