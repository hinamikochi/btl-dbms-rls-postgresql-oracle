-- C2 (Oracle): giữ C1 và thêm đúng một chỉ mục B-tree ghép.
BEGIN
  FOR p IN (SELECT object_name, policy_name FROM user_policies) LOOP
    DBMS_RLS.ENABLE_POLICY('WALLET', p.object_name, p.policy_name, TRUE);
  END LOOP;
END;
/
BEGIN
  EXECUTE IMMEDIATE 'CREATE INDEX ix_tx_wallet_time ON transactions (wallet_id, occurred_at DESC, transaction_id DESC)';
EXCEPTION WHEN OTHERS THEN
  IF SQLCODE != -955 THEN RAISE; END IF;    -- ORA-00955: tên đã được dùng
END;
/
