-- Xác nhận cấu hình hiện tại (chạy bằng WALLET, chụp mỗi lần đổi cấu hình)
SELECT object_name, policy_name, enable FROM user_policies ORDER BY 1, 2;
SELECT i.index_name, ROUND(s.bytes / 1048576, 2) AS mib
FROM user_indexes i JOIN user_segments s ON s.segment_name = i.index_name
WHERE i.table_name = 'TRANSACTIONS' ORDER BY 1;
