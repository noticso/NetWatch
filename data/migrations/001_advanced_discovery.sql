PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;
CREATE TABLE "network_scan_hosts_new" (
    "network_scan_id" INTEGER NOT NULL,
    "host_id" INTEGER NOT NULL,
    "rtt" REAL CHECK("rtt" >= 0),
    "mac_address" TEXT,
    "discovery_method" TEXT NOT NULL
        CHECK("discovery_method" IN ('ARP', 'ICMP', 'TCP')),

    PRIMARY KEY("network_scan_id", "host_id"),

    FOREIGN KEY("host_id") REFERENCES "hosts"("id"),
    FOREIGN KEY("network_scan_id") REFERENCES "network_scans"("id"),

    CHECK(
        ("discovery_method" = 'ICMP' AND "rtt" IS NOT NULL AND "mac_address" IS NULL)
        OR
        ("discovery_method" = 'ARP' AND "rtt" IS NULL AND "mac_address" IS NOT NULL)
        OR
        ("discovery_method" = 'TCP' AND "rtt" IS NULL AND "mac_address" IS NULL)
    )
) STRICT;
INSERT INTO "network_scan_hosts_new" (
    "network_scan_id",
    "host_id",
    "rtt",
    "mac_address",
    "discovery_method"
)
SELECT     
    "network_scan_id",
    "host_id",
    "rtt",
    NULL,
    'ICMP'
FROM "network_scan_hosts";
DROP TABLE "network_scan_hosts";
ALTER TABLE "network_scan_hosts_new" RENAME TO "network_scan_hosts";
COMMIT;