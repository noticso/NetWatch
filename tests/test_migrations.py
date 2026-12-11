
import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager


# CONSTANTS

ROOT = Path(__file__).resolve().parent.parent

MIGRATION_PATH = (
    ROOT / "data" / "migrations" /
    "001_advanced_discovery.sql"
)

LEGACY_SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE hosts (
    id INTEGER PRIMARY KEY,
    ip_address TEXT NOT NULL UNIQUE
) STRICT;

CREATE TABLE network_scans (
    id INTEGER PRIMARY KEY
) STRICT;

CREATE TABLE network_scan_hosts (
    network_scan_id INTEGER NOT NULL,
    host_id INTEGER NOT NULL,
    rtt REAL NOT NULL CHECK(rtt >= 0),

    PRIMARY KEY(network_scan_id, host_id),

    FOREIGN KEY(host_id) REFERENCES hosts(id),
    FOREIGN KEY(network_scan_id)
        REFERENCES network_scans(id)
) STRICT;

INSERT INTO hosts VALUES
    (1, '192.168.1.1'),
    (2, '192.168.1.12'),
    (3, '192.168.1.25'),
    (4, '192.168.1.30');

INSERT INTO network_scans VALUES (1);

INSERT INTO network_scan_hosts VALUES
    (1, 1, 12.5),
    (1, 2, 25.0);
