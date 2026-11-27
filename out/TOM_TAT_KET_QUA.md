# Tóm tắt kết quả thực nghiệm: RLS và chi phí truy vấn, PostgreSQL 18 đối chứng Oracle 26ai Free

Chạy theo `KICH_BAN_THUC_NGHIEM.md`: Phần A gồm Bước 1–8, Phần B gồm Bước 9–13. Thời gian chạy: tối 26/11/2026 đến rạng sáng 27/11/2026, giờ máy là UTC+7. Mốc thời gian do script in ra đều theo UTC.
Mọi số liệu dưới đây được chép từ các tệp trong `C:\btl\out`, không làm tròn thêm. Riêng trung vị chi phí ghi do script tính lại từ `write_cost_*.csv` (xem mục 6).

---

## 1. Môi trường

### 1.1 Cấu hình máy

| Thành phần | Giá trị |
| --- | --- |
| CPU | 12th Gen Intel(R) Core(TM) i7-12700H: 14 nhân, 20 luồng logic, base speed 2.30 GHz, L1 1.2 MB, L2 11.5 MB, L3 24.0 MB |
| RAM | 39.69 GB (Task Manager hiển thị 39.7 GB) |
| Ổ đĩa | KIOXIA KBG50ZNS1T02 NVMe SSD, 954 GB. Ổ C: NTFS 295.2 GB, còn trống 27.7 GB lúc viết tóm tắt |
| Hệ điều hành | Microsoft Windows 11 Home 10.0.26300 |
| Python | 3.11.5: psycopg 3.3.9, matplotlib 3.11.2, oracledb 26.2.0 |

### 1.2 Phiên bản hệ quản trị

| Hệ | Phiên bản |
| --- | --- |
| PostgreSQL | `PostgreSQL 18.6 on x86_64-windows, compiled by msvc-19.44.35229, 64-bit` (psql 18.6) |
| Oracle | `Oracle AI Database 26ai Free Release 23.26.4.0.0 - Develop, Learn, and Run for Free`, Version 23.26.4.0.0, PDB `FREEPDB1` (SQL*Plus 23.26.4.0.0) |

### 1.3 Tham số PostgreSQL (giữ mặc định, không chỉnh)

| Tham số | Giá trị |
| --- | --- |
| `shared_buffers` | 128MB |
| `work_mem` | 4MB |
| **`jit`** | **on** |
| `io_method` | worker |
| `server_encoding` | UTF8 |

`jit = on`, nhưng không kế hoạch nào trong `plan_pg_*.txt` có mục JIT, vì chi phí ước lượng của các truy vấn đều thấp hơn ngưỡng `jit_above_cost`.

### 1.4 Điều kiện lúc đo

- Bước 6–7 (PostgreSQL): đã tắt `OracleServiceFREE` và `OracleOraDB23Home1TNSListener`, đã đóng Chrome, pgAdmin và Notepad.
- Bước 12 (Oracle): đã tắt `postgresql-x64-18`, đã đóng Chrome, VS Code và Command Prompt.
- **Hạn chế:** cả hai lần đo đều còn **Zalo** (8 tiến trình, khoảng 750 MB) và **WPS Office** chạy nền. Hai ứng dụng này không có cửa sổ nên không được phát hiện lúc chuẩn bị. Trong ảnh Task Manager, CPU của chúng ở mức 0–0.2%.
- Script đo dùng **một phiên `sp_01`, gửi truy vấn tuần tự**. Trong lúc đo, CPU toàn máy chỉ khoảng 8–11% và Disk 0–3% (xem mục 8).

---

## 2. Dữ liệu và `md5_transactions`

| | PostgreSQL `wallet_100k` | PostgreSQL `wallet_1m` | Oracle (nạp từ CSV của `wallet_1m`) |
| --- | --- | --- | --- |
| branches / customers / wallets | 5 / 20.000 / 25.000 | 5 / 20.000 / 25.000 | 5 / 20.000 / 25.000 |
| transactions | 100.000 | 1.000.000 | 1.000.000 |
| staff / shift_assignments | 3 / 4 | 3 / 4 | 3 / 4 |
| **md5_transactions** | `5f46d3f3d9c76136443fcee9e0666a3b` | **`df4441e5d5fc95003326a07dac5b8f57`** | **`df4441e5d5fc95003326a07dac5b8f57`** |

→ md5 của Oracle **trùng** với `wallet_1m` của PostgreSQL, nên hai hệ chạy trên cùng một bộ dữ liệu.

