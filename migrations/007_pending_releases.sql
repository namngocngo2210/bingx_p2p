-- Migration: Create pending_releases table for delayed order processing
-- Created: 2026-01-10

CREATE TABLE IF NOT EXISTS pending_releases (
    id SERIAL PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    delay INTEGER NOT NULL DEFAULT 60,
    is_processed BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    processed_at TIMESTAMP WITH TIME ZONE
);

-- Index for faster queries
CREATE INDEX IF NOT EXISTS idx_pending_releases_is_processed ON pending_releases(is_processed);
CREATE INDEX IF NOT EXISTS idx_pending_releases_created_at ON pending_releases(created_at);
