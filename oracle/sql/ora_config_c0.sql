-- C0 (Oracle): TẮT VPD, giữ chỉ mục nền. Câu truy vấn đo giống hệt ở C0/C1/C2.
BEGIN
  FOR p IN (SELECT object_name, policy_name FROM user_policies) LOOP
    DBMS_RLS.ENABLE_POLICY('WALLET', p.object_name, p.policy_name, FALSE);
  END LOOP;
END;
/
BEGIN
  EXECUTE IMMEDIATE 'DROP INDEX ix_tx_wallet_time';
EXCEPTION WHEN OTHERS THEN
  IF SQLCODE != -1418 THEN RAISE; END IF;   -- ORA-01418: chỉ mục không tồn tại
END;
/
