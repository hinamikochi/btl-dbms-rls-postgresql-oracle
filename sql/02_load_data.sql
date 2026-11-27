-- =====================================================================
-- 02_load_data.sql
-- Chạy bằng postgres trong từng CSDL, SAU 01_schema.sql.
-- Trước khi chạy, đặt quy mô:
--   trong wallet_100k:  \set n_tx 100000
--   trong wallet_1m:    \set n_tx 1000000
-- Dữ liệu sinh tất định bằng hashtextextended(..., 42): cùng n_tx thì
-- mọi máy cho ra đúng cùng một bộ dữ liệu (42 là "hạt giống").
-- =====================================================================

\if :{?n_tx}
\else
  \set n_tx 100000
\endif
\echo 'Quy mô giao dịch:' :n_tx

-- Hàm băm tất định trả về số nguyên không âm
CREATE OR REPLACE FUNCTION lab.h(p text) RETURNS bigint
LANGUAGE sql IMMUTABLE AS $$ SELECT abs(hashtextextended(p, 42)) $$;

TRUNCATE wallet.transactions, wallet.wallets, wallet.shift_assignments,
         wallet.staff, wallet.customers, wallet.branches;

-- 5 chi nhánh
INSERT INTO wallet.branches VALUES
  ('BR01','Chi nhanh 01'), ('BR02','Chi nhanh 02'), ('BR03','Chi nhanh 03'),
  ('BR04','Chi nhanh 04'), ('BR05','Chi nhanh 05');

-- 20.000 khách hàng, chia đều 5 chi nhánh: khách i thuộc BR0{1 + (i-1) mod 5}
INSERT INTO wallet.customers (customer_id, full_name, branch_id, phone, created_at)
SELECT i,
       'Khach hang ' || i,
       'BR0' || (1 + (i - 1) % 5),
       '09' || lpad((lab.h('phone' || i) % 100000000)::text, 8, '0'),
       timestamptz '2025-01-01 00:00:00+00' + (lab.h('cust' || i) % 31536000) * interval '1 second'
FROM generate_series(1, 20000) AS i;

-- Hồ sơ của hai chủ ví có tài khoản đăng nhập
UPDATE wallet.customers SET owner_role = 'u_owner_a' WHERE customer_id = 1;  -- BR01
UPDATE wallet.customers SET owner_role = 'u_owner_b' WHERE customer_id = 6;  -- BR01

-- 25.000 ví: ví w thuộc khách (w-1) mod 20000 + 1
-- => khách 1..5000 có hai ví (w và w + 20000)
INSERT INTO wallet.wallets (wallet_id, customer_id, opened_at)
SELECT w,
       (w - 1) % 20000 + 1,
       timestamptz '2025-06-01 00:00:00+00' + (lab.h('wal' || w) % 15552000) * interval '1 second'
FROM generate_series(1, 25000) AS w;

-- Giao dịch:
--   20% giao dịch dồn vào 20 ví "nhiều giao dịch" (ví 1..20, mỗi ví 1%)
--   80% còn lại rải đều theo hàm băm lên ví 21..25000 ("ví ít giao dịch")
--   thời điểm rải trong 300 ngày kể từ 01/01/2026, làm tròn đến giây
INSERT INTO wallet.transactions (transaction_id, wallet_id, occurred_at, amount, tx_type, meta)
SELECT i,
       CASE WHEN i % 5 = 0 THEN 1 + (i / 5) % 20
            ELSE 21 + lab.h('w' || i) % 24980 END,
       timestamptz '2026-01-01 00:00:00+00' + (lab.h('t' || i) % 25920000) * interval '1 second',
       ((lab.h('a' || i) % 49990) + 10) * 1000,
       (ARRAY['TOPUP','PAYMENT','TRANSFER_OUT','TRANSFER_IN'])[1 + lab.h('k' || i) % 4],
       jsonb_build_object('channel', (ARRAY['app','web','pos'])[1 + lab.h('c' || i) % 3])
