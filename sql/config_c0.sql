-- C0: TẮT RLS, giữ nguyên chỉ mục nền và quyền theo cột (quyền cột không đổi giữa các cấu hình).
-- Chính sách vẫn được định nghĩa nhưng không có hiệu lực khi RLS tắt.
DROP INDEX IF EXISTS wallet.ix_tx_wallet_time;
ALTER TABLE wallet.customers         DISABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.wallets           DISABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.transactions      DISABLE ROW LEVEL SECURITY;
ALTER TABLE wallet.shift_assignments DISABLE ROW LEVEL SECURITY;