**Phân bố theo nhóm ví** (trích `logs/step3_load_*.txt`):

| CSDL | Nhóm | Số ví | Số GD | TB mỗi ví |
| --- | --- | --- | --- | --- |
| wallet_100k | nhiều (ví 1–20) | 20 | 20.000 | 1000.0 |
| wallet_100k | ít (ví 21–25000) | 24.024 | 80.000 | 3.3 |
| wallet_1m | nhiều (ví 1–20) | 20 | 200.000 | 10000.0 |
| wallet_1m | ít (ví 21–25000) | 24.980 | 800.000 | 32.0 |

**Giao dịch trùng thời điểm ở ranh giới 20 dòng của ví 1:** các hạng 19–22 có cùng thời điểm. Ở 100k là `2026-10-20 20:59:42+00`; ở 1M là `2026-10-27 07:47:11+00`, gồm các transaction_id 996800, 484100, 477300, 421600.

---

## 3. Số ca đạt

| Phần | Kết quả | Tệp |
| --- | --- | --- |
| PostgreSQL `wallet_1m`: 27 ca | **Đạt 27/27** | `security_cases_pg_wallet_1m.csv` |
| PostgreSQL `wallet_100k`: 27 ca | **Đạt 27/27** | `security_cases_pg_wallet_100k.csv` |
| Oracle `ora_1m`: 7 ca | **Đạt 7/7** sau Sửa 3; lần chạy đầu 6/7 | `security_cases_ora_ora_1m.csv` |
| Ngữ cảnh phiên Oracle | `sp_01/SUPPORT`, `kyc_01/KYC` | `logs/step11_tests_oracle_rerun.txt` |
| Tương đương C0/C1/C2: PG 100k | Số ví có kết quả khác nhau: **0** (24 ví) | `equivalence_wallet_100k.csv` |
| Tương đương C0/C1/C2: PG 1M | Số ví có kết quả khác nhau: **0** (24 ví) | `equivalence_wallet_1m.csv` |
| Tương đương C0/C1/C2: Oracle 1M | Số ví có kết quả khác nhau: **0** (24 ví) | `equivalence_ora_1m.csv` |
| Tương đương giữa hai hệ (C1, 1M) | **24/24 ví** giống hệt | `cross_equivalence_1m.csv` |
| `fc` result_pg C0↔C1, C0↔C2 (100k và 1M) | `FC: no differences encountered` (cả 4 cặp) | `result_pg_*.txt` |
| result_ora C0/C1/C2 | Giống hệt nhau, chỉ khác nhãn `### Cx` ở dòng tiêu đề | `result_ora_ora_1m_C*.txt` |

**Kết quả thực tế của các ca chính ở 1M** (`bang_6_1_1m.csv`, cùng với `security_cases_pg_wallet_1m.csv`):

| Ca | PostgreSQL | Oracle |
| --- | --- | --- |
| R1-08 / R1-09 | 4000 / 8000 | 4000 / 8000 |
| R1-14 | 1 | 1 |
| R1-15 | 0 | 0 |
| R1-16 | `ERROR 42501: new row violates row-level security policy for table "customers"` | `ERROR ORA-28115: policy with check option violation` |
| R1-17 | BR01 | BR01 |
| R1-18 | `ERROR 42501: permission denied for table customers` | `ERROR ORA-41900: missing UPDATE privilege on "WALLET"."V_CUSTOMERS_SUPPORT"` |
| R1-07 (chỉ PG) | 0 (sp_01) | |
| R1-22 (chỉ PG, đối chứng superuser) | 10000 | |
| R1-20 / R1-21 (chỉ PG) | `42501 … row-level security policy for table "transactions"` / `42501 permission denied for table transactions` | |
| R2-02 (chỉ PG) | `ERROR 42501: permission denied for table customers` | |

Trong `bang_6_1_1m.csv`, chuỗi lỗi bị `compare_systems.py` cắt ở khoảng 60 ký tự. Bản đầy đủ nằm trong `security_cases_*.csv`.

---

## 4. p95: trung vị (min–max) của 5 lượt, đơn vị ms

Mỗi lượt và mỗi cấu hình chạy 200 truy vấn (100 nhiều + 100 ít). p95 tính theo hạng gần nhất ⌈0,95·n⌉. Nguồn: `p95_summary_*.csv`.

