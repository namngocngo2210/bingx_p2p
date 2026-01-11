-- Migration: 003_orders
-- Description: Bảng lưu đơn hàng P2P đồng bộ từ sàn

CREATE TABLE IF NOT EXISTS orders (
    id SERIAL PRIMARY KEY,
    exchange_order_id BIGINT NOT NULL UNIQUE,
    account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
    status INTEGER NOT NULL DEFAULT 1 CHECK (status BETWEEN 1 AND 6),
    -- 1: In Progress, 2: User Cancelled, 3: Timeout Cancelled
    -- 4: Paid, 5: Completed, 6: Appeal
    trade_type INTEGER NOT NULL CHECK (trade_type IN (1, 2)),
    -- 1: BUY, 2: SELL
    asset VARCHAR(20) NOT NULL,
    fiat_unit VARCHAR(10) NOT NULL,
    price DECIMAL(20, 8) NOT NULL,
    amount_token DECIMAL(20, 8) NOT NULL,
    amount_fiat DECIMAL(20, 2) NOT NULL,
    created_at_exchange TIMESTAMP WITH TIME ZONE,
    buyer_info JSONB DEFAULT '{}',
    seller_info JSONB DEFAULT '{}',
    payment_method_info JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_orders_account_id ON orders(account_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_trade_type ON orders(trade_type);
CREATE INDEX IF NOT EXISTS idx_orders_asset ON orders(asset);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_created_at_exchange ON orders(created_at_exchange);


ALTER TABLE orders ADD COLUMN order_detail JSONB DEFAULT '{}';