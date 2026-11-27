-- C2: giữ nguyên C1 và thêm đúng một chỉ mục B-tree ghép. C1 -> C2 đo tác động của chỉ mục.
ALTER TABLE wallet.customers         ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.wallets           ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.transactions      ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.shift_assignments ENABLE ROW LEVEL SECURITY;
CREATE INDEX IF NOT EXISTS ix_tx_wallet_time
  ON wallet.transactions (wallet_id, occurred_at DESC, transaction_id DESC);
