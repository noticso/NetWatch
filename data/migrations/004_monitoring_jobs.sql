PRAGMA foreign_keys = ON;

BEGIN TRANSACTION;

CREATE TABLE IF NOT EXISTS "monitoring_jobs" (
    "host_id" INTEGER PRIMARY KEY,
    "interval" INTEGER NOT NULL
        CHECK ("interval" BETWEEN 10 AND 86400),
    "paused" INTEGER NOT NULL DEFAULT 0
        CHECK ("paused" IN (0, 1)),
    "last_run_time" TEXT,
    FOREIGN KEY ("host_id") REFERENCES "hosts"("id")
) STRICT;

COMMIT;