"""

HOSTNAME_MIGRATION_PATH = (
    ROOT / "data" / "migrations" /
    "003_normalize_hostnames.sql"
)
# HELPERS

@contextmanager
def test_db():
    with TemporaryDirectory() as directory:
        path = Path(directory) / "migration_test.db"
        connection = sqlite3.connect(path)

        try:
            connection.executescript(LEGACY_SCHEMA)
            yield connection
        finally:
            connection.close()


def migrate(connection):
    script = MIGRATION_PATH.read_text(
        encoding="utf-8"
    )

    try:
        connection.executescript(script)
    except Exception:
        connection.rollback()
        raise


def get_records(connection):
    return connection.execute("""
        SELECT *
        FROM network_scan_hosts
        ORDER BY network_scan_id, host_id
    """).fetchall()


def expect_integrity_error(connection, query, params):
    try:
        connection.execute(query, params)
    except sqlite3.IntegrityError:
        connection.rollback()
        return

    raise AssertionError("Expected IntegrityError")


def insert_host(connection, host_id, rtt, mac, method):
    connection.execute("""
        INSERT INTO network_scan_hosts (
            network_scan_id,
            host_id,
            rtt,
            mac_address,
            discovery_method
        )
        VALUES (?, ?, ?, ?, ?)
    """, (1, host_id, rtt, mac, method))
@contextmanager
def hostname_test_db():
    connection = sqlite3.connect(":memory:")

    try:
        schema = ROOT / "data" / "schema.sql"

        connection.executescript(
            schema.read_text(encoding="utf-8")
        )

        connection.executemany(
            """
            INSERT INTO hosts (id, ip_address, hostname)
            VALUES (?, ?, ?);
            """,
            [
                (1, "192.168.1.10", "192.168.1.10"),
                (2, "192.168.1.20", "desktop-pc"),
                (3, "192.168.1.30", None)
            ]
        )

        connection.execute("""
            INSERT INTO icmp_statistics (
                host_id,
                timestamp,
                packets_sent,
                packets_received,
                rtt_min,
                rtt_max,
                rtt_avg
            )
            VALUES (1, '2026-12-10T12:00:00Z',
                    4, 4, 10.0, 20.0, 15.0);
        """)

        connection.commit()

        yield connection

    finally:
        connection.close()


def migrate_hostnames(connection):
    try:
        connection.executescript(
            HOSTNAME_MIGRATION_PATH.read_text(
                encoding="utf-8"
            )
        )
    except Exception:
        connection.rollback()
        raise


# TESTS

def mig01():
    assert MIGRATION_PATH.is_file()


def mig02():
    with test_db() as connection:
        migrate(connection)

        columns = connection.execute("""
            PRAGMA table_info(network_scan_hosts)
        """).fetchall()

        names = [column[1] for column in columns]

        assert names == [
            "network_scan_id",
            "host_id",
            "rtt",
            "mac_address",
            "discovery_method"
        ]

        properties = {
            column[1]: column
            for column in columns
        }

        assert properties["rtt"][3] == 0
        assert properties["mac_address"][3] == 0
        assert properties["discovery_method"][3] == 1


def mig03():
    with test_db() as connection:
        original = get_records(connection)

        migrate(connection)

        migrated = get_records(connection)

        assert len(original) == len(migrated)

        assert [
            row[:3] for row in migrated
        ] == original


def mig04():
    with test_db() as connection:
        migrate(connection)

        assert get_records(connection) == [
            (1, 1, 12.5, None, "ICMP"),
            (1, 2, 25.0, None, "ICMP")
        ]


def mig05():
    with test_db() as connection:
        migrate(connection)

        assert connection.execute(
            "PRAGMA foreign_keys"
        ).fetchone()[0] == 1

        assert connection.execute(
            "PRAGMA foreign_key_check"
        ).fetchall() == []

        expect_integrity_error(
            connection,
            """
            INSERT INTO network_scan_hosts
            VALUES (?, ?, ?, ?, ?)
            """,
            (1, 999, 12.5, None, "ICMP")
        )


def mig06():
    with test_db() as connection:
        migrate(connection)

        insert_host(
            connection,
            3,
            None,
            "aa:bb:cc:dd:ee:ff",
            "ARP"
        )

        insert_host(
            connection,
            4,
            None,
            None,
            "TCP"
        )

        connection.commit()

        assert get_records(connection) == [
            (1, 1, 12.5, None, "ICMP"),
            (1, 2, 25.0, None, "ICMP"),
            (1, 3, None, "aa:bb:cc:dd:ee:ff", "ARP"),
            (1, 4, None, None, "TCP")
        ]


def mig07():
    with test_db() as connection:
        migrate(connection)

        invalid_records = [
            (1, 3, None, None, "ICMP"),
            (1, 3, -5.0, None, "ICMP"),
            (1, 3, 10.0, "aa:bb:cc:dd:ee:ff", "ICMP"),
            (1, 3, None, None, "ARP"),
            (1, 3, 10.0, "aa:bb:cc:dd:ee:ff", "ARP"),
            (1, 3, 10.0, None, "TCP"),
            (1, 3, None, "aa:bb:cc:dd:ee:ff", "TCP"),
            (1, 3, None, None, "UDP"),
            (1, 3, None, None, None)
        ]

        for record in invalid_records:
            expect_integrity_error(
                connection,
                """
                INSERT INTO network_scan_hosts
                VALUES (?, ?, ?, ?, ?)
                """,
                record
            )


def mig08():
    with test_db() as connection:
        migrate(connection)

        tables = connection.execute("""
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
        """).fetchall()

        names = {row[0] for row in tables}

        assert "network_scan_hosts" in names
        assert "network_scan_hosts_new" not in names

        assert connection.execute(
            "PRAGMA integrity_check"
        ).fetchone()[0] == "ok"

        assert not connection.in_transaction


def mig09():
    assert HOSTNAME_MIGRATION_PATH.is_file()


def mig10():
    with hostname_test_db() as connection:
        migrate_hostnames(connection)

        result = connection.execute(
            """
            SELECT hostname
            FROM hosts
            WHERE id = 1;
            """
        ).fetchone()

        assert result == (None,)

        assert connection.execute("""
            SELECT COUNT(*)
            FROM hosts
            WHERE hostname = ip_address;
        """).fetchone()[0] == 0


def mig11():
    with hostname_test_db() as connection:
        original_history = connection.execute(
            "SELECT * FROM icmp_statistics;"
        ).fetchall()

        migrate_hostnames(connection)

        assert connection.execute("""
            SELECT id, hostname
            FROM hosts
            ORDER BY id;
        """).fetchall() == [
            (1, None),
            (2, "desktop-pc"),
            (3, None)
        ]

        assert connection.execute(
            "SELECT * FROM icmp_statistics;"
        ).fetchall() == original_history

        assert connection.execute(
            "PRAGMA integrity_check;"
        ).fetchone()[0] == "ok"

        assert connection.execute(
            "PRAGMA foreign_key_check;"
        ).fetchall() == []


def mig12():
    with hostname_test_db() as connection:
        migrate_hostnames(connection)

        first_result = connection.execute(
            "SELECT * FROM hosts ORDER BY id;"
        ).fetchall()

        migrate_hostnames(connection)

        second_result = connection.execute(
            "SELECT * FROM hosts ORDER BY id;"
        ).fetchall()

        assert first_result == second_result
        assert not connection.in_transaction

# TEST REGISTRY

TESTS = [
    (mig01, "Migration File Availability"),
    (mig02, "Schema Migration"),
    (mig03, "Legacy Data Preservation"),
    (mig04, "Default Discovery Values"),
    (mig05, "Foreign Key Integrity"),
    (mig06, "ARP and TCP Persistence"),
    (mig07, "Discovery Constraints"),
    (mig08, "Database Integrity"),
    (mig09, "Hostname Migration File Availability"),
    (mig10, "Legacy Hostname Normalization"),
    (mig11, "Hostname Migration Data Preservation"),
    (mig12, "Hostname Migration Idempotency"),
]


# TEST RUNNER

if __name__ == "__main__":
    passed = 0

    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(
                f"Test MIG-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test MIG-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

    print(f"\nTests passed: {passed}/{len(TESTS)}")

    if passed != len(TESTS):
        raise SystemExit(1)