FROM generate_series(1, :n_tx) AS i;

-- Tạo giao dịch trùng thời điểm ở ranh giới 20 dòng của ví 1:
-- các giao dịch xếp hạng 19..22 (mới nhất trước) cùng mang thời điểm của hạng 19.
-- Khi đó thứ tự chỉ còn phân định bằng transaction_id DESC.
WITH r AS (
  SELECT transaction_id, occurred_at,
         row_number() OVER (ORDER BY occurred_at DESC, transaction_id DESC) AS rn
  FROM wallet.transactions WHERE wallet_id = 1
)
UPDATE wallet.transactions t
SET occurred_at = (SELECT occurred_at FROM r WHERE rn = 19)
FROM r
WHERE t.transaction_id = r.transaction_id AND r.rn BETWEEN 19 AND 22;

-- Nhân viên và ca làm việc.
-- Ca "dài" (từ 1 ngày trước đến 30 ngày sau) để các lượt đo không bị hết ca.
-- Ca thử biên đầu/cuối do tests_pg.py dựng tạm thời rồi khôi phục.
INSERT INTO wallet.staff VALUES
  ('sp_01',  'Nhan vien ho tro 01', 'support'),
  ('sp_02',  'Nhan vien ho tro 02', 'support'),
  ('kyc_01', 'Nhan vien KYC 01',    'kyc');

INSERT INTO wallet.shift_assignments (staff_role, branch_id, shift_start, shift_end)
VALUES
  ('sp_01',  'BR01', now() - interval '1 day', now() + interval '30 days'),
  ('sp_02',  'BR02', now() - interval '1 day', now() + interval '30 days'),
  ('kyc_01', 'BR01', now() - interval '1 day', now() + interval '30 days'),
  ('kyc_01', 'BR02', now() - interval '1 day', now() + interval '30 days');

ANALYZE;

-- ===== Kiểm tra sau khi nạp (ghi vào mục 3.3) =====
\echo '--- Số dòng từng bảng'
SELECT 'branches' AS bang, count(*) FROM wallet.branches
UNION ALL SELECT 'customers', count(*) FROM wallet.customers
UNION ALL SELECT 'wallets', count(*) FROM wallet.wallets
UNION ALL SELECT 'transactions', count(*) FROM wallet.transactions
UNION ALL SELECT 'staff', count(*) FROM wallet.staff
UNION ALL SELECT 'shift_assignments', count(*) FROM wallet.shift_assignments;

\echo '--- Phân bố số giao dịch theo nhóm ví'
SELECT CASE WHEN wallet_id <= 20 THEN 'nhieu (vi 1-20)' ELSE 'it (vi 21-25000)' END AS nhom,
       count(DISTINCT wallet_id) AS so_vi,
       count(*)                  AS so_giao_dich,
       round(count(*)::numeric / count(DISTINCT wallet_id), 1) AS tb_moi_vi
FROM wallet.transactions GROUP BY 1 ORDER BY 1;

\echo '--- Mã băm tập giao dịch (dùng để đối chiếu với tệp nạp sang Oracle)'
SELECT md5(string_agg(transaction_id || '|' || wallet_id || '|' ||
                      to_char(occurred_at AT TIME ZONE 'UTC', 'YYYY-MM-DD HH24:MI:SS') || '|' ||
                      amount, E'\n' ORDER BY transaction_id)) AS md5_transactions
FROM wallet.transactions;

\echo '--- Giao dịch trùng thời điểm ở ranh giới 20 dòng của ví 1'
SELECT row_number() OVER (ORDER BY occurred_at DESC, transaction_id DESC) AS hang,
       transaction_id, occurred_at
FROM wallet.transactions WHERE wallet_id = 1
ORDER BY occurred_at DESC, transaction_id DESC
LIMIT 23;
