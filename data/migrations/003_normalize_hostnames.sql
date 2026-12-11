BEGIN TRANSACTION;

UPDATE hosts
SET hostname = NULL
WHERE hostname = ip_address;

COMMIT;