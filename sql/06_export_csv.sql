-- =====================================================================
-- 06_export_csv.sql
-- Xuất bộ dữ liệu PostgreSQL ra CSV để nạp NGUYÊN VẸN sang Oracle (mục 3.3, 6.1).
-- Chạy bằng postgres trong từng CSDL. Đặt trước:  \set outdir 'C:/btl/out'
-- Thời điểm xuất ở dạng UTC 'YYYY-MM-DD HH24:MI:SS'; phone_last4 không xuất
-- (Oracle tự tính trong khung nhìn).
-- =====================================================================

\if :{?outdir}
\else
  \set outdir '.'
\endif
SELECT current_database() AS db \gset
SET timezone = 'UTC';

\set f :outdir '/export_' :db '_branches.csv'
COPY (SELECT branch_id, branch_name FROM wallet.branches ORDER BY branch_id)
  TO STDOUT WITH (FORMAT csv, HEADER) \g :f

\set f :outdir '/export_' :db '_customers.csv'
COPY (SELECT customer_id, full_name, branch_id, owner_role, phone,
             to_char(created_at, 'YYYY-MM-DD HH24:MI:SS') AS created_at
      FROM wallet.customers ORDER BY customer_id)
  TO STDOUT WITH (FORMAT csv, HEADER) \g :f

\set f :outdir '/export_' :db '_wallets.csv'
COPY (SELECT wallet_id, customer_id, currency,
             to_char(opened_at, 'YYYY-MM-DD HH24:MI:SS') AS opened_at
      FROM wallet.wallets ORDER BY wallet_id)
  TO STDOUT WITH (FORMAT csv, HEADER) \g :f

\set f :outdir '/export_' :db '_transactions.csv'
COPY (SELECT transaction_id, wallet_id,
             to_char(occurred_at, 'YYYY-MM-DD HH24:MI:SS') AS occurred_at,
             amount, tx_type, meta::text AS meta
      FROM wallet.transactions ORDER BY transaction_id)
  TO STDOUT WITH (FORMAT csv, HEADER) \g :f

\set f :outdir '/export_' :db '_staff.csv'
COPY (SELECT staff_role, full_name, staff_type FROM wallet.staff ORDER BY staff_role)
  TO STDOUT WITH (FORMAT csv, HEADER) \g :f

\echo 'Đã xuất 5 tệp export_' :db '_*.csv vào' :outdir
\echo 'Ca làm việc không xuất: Oracle tự tạo theo cùng quy tắc (1 ngày trước -> 30 ngày sau).'