| Hệ | Quy mô | Cấu hình | Nhóm ví nhiều GD | Nhóm ví ít GD |
| --- | --- | --- | --- | --- |
| PostgreSQL | 100k | C0 | 0.8227 (0.7510–0.8868) | 0.1874 (0.1650–0.2430) |
| PostgreSQL | 100k | C1 | 2.2162 (2.1485–2.4487) | 0.2941 (0.2656–0.3254) |
| PostgreSQL | 100k | C2 | 0.2842 (0.2117–0.3309) | 0.2164 (0.1600–0.2941) |
| PostgreSQL | 1M | C0 | 7.9788 (7.2549–9.5942) | 0.4163 (0.3246–0.5454) |
| PostgreSQL | 1M | C1 | 21.7520 (20.9667–23.1367) | 0.6517 (0.6078–0.7401) |
| PostgreSQL | 1M | C2 | 0.4552 (0.3388–0.5908) | 0.3988 (0.3391–0.5537) |
| Oracle | 1M | C0 | 28.9247 (24.7590–31.9379) | 0.8327 (0.7057–0.9243) |
| Oracle | 1M | C1 | 34.4651 (34.2323–37.0764) | 0.9911 (0.7972–1.1455) |
| Oracle | 1M | C2 | 0.3120 (0.2643–0.6658) | 0.3209 (0.2416–0.7694) |

Nhóm ví: nhiều GD là ví 1, 6, 11, 16. Ít GD ở 1M (cả hai hệ) là ví 21, 26, 31, 36, 41, 46, 51, 56, 61, 66, 71, 76, 81, 86, 91, 96, 101, 106, 111, 116. Ở 100k, ví 31 và 86 không có giao dịch nên được thay bằng ví 121 và 126 (đúng quy tắc "thuộc BR01 và có giao dịch").

**% thay đổi p95 trong từng hệ** (`derived_p95.csv`, Biểu đồ 6.1):

| Hệ | Nhóm | C0→C1 (chi phí RLS/VPD) | C1→C2 (tác động chỉ mục) |
| --- | --- | --- | --- |
| PostgreSQL 1M | nhiều | +172.6% | −97.9% |
| PostgreSQL 1M | ít | +56.5% | −38.8% |
| Oracle 1M | nhiều | +19.2% | −99.1% |
| Oracle 1M | ít | +19.0% | −67.6% |

Theo kịch bản, chỉ so xu hướng % trong từng hệ, không so mili giây giữa hai hệ, vì bản Oracle Free bị giới hạn tài nguyên.

---

## 5. Kế hoạch thực thi (ví 1, quy mô 1M, phiên `sp_01`)

| | Truy cập TRANSACTIONS | Rows thực | Sort | Kiểm tra chính sách | Buffers | Thời gian |
| --- | --- | --- | --- | --- | --- | --- |
| PG C0 | Bitmap Heap Scan qua `ix_tx_wallet` | 10000 | có (top-N heapsort) | không | 10015 | Execution Time 6.282 ms |
| PG C1 | Index Scan `ix_tx_wallet` + `Filter: EXISTS(SubPlan 7)` | 10000 | có (top-N heapsort) | SubPlan loops=10000 | 70022 | 19.767 ms |
| PG C2 | Index Scan `ix_tx_wallet_time` ngay dưới Limit | 20 | **không** | SubPlan loops=20 | 154 | 0.141 ms |
| Ora C0 | INDEX RANGE SCAN `IX_TX_WALLET` | 10000 | SORT ORDER BY STOPKEY | không | 10040 | A-Time 00:00:00.03 |
| Ora C1 | INDEX RANGE SCAN `IX_TX_WALLET` + BUFFER SORT, có FILTER/SHIFT_ASSIGNMENTS (VPD) | 10000 | SORT ORDER BY STOPKEY | vị từ VPD trong Predicate Information | 10055 | 00:00:00.04 |
| Ora C2 | INDEX RANGE SCAN `IX_TX_WALLET_TIME` | 20 | **không** | vị từ VPD | 45 | 00:00:00.01 |

- **Ước lượng so với thực tế:** PG C0 có rows ước lượng 45, thực tế 10000. PG C1 ước lượng 23, thực tế 10000. Oracle C1 ở bước 15 (TRANSACTIONS) có E-Rows 2, A-Rows 10000.
- **Tệp:** `plan_pg_wallet_*_C*.txt`, `plan_ora_ora_1m_C*.txt`. Ảnh Hình 5.3 và 6.1 nằm trong `hinh/`.

