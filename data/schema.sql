PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;
CREATE TABLE IF NOT EXISTS "hosts" (
	"id"	INTEGER,
	"ip_address"	TEXT NOT NULL UNIQUE,
	"hostname"	TEXT,
	PRIMARY KEY("id")
) STRICT;
CREATE TABLE IF NOT EXISTS "icmp_statistics" (
	"id"	INTEGER,
	"host_id"	INTEGER NOT NULL,
	"timestamp"	TEXT NOT NULL,
	"packets_sent"	INTEGER NOT NULL CHECK("packets_sent" > 0),
	"packets_received"	INTEGER NOT NULL CHECK("packets_received" >= 0),
	"rtt_min"	REAL CHECK("rtt_min" >= 0),
	"rtt_max"	REAL CHECK("rtt_max" >= 0),
	"rtt_avg"	REAL CHECK("rtt_avg" >= 0),
	PRIMARY KEY("id"),
	FOREIGN KEY("host_id") REFERENCES "hosts"("id"),
	CHECK("packets_received" <= "packets_sent"),
	CHECK("rtt_min" <= "rtt_avg"),
	CHECK("rtt_avg" <= "rtt_max"),
	CHECK(("packets_received" = 0 AND ("rtt_min" IS NULL AND "rtt_max" IS NULL AND "rtt_avg" IS NULL)) OR ("packets_received" > 0 AND ("rtt_min" IS NOT NULL AND "rtt_max" IS NOT NULL AND "rtt_avg" IS NOT NULL)))
) STRICT;
CREATE TABLE IF NOT EXISTS "network_scans" (
	"id"	INTEGER,
	"timestamp"	TEXT NOT NULL,
	"subnet"	TEXT NOT NULL,
	"max_workers"	INTEGER NOT NULL CHECK("max_workers" > 0),
	"timeout"	REAL NOT NULL CHECK("timeout" > 0),
	PRIMARY KEY("id")
) STRICT;
CREATE TABLE IF NOT EXISTS "network_scan_hosts" (
	"network_scan_id"	INTEGER NOT NULL,
	"host_id"	INTEGER NOT NULL,
	"rtt"	REAL CHECK("rtt" >= 0),
	"mac_address" TEXT,
	"discovery_method" TEXT NOT NULL CHECK ("discovery_method" IN ('ARP', 'ICMP', 'TCP')),
	PRIMARY KEY("network_scan_id","host_id"),
	FOREIGN KEY("host_id") REFERENCES "hosts"("id"),
	FOREIGN KEY("network_scan_id") REFERENCES "network_scans"("id"),
	CHECK(
		(
			"discovery_method" == 'ICMP' AND "rtt" IS NOT NULL AND "mac_address" IS NULL
		) 
			OR
		(
			"discovery_method" == 'ARP' AND "rtt" IS NULL AND "mac_address" IS NOT NULL 
		) 
			OR
		(
			"discovery_method" == 'TCP' AND "rtt" IS NULL AND "mac_address" IS NULL
		)
	)
) STRICT;
CREATE TABLE IF NOT EXISTS "tcp_scans" (
	"id"	INTEGER,
	"host_id"	INTEGER NOT NULL,
	"timestamp"	TEXT NOT NULL,
	"timeout"	REAL NOT NULL CHECK("timeout" > 0),
	PRIMARY KEY("id"),
	FOREIGN KEY("host_id") REFERENCES "hosts"("id")
) STRICT;
CREATE TABLE IF NOT EXISTS "tcp_results" (
	"id"	INTEGER,
	"tcp_scan_id"	INTEGER NOT NULL,
	"port"	INTEGER NOT NULL CHECK("port" >= 1 AND "port" <= 65535),
	"status"	TEXT NOT NULL CHECK("status" IN ('open', 'closed', 'timeout', 'unknown')),
	"banner"	TEXT CHECK("status" = 'open' OR "banner" IS NULL),
	PRIMARY KEY("id"),
	FOREIGN KEY("tcp_scan_id") REFERENCES "tcp_scans"("id")
) STRICT;
CREATE TABLE IF NOT EXISTS "alert_states"(
	"host_id" INTEGER NOT NULL,
	"alert_type" TEXT NOT NULL CHECK("alert_type" IN ('HIGH_LATENCY', 'HIGH_PACKET_LOSS', 'HOST_UNREACHABLE')),
	"state" TEXT NOT NULL CHECK("state" IN ('NORMAL', 'PENDING', 'FIRING')) DEFAULT 'NORMAL',
	"failure_count" INTEGER NOT NULL CHECK("failure_count" >= 0) DEFAULT 0,
	"recovery_count" INTEGER NOT NULL CHECK("recovery_count" >= 0) DEFAULT 0, 
	PRIMARY KEY("host_id", "alert_type"),
	FOREIGN KEY ("host_id") REFERENCES "hosts"("id"),
	CHECK (
		(
			"state" = 'NORMAL'
			AND "failure_count" = 0
			AND "recovery_count" = 0
		)
		OR
		(
			"state" = 'PENDING'
			AND "failure_count" > 0
			AND "recovery_count" = 0
		)
		OR
		(
			"state" = 'FIRING'
			AND "failure_count" = 0
			AND "recovery_count" >= 0
		)
	)
) STRICT;
CREATE TABLE IF NOT EXISTS "alerts" (
    "id" INTEGER NOT NULL,
    "host_id" INTEGER NOT NULL,
    "alert_type" TEXT NOT NULL CHECK(
        "alert_type" IN ('HIGH_LATENCY', 'HIGH_PACKET_LOSS', 'HOST_UNREACHABLE')
    ),
    "severity" TEXT NOT NULL CHECK(
        "severity" IN ('WARNING', 'CRITICAL')
    ),
    "triggered_at" TEXT NOT NULL,
    "acknowledged_at" TEXT DEFAULT NULL CHECK(
        "acknowledged_at" IS NULL OR "acknowledged_at" >= "triggered_at"
    ),
    "resolved_at" TEXT CHECK(
        "resolved_at" IS NULL OR "resolved_at" >= "triggered_at"
    ),
    FOREIGN KEY("host_id") REFERENCES "hosts"("id"),
    PRIMARY KEY("id")
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS "unique_active_alert"
ON "alerts" ("host_id", "alert_type")
WHERE "resolved_at" IS NULL;
CREATE TABLE IF NOT EXISTS "alert_config" (
    "id" INTEGER NOT NULL CHECK("id" = 1),
    "latency_threshold" REAL NOT NULL DEFAULT 100.0
        CHECK("latency_threshold" > 0),
    "packet_loss_threshold" REAL NOT NULL DEFAULT 25.0
        CHECK("packet_loss_threshold" > 0 AND "packet_loss_threshold" <= 100),
    "failure_threshold" INTEGER NOT NULL DEFAULT 3
        CHECK("failure_threshold" > 0),
    "recovery_threshold" INTEGER NOT NULL DEFAULT 3
        CHECK("recovery_threshold" > 0),
    PRIMARY KEY("id")
) STRICT;

INSERT INTO "alert_config" ("id")
VALUES (1)
ON CONFLICT("id") DO NOTHING;
CREATE TABLE IF NOT EXISTS "notifications" (
    "id" INTEGER NOT NULL,
    "alert_id" INTEGER NOT NULL,
    "event_type" TEXT NOT NULL CHECK(
        "event_type" IN ('TRIGGER', 'RESOLVE')
    ),
    "message" TEXT NOT NULL CHECK(length(trim("message")) > 0),
    "created_at" TEXT NOT NULL,
    "read_at" TEXT DEFAULT NULL CHECK(
        "read_at" IS NULL OR "read_at" >= "created_at"
    ),
    PRIMARY KEY("id"),
    FOREIGN KEY("alert_id") REFERENCES "alerts"("id"),
    UNIQUE("alert_id", "event_type")
) STRICT;
CREATE INDEX IF NOT EXISTS "idx_unread_notifications"
ON "notifications" ("created_at" DESC)
WHERE "read_at" IS NULL;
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