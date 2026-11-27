-- C1 (Oracle): BẬT VPD trên cùng chỉ mục nền. C0 -> C1 đo riêng chi phí của VPD.
BEGIN
  FOR p IN (SELECT object_name, policy_name FROM user_policies) LOOP
    DBMS_RLS.ENABLE_POLICY('WALLET', p.object_name, p.policy_name, TRUE);
  END LOOP;
END;
/
BEGIN
  EXECUTE IMMEDIATE 'DROP INDEX ix_tx_wallet_time';
EXCEPTION WHEN OTHERS THEN
  IF SQLCODE != -1418 THEN RAISE; END IF;   -- ORA-01418: chỉ mục không tồn tại
END;
/