---

## 6. Chi phí ghi và dung lượng chỉ mục

### 6.1 Chi phí ghi: chèn 10.000 giao dịch rồi hoàn tác, 5 lần mỗi cấu hình (ms)

Trung vị, min và max được tính bằng `statistics.median`, `min`, `max` trên `write_cost_*.csv`.

| Hệ / quy mô | C0 trung vị (min–max) | C1 trung vị (min–max) | C2 trung vị (min–max) |
| --- | --- | --- | --- |
| PostgreSQL 100k | 271.94 (176.41–345.33) | 228.18 (146.38–271.94) | 238.28 (187.45–333.87) |
| PostgreSQL 1M | 248.17 (195.32–324.29) | 271.93 (172.50–296.44) | 322.35 (245.94–491.96) |
| Oracle 1M | 174.52 (166.12–278.56) | 200.47 (170.76–268.94) | 305.57 (246.00–1003.12) |

Ở Oracle C2, lần ghi đầu đo được 1003.12 ms, cao hơn hẳn 4 lần còn lại (246.00–317.15). Nguyên nhân chưa được kiểm chứng.

### 6.2 Dung lượng chỉ mục trên `transactions` (MiB, từ `index_bytes_*.csv`)

| Hệ / quy mô | Chỉ mục | C0 | C1 | C2 |
| --- | --- | --- | --- | --- |
| PostgreSQL 100k | transactions_pkey | 2.16 | 2.37 | 2.37 |
| PostgreSQL 100k | ix_tx_wallet | 1.44 | 2.34 | 2.43 |
| PostgreSQL 100k | ix_tx_wallet_time | | | 3.89 |
| PostgreSQL 1M | transactions_pkey | 21.45 | 21.66 | 21.66 |
| PostgreSQL 1M | ix_tx_wallet | 9.48 | 9.77 | 9.82 |
| PostgreSQL 1M | ix_tx_wallet_time | | | 38.70 |
| Oracle 1M | SYS_C008919 (khóa chính) | 16.00 | 16.00 | 16.00 |
| Oracle 1M | IX_TX_WALLET | 22.00 | 23.00 | 23.00 |
| Oracle 1M | IX_TX_WALLET_TIME | | | 34.00 |
| Oracle 1M | SYS_IL0000073594C00006$$ (LOB của cột JSON) | 0.06 | 0.06 | 0.06 |

Cùng một chỉ mục nhưng dung lượng tăng dần qua C0→C1→C2. Có khả năng đó là phần còn lại sau các lượt chèn rồi hoàn tác của phép đo chi phí ghi ở cấu hình trước, chưa được VACUUM hoặc thu hồi. Nguyên nhân này chưa được kiểm chứng. Số liệu được giữ nguyên như đã đo.

---

## 7. Lần chạy lại chỉ để chụp Task Manager (không phải số liệu chính thức)

| Thư mục | Lý do | Kết quả kiểm tra |
| --- | --- | --- |
| `taskmgr_rerun/` | PostgreSQL 1M: lần đo chính thức chỉ mất 29 s, chưa kịp chụp | "Số ví có kết quả khác nhau…: 0" |
| `taskmgr_rerun_ora/` | Oracle 1M: lần đo chính thức chụp nhầm tab Processes | "Số ví có kết quả khác nhau…: 0" |

Hai lần chạy lại giữ nguyên tham số, chỉ khác `--out`. Mọi bảng ở mục 4 và 6 đều lấy từ **lần đo chính thức** trong `C:\btl\out`.

## 8. Tài nguyên lúc đo (ảnh Task Manager → Performance → CPU)

| Ảnh | Hệ | CPU | Tốc độ | RAM | Disk |
| --- | --- | --- | --- | --- | --- |
| `hinh/taskmgr_pg_wallet_1m_3_t20s.png` | PostgreSQL 1M | 8% | 3.28 GHz | 13.6/39.7 GB (34%) | 0% |
| `hinh/taskmgr_ora_1m_perf_3_t30s.png` | Oracle 1M | 10% | 2.42 GHz | 16.1/39.7 GB (41%) | 1% |

Lúc đo Oracle chính thức, ảnh tab Processes cho CPU 7–11%, Memory 40%, Disk 1–3%. Nhóm đã xóa ba ảnh này vì chụp sai tab (xem mục 9).

---

## 9. Danh sách tệp trong `C:\btl\out`

