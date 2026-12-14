from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from netwatch.database import (
    initialize_database,
    get_connection,
    upsert_host,
    get_tcp_scan_results
)

from netwatch.services import (
    get_service_name,
    identify_service
)

from api.schemas.history import TCPScanResultResponse
from api.routers.history import router


# ============================================================
# CONSTANTS
# ============================================================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOST = "192.168.1.10"
TIMESTAMP = "2026-12-14T12:00:00+00:00"


# ============================================================
# HELPERS
# ============================================================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            yield db_path, connection
        finally:
            connection.close()


@contextmanager
def http_client(db_path):
    app = FastAPI()
    app.include_router(router)

    with patch(
        "api.dependencies.get_db_path",
        return_value=db_path
    ):
        with TestClient(app) as client:
            yield client


def insert_scan(connection):
    host_id = upsert_host(connection, HOST)

    cursor = connection.execute(
        """
        INSERT INTO tcp_scans (
            host_id,
            timestamp,
            timeout
        )
        VALUES (?, ?, ?);
        """,
        (host_id, TIMESTAMP, 2.0)
    )

    try:
        return cursor.lastrowid
    finally:
        cursor.close()


def insert_result(
    connection,
    scan_id,
    port,
    status,
    banner=None
):
    cursor = connection.execute(
        """
        INSERT INTO tcp_results (
            tcp_scan_id,
            port,
            status,
            banner
        )
        VALUES (?, ?, ?, ?);
        """,
        (scan_id, port, status, banner)
    )

    try:
        return cursor.lastrowid
    finally:
        cursor.close()


def expected_result(
    result_id,
    scan_id,
    port,
    status,
    service=None,
    banner=None
):
    return {
        "id": result_id,
        "tcp_scan_id": scan_id,
        "port": port,
        "status": status,
        "banner": banner,
        "service": service
    }


# ============================================================
# DATABASE TESTS
# ============================================================

# TCP-S01 — Known Service

def service01():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        result_id = insert_result(
            connection,
            scan_id,
            22,
            "open"
        )

        assert get_tcp_scan_results(
            connection, scan_id
        ) == [
            expected_result(
                result_id,
                scan_id,
                22,
                "open",
                "ssh"
            )
        ]


# TCP-S02 — Unknown Service

def service02():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        insert_result(
            connection,
            scan_id,
            49152,
            "open"
        )

        results = get_tcp_scan_results(
            connection, scan_id
        )

        assert results[0]["service"] == "unknown"


# TCP-S03 — Closed Port

def service03():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        insert_result(
            connection,
            scan_id,
            443,
            "closed"
        )

        results = get_tcp_scan_results(
            connection, scan_id
        )

        assert results[0]["service"] is None


# TCP-S04 — Timeout Port

def service04():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        insert_result(
            connection,
            scan_id,
            3306,
            "timeout"
        )

        results = get_tcp_scan_results(
            connection, scan_id
        )

        assert results[0]["service"] is None


# TCP-S05 — Unknown Port Status

def service05():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        insert_result(
            connection,
            scan_id,
            5432,
            "unknown"
        )

        results = get_tcp_scan_results(
            connection, scan_id
        )

        assert results[0]["service"] is None


# TCP-S06 — Empty Scan Results

def service06():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        assert get_tcp_scan_results(
            connection, scan_id
        ) == []

        assert get_tcp_scan_results(
            connection, 99999
        ) == []


# TCP-S07 — Multiple Port Results

def service07():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        cases = [
            (22, "open", "ssh"),
            (80, "open", "http"),
            (443, "closed", None),
            (3306, "timeout", None),
            (5432, "unknown", None),
            (49152, "open", "unknown")
        ]

        expected = []

        for port, status, service in cases:
            result_id = insert_result(
                connection,
                scan_id,
                port,
                status
            )

            expected.append(
                expected_result(
                    result_id,
                    scan_id,
                    port,
                    status,
                    service
                )
            )

        assert get_tcp_scan_results(
            connection, scan_id
        ) == expected


# TCP-S08 — Banner Preservation

def service08():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        banner = "SSH-2.0-OpenSSH_9.6"

        result_id = insert_result(
            connection,
            scan_id,
            22,
            "open",
            banner
        )

        assert get_tcp_scan_results(
            connection, scan_id
        ) == [
            expected_result(
                result_id,
                scan_id,
                22,
                "open",
                "ssh",
                banner
            )
        ]


# TCP-S09 — Legacy Scan Compatibility

def service09():
    with temporary_database() as (db_path, connection):
        scan_id = insert_scan(connection)

        result_id = insert_result(
            connection,
            scan_id,
            80,
            "open"
        )

        connection.commit()

        reopened_connection = get_connection(db_path)

        try:
            assert get_tcp_scan_results(
                reopened_connection,
                scan_id
            ) == [
                expected_result(
                    result_id,
                    scan_id,
                    80,
                    "open",
                    "http"
                )
            ]

        finally:
            reopened_connection.close()


