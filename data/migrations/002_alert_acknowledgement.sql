PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

ALTER TABLE "alerts"
ADD COLUMN "acknowledged_at" TEXT DEFAULT NULL
CHECK(
    "acknowledged_at" IS NULL
    OR "acknowledged_at" >= "triggered_at"
);

COMMIT;