**Bảo mật (RQ1/RQ2):** `security_cases_pg_wallet_1m.csv`, `security_cases_pg_wallet_100k.csv`, `security_cases_ora_ora_1m.csv`, `bang_6_1_1m.csv`

**Kế hoạch và kết quả truy vấn:** `plan_pg_wallet_1m_C0.txt`, `plan_pg_wallet_1m_C1.txt`, `plan_pg_wallet_1m_C2.txt`, `plan_pg_wallet_100k_C0.txt`, `plan_pg_wallet_100k_C1.txt`, `plan_pg_wallet_100k_C2.txt`, `plan_ora_ora_1m_C0.txt`, `plan_ora_ora_1m_C1.txt`, `plan_ora_ora_1m_C2.txt`, `result_pg_wallet_1m_C0.txt`, `result_pg_wallet_1m_C1.txt`, `result_pg_wallet_1m_C2.txt`, `result_pg_wallet_100k_C0.txt`, `result_pg_wallet_100k_C1.txt`, `result_pg_wallet_100k_C2.txt`, `result_ora_ora_1m_C0.txt`, `result_ora_ora_1m_C1.txt`, `result_ora_ora_1m_C2.txt`

**Đo p95 và tương đương:** `requests_wallet_100k.csv`, `requests_wallet_1m.csv`, `requests_ora_1m.csv`, `p95_by_run_wallet_100k.csv`, `p95_by_run_wallet_1m.csv`, `p95_by_run_ora_1m.csv`, `p95_summary_wallet_100k.csv`, `p95_summary_wallet_1m.csv`, `p95_summary_ora_1m.csv`, `equivalence_wallet_100k.csv`, `equivalence_wallet_1m.csv`, `equivalence_ora_1m.csv`, `wallet_groups_wallet_100k.csv`, `wallet_groups_wallet_1m.csv`, `wallet_groups_ora_1m.csv`, `cross_equivalence_1m.csv`, `derived_p95.csv`

**Chi phí ghi và chỉ mục:** `write_cost_wallet_100k.csv`, `write_cost_wallet_1m.csv`, `write_cost_ora_1m.csv`, `index_bytes_wallet_100k.csv`, `index_bytes_wallet_1m.csv`, `index_bytes_ora_1m.csv`

**Biểu đồ:** `bieu_do_5_1_p95_postgresql.png`, `bieu_do_6_1_p95_change.png`

**CSV xuất sang Oracle:** `export_wallet_1m_branches.csv`, `export_wallet_1m_customers.csv`, `export_wallet_1m_wallets.csv`, `export_wallet_1m_transactions.csv` (79.375.822 byte), `export_wallet_1m_staff.csv`

**Ảnh (`hinh/`):**
- ảnh chụp màn hình do nhóm chụp (PSQL Tool, Notepad, SQL*Plus), đặt tên theo số hình; riêng `hinh_3_2`, `hinh_5_1a`, `hinh_5_1b`, `hinh_5_2` được chụp lại ngày 27/11 bằng cửa sổ psql đăng nhập đúng tài khoản thử, hiện cả câu lệnh (bản cũ đã xóa):
  - Phần A: `hinh_1_2_psql_sp01_version.png`, `bang_5_1_vai_tro_pg.png`, `hinh_3_1_dt_wallet.png`, `hinh_3_2_d_customers.png`, `hinh_3_3a_nap_du_lieu_1m.png`, `hinh_3_3b_trung_thoi_diem_vi1.png`, `hinh_4_1a_bang_bat_rls.png`, `hinh_4_1b_chinh_sach_pg.png`, `hinh_4_1c_quyen_cot_pg.png`, `hinh_5_1a_kyc01_update.png`, `hinh_5_1b_owner_a_insert.png`, `hinh_5_2_sp01_phone.png`;
  - Phần B: `hinh_2_1a_oracle_version.png`, `hinh_2_1b_oracle_sp01_context.png`, `hinh_6_x_ora_role_privs.png`, `hinh_6_x_ora_policies.png`, `hinh_6_x_ora_tab_privs.png`, `hinh_6_x_ora_col_privs.png`, `hinh_6_2_kyc01_ora28115.png`;
