-- Xác nhận cấu hình hiện tại (chụp kèm mỗi lần đổi cấu hình, Bảng 3.2)
SELECT relname, relrowsecurity
FROM pg_class WHERE relnamespace = 'wallet'::regnamespace AND relkind = 'r'
ORDER BY relname;
SELECT indexrelid::regclass AS chi_muc, pg_size_pretty(pg_relation_size(indexrelid)) AS dung_luong
FROM pg_index WHERE indrelid = 'wallet.transactions'::regclass;