# TCP-S10 — No Network Connections

def service10():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        insert_result(
            connection,
            scan_id,
            22,
            "open"
        )

        insert_result(
            connection,
            scan_id,
            80,
            "closed"
        )

        with (
            patch("netwatch.services.socket.socket") as socket_mock,
            patch("netwatch.services.grab_banner") as banner_mock,
            patch(
                "netwatch.database.get_service_name",
                wraps=get_service_name
            ) as resolver
        ):
            results = get_tcp_scan_results(
                connection,
                scan_id
            )

            assert results[0]["service"] == "ssh"
            assert results[1]["service"] is None

            socket_mock.assert_not_called()
            banner_mock.assert_not_called()

            resolver.assert_called_once_with(22)


# ============================================================
# PYDANTIC RESPONSE MODELS
# ============================================================

# TCP-S11 — Response Schema

def service11():
    expected = expected_result(
        1,
        1,
        22,
        "open",
        "ssh",
        "SSH-2.0"
    )

    response = TCPScanResultResponse(**expected)

    assert response.model_dump() == expected


# TCP-S12 — Nullable Service

def service12():
    expected = expected_result(
        1,
        1,
        443,
        "closed"
    )

    response = TCPScanResultResponse(**expected)

    assert response.service is None
    assert response.model_dump() == expected


# TCP-S13 — Required Service Field

def service13():
    incomplete = expected_result(
        1,
        1,
        22,
        "open",
        "ssh"
    )

    del incomplete["service"]

    try:
        TCPScanResultResponse(**incomplete)

    except ValidationError as error:
        assert any(
            item["loc"] == ("service",)
            and item["type"] == "missing"
            for item in error.errors()
        )

    else:
        raise AssertionError(
            "Missing service field accepted"
        )


# ============================================================
# HTTP API TESTS
# ============================================================

# TCP-S14 — HTTP Response Contract

def service14():
    with temporary_database() as (db_path, connection):
        scan_id = insert_scan(connection)

        first = insert_result(
            connection,
            scan_id,
            22,
            "open",
            "SSH-2.0"
        )

        second = insert_result(
            connection,
            scan_id,
            443,
            "closed"
        )

        third = insert_result(
            connection,
            scan_id,
            49152,
            "open"
        )

        connection.commit()

        expected = [
            expected_result(
                first,
                scan_id,
                22,
                "open",
                "ssh",
                "SSH-2.0"
            ),
            expected_result(
                second,
                scan_id,
                443,
                "closed"
            ),
            expected_result(
                third,
                scan_id,
                49152,
                "open",
                "unknown"
            )
        ]

        with http_client(db_path) as client:
            response = client.get(
                f"/history/tcp/{scan_id}"
            )

        assert response.status_code == 200
        assert response.json() == expected


# ============================================================
# SERVICE IDENTIFICATION CONSISTENCY
# ============================================================

# TCP-S15 — Service Identification Consistency

def service15():
    with temporary_database() as (_, connection):
        scan_id = insert_scan(connection)

        cases = [
            (21, "ftp"),
            (22, "ssh"),
            (53, "dns"),
            (80, "http"),
            (443, "https"),
            (445, "smb"),
            (3306, "mysql"),
            (3389, "rdp"),
            (5432, "postgresql"),
            (8080, "http-alt"),
            (49152, "unknown")
        ]

        for port, _ in cases:
            insert_result(
                connection,
                scan_id,
                port,
                "open"
            )

        history = get_tcp_scan_results(
            connection,
            scan_id
        )

        assert len(history) == len(cases)

        with patch(
            "netwatch.services.grab_banner",
            return_value=None
        ):
            for row, (port, expected) in zip(history, cases):
                identified = identify_service(
                    HOST,
                    port
                )

                assert row["port"] == port

                assert (
                    row["service"]
                    == identified["service"]
                    == get_service_name(port)
                    == expected
                )


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (service01, "Known Service"),
    (service02, "Unknown Service"),
    (service03, "Closed Port"),
    (service04, "Timeout Port"),
    (service05, "Unknown Port Status"),
    (service06, "Empty Scan Results"),
    (service07, "Multiple Port Results"),
    (service08, "Banner Preservation"),
    (service09, "Legacy Scan Compatibility"),
    (service10, "No Network Connections"),
    (service11, "Response Schema"),
    (service12, "Nullable Service"),
    (service13, "Required Service Field"),
    (service14, "HTTP Response Contract"),
    (service15, "Service Identification Consistency")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — TCP SERVICE NORMALIZATION TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test TCP-S{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test TCP-S{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} TCP SERVICE NORMALIZATION TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()