- dựng nguyên văn từ tệp `.txt`: `hinh_5_3_plan_pg_wallet_1m_C1_vi1.png`, `hinh_5_3_plan_pg_wallet_1m_C2_vi1.png`, `hinh_6_1_plan_ora_1m_C1_vi1.png`, `hinh_6_1_plan_ora_1m_C2_vi1.png`;
- Task Manager PostgreSQL: `taskmgr_pg_wallet_1m_1_t8s.png`, `taskmgr_pg_wallet_1m_2_t14s.png`, `taskmgr_pg_wallet_1m_3_t20s.png`;
- Task Manager Oracle: `taskmgr_ora_1m_perf_1_t10s.png`, `taskmgr_ora_1m_perf_2_t20s.png`, `taskmgr_ora_1m_perf_3_t30s.png`, `taskmgr_ora_1m_perf_4_t40s.png`.

Nhóm đã xóa 4 ảnh lỗi: `taskmgr_pg_wallet_1m_4_t26s.png` (ảnh bị ô xem trước thanh tác vụ che một phần) và `taskmgr_ora_1m_1_t10s.png`, `taskmgr_ora_1m_2_t20s.png`, `taskmgr_ora_1m_3_t30s.png` (chụp nhầm tab Processes).

**Lần chạy lại để chụp ảnh:** `taskmgr_rerun/` (9 tệp), `taskmgr_rerun_ora/` (9 tệp)

**Nhật ký (`logs/`):** `step2_schema_wallet_100k.txt`, `step2_schema_wallet_1m.txt`, `step3_load_wallet_100k.txt`, `step3_load_wallet_1m.txt`, `step4_security_wallet_100k.txt`, `step4_security_wallet_1m.txt`, `step5_tests_wallet_100k.txt`, `step5_tests_wallet_1m.txt`, `step6_plans_wallet_100k.txt`, `step6_plans_wallet_1m.txt`, `step7_bench_wallet_100k.txt`, `step7_bench_wallet_1m.txt`, `step7_progress.txt`, `step8_chart.txt`, `step9_ora_users.txt`, `step9_ora_users_rerun.txt` (lần lỗi ORA-01940), `step9_ora_users_clean.txt`, `step10_export_csv.txt`, `step10_ora_schema.txt`, `step10_load_oracle.txt`, `step10_ora_security.txt`, `step10_ora_compile_check.txt`, `step11_tests_oracle.txt` (lần 6/7), `step11_tests_oracle_rerun.txt` (lần 7/7), `step12_ora_plans.txt`, `step12_bench_ora_stdout.txt`, `step12_bench_ora_stderr.txt` (rỗng), `step13_compare.txt`

**Tài liệu:** `NHAT_KY_SUA_LOI.md`, `TOM_TAT_KET_QUA.md` (tệp này)

---

## 10. Lỗi đã gặp và cách sửa (chi tiết trong `NHAT_KY_SUA_LOI.md`)

| # | Ở đâu | Lỗi | Sửa |
| --- | --- | --- | --- |
| 1 | `oracle/sql/01_ora_schema.sql` (Bước 10) | `ORA-01031: insufficient privileges` khi tạo `SHIFT_ASSIGNMENTS` (cột IDENTITY cần quyền tạo sequence) | `oracle/sql/00_ora_users.sql`: thêm `CREATE SEQUENCE` vào GRANT cho WALLET |
| 2 | `01_ora_schema.sql`, `03_ora_security.sql` | SQL*Plus gặp lỗi vẫn chạy tiếp và trả exit 0 | Thêm `WHENEVER SQLERROR EXIT SQL.SQLCODE` ở dòng 1. Sau `03` kiểm tra thêm `user_objects` (status ≠ VALID) và `user_errors`: cả hai đều không trả dòng nào |
| 3 | `oracle/python/tests_oracle.py`, dòng 73 (Bước 11) | R1-18 kỳ vọng `ORA-01031`, Oracle 26ai trả `ORA-41900: missing UPDATE privilege on …`, nên chỉ đạt 6/7 | Đổi chuỗi kỳ vọng thành `ERROR ORA-41900`, đạt 7/7 |
| Sự cố | chạy lại `00_ora_users.sql` | `ORA-01940: cannot drop a user who is currently connected` (cửa sổ SQL*Plus SP_01/SYSTEM dùng để chụp Hình 2.1 còn mở) | Không sửa script. Đóng phiên, kiểm tra `v$session`, rồi chạy lại `00` và `01` sạch (exit 0, không có `ORA-`) |

Phần A (PostgreSQL) không phải sửa script nào. Không tham số đo nào bị thay đổi: số lượt, số truy vấn, nhóm ví và cấu hình C0/C1/C2 giữ đúng kịch bản.
