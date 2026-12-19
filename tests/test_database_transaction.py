import sqlite3

from contextlib import closing
from unittest.mock import patch, MagicMock

from netwatch.database import (
    database_transaction,
    get_connection,
    upsert_host,
    get_hosts
)

from tests.test_notifications import (
    temporary_database,
    expect_exception
)


IP = "192.168.1.10"


# Test 01 - Successful Commit

def tx01():
    with temporary_database() as db_path:
        with database_transaction(db_path) as connection:
            host_id = upsert_host(connection, IP, "test-host")

        with closing(get_connection(db_path)) as connection:
            assert get_hosts(connection) == [{
                "id": host_id,
                "ip_address": IP,
                "hostname": "test-host"
            }]


# Test 02 - Transaction Rollback

def tx02():
    with temporary_database() as db_path:
        try:
            with database_transaction(db_path) as connection:
                upsert_host(connection, IP)
                raise RuntimeError("Simulated failure")

        except RuntimeError as error:
            assert str(error) == "Simulated failure"

        else:
            raise AssertionError("Exception must be propagated")

        with closing(get_connection(db_path)) as connection:
            assert get_hosts(connection) == []


# Test 03 - Connection Closed After Success

def tx03():
    with temporary_database() as db_path:
        with database_transaction(db_path) as connection:
            upsert_host(connection, IP)

        expect_exception(
            sqlite3.ProgrammingError,
            connection.execute,
            "SELECT 1"
        )


# Test 04 - Connection Closed After Failure

def tx04():
    with temporary_database() as db_path:
        try:
            with database_transaction(db_path) as connection:
                raise RuntimeError("Simulated failure")

        except RuntimeError:
            pass

        else:
            raise AssertionError("Expected RuntimeError")

        expect_exception(
            sqlite3.ProgrammingError,
            connection.execute,
            "SELECT 1"
        )


# Test 05 - Connection Acquisition Failure

def tx05():
    with patch(
        "netwatch.database.get_connection",
        side_effect=sqlite3.OperationalError("Connection failed")
    ):
        try:
            with database_transaction("invalid.db"):
                raise AssertionError("Block must not execute")

        except sqlite3.OperationalError as error:
            assert str(error) == "Connection failed"

        else:
            raise AssertionError("Expected OperationalError")


# Test 06 - Commit Failure

def tx06():
    connection = MagicMock()

    connection.commit.side_effect = sqlite3.OperationalError(
        "Commit failed"
    )

    with patch(
        "netwatch.database.get_connection",
        return_value=connection
    ):
        try:
            with database_transaction("test.db") as result:
                assert result is connection

        except sqlite3.OperationalError as error:
            assert str(error) == "Commit failed"

        else:
            raise AssertionError("Expected OperationalError")

    connection.commit.assert_called_once()
    connection.rollback.assert_called_once()
    connection.close.assert_called_once()


TESTS = [
    ("Successful Commit", tx01),
    ("Transaction Rollback", tx02),
    ("Connection Closed After Success", tx03),
    ("Connection Closed After Failure", tx04),
    ("Connection Acquisition Failure", tx05),
    ("Commit Failure", tx06)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test TX-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test TX-{index:02d} {name} - FAILED")
            raise

    print()
    print(f"ALL {len(TESTS)} TRANSACTION TESTS PASSED")


if __name__ == "__main__":
    main()