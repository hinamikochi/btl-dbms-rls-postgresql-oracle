-- C1: BẬT RLS trên cùng chỉ mục nền. C0 -> C1 đo riêng chi phí của RLS.
DROP INDEX IF EXISTS wallet.ix_tx_wallet_time;
ALTER TABLE wallet.customers         ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.wallets           ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.transactions      ENABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.shift_assignments ENABLE ROW LEVEL SECURITY;
