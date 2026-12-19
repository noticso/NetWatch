import sqlite3

from unittest.mock import patch, MagicMock

from netwatch.database import (
    get_connection,
    create_notification,
    create_host,
    upsert_host,
    update_host_hostname,
    get_host_by_ip
)

from tests.test_notifications import (
    test_db,
    expect_exception
)


IP = "192.168.1.10"
HOST = "test-host"
STAMP = "2026-01-01T10:00:00.000Z"


# Test 01 - Connection Configuration

def dq01():
    connection = MagicMock()
    cursor = connection.execute.return_value

    with patch(
        "netwatch.database.sqlite3.connect",
        return_value=connection
    ) as connect:
        result = get_connection("test.db", False)

    connect.assert_called_once_with(
        "test.db", check_same_thread=False
    )

    connection.execute.assert_called_once_with(
        "PRAGMA foreign_keys = ON"
    )

    cursor.close.assert_called_once()
    connection.close.assert_not_called()

    assert result is connection


# Test 02 - Connection Configuration Failure

def dq02():
    connection = MagicMock()

    connection.execute.side_effect = sqlite3.OperationalError(
        "PRAGMA failed"
    )

    with patch(
        "netwatch.database.sqlite3.connect",
        return_value=connection
    ):
        expect_exception(
            sqlite3.OperationalError,
            get_connection,
            "test.db"
        )

    connection.close.assert_called_once()


# Test 03 - Missing Notification ID

def dq03():
    connection = MagicMock()
    cursor = connection.execute.return_value
    cursor.lastrowid = None

    expect_exception(
        RuntimeError,
        create_notification,
        connection,
        1,
        "TRIGGER",
        "Test notification",
        STAMP
    )

    cursor.close.assert_called_once()


# Test 04 - Create Host Normalization

def dq04():
    with test_db() as connection:
        create_host(connection, IP, IP)

        host = get_host_by_ip(connection, IP)

        assert host["hostname"] is None


# Test 05 - Upsert Host Normalization

def dq05():
    with test_db() as connection:
        upsert_host(connection, IP, IP)

        host = get_host_by_ip(connection, IP)

        assert host["hostname"] is None


# Test 06 - Update Host Normalization

def dq06():
    with test_db() as connection:
        create_host(connection, IP, HOST)

        assert update_host_hostname(
            connection, IP, IP
        ) is True

        host = get_host_by_ip(connection, IP)

        assert host["hostname"] is None


# Test 07 - Upsert Preserves Existing Hostname

def dq07():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        assert upsert_host(
            connection, IP, IP
        ) == host_id

        host = get_host_by_ip(connection, IP)

        assert host["hostname"] == HOST


# Test 08 - Valid Hostname Preservation

def dq08():
    with test_db() as connection:
        create_host(connection, IP, HOST)

        assert get_host_by_ip(
            connection, IP
        )["hostname"] == HOST

        upsert_host(connection, IP, "updated-host")

        assert get_host_by_ip(
            connection, IP
        )["hostname"] == "updated-host"

        update_host_hostname(connection, IP, "final-host")

        assert get_host_by_ip(
            connection, IP
        )["hostname"] == "final-host"


TESTS = [
    ("Connection Configuration", dq01),
    ("Connection Configuration Failure", dq02),
    ("Missing Notification ID", dq03),
    ("Create Host Normalization", dq04),
    ("Upsert Host Normalization", dq05),
    ("Update Host Normalization", dq06),
    ("Upsert Preserves Existing Hostname", dq07),
    ("Valid Hostname Preservation", dq08)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test DQ-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test DQ-{index:02d} {name} - FAILED")
            raise

    print()
    print(f"ALL {len(TESTS)} DATABASE QUALITY TESTS PASSED")


if __name__ == "__main__":
    main()