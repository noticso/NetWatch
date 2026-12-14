from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from unittest.mock import patch
from math import isclose

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from netwatch.database import (
    initialize_database,
    get_connection,
    upsert_host,
    save_icmp_statistics,
    get_latest_icmp_summary
)

from api.schemas.history import LatestICMPSummaryResponse
from api.routers.history import router


# ============================================================
# CONSTANTS
# ============================================================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

IP_1 = "192.168.1.10"
IP_2 = "192.168.1.20"
IP_3 = "192.168.1.30"

T1 = "2026-12-14T10:00:00+00:00"
T2 = "2026-12-14T10:05:00+00:00"
T3 = "2026-12-14T10:10:00+00:00"

ENDPOINT = "/history/icmp/latest"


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


def insert_measurement(
    connection,
    host_id,
    timestamp=T1,
    sent=4,
    received=4,
    rtt_avg=15.0
):
    if received == 0:
        statistics = {
            "packets_sent": sent,
            "packets_received": received,
            "rtt_min": None,
            "rtt_max": None,
            "rtt_avg": None
        }
    else:
        statistics = {
            "packets_sent": sent,
            "packets_received": received,
            "rtt_min": rtt_avg - 5.0,
            "rtt_max": rtt_avg + 5.0,
            "rtt_avg": rtt_avg
        }

    return save_icmp_statistics(
        connection,
        host_id,
        timestamp,
        statistics
    )


def expected_summary(
    host_id,
    ip_address,
    timestamp=None,
    rtt_min=None,
    rtt_max=None,
    rtt_avg=None,
    packet_loss=None
):
    return {
        "host_id": host_id,
        "ip_address": ip_address,
        "timestamp": timestamp,
        "rtt_min": rtt_min,
        "rtt_max": rtt_max,
        "rtt_avg": rtt_avg,
        "packet_loss": packet_loss
    }


# ============================================================
# DATABASE TESTS
# ============================================================

# ICMP-S01 — Empty Database

def summary01():
    with temporary_database() as (_, connection):
        assert get_latest_icmp_summary(connection) == []


# ICMP-S02 — Unmonitored Host

def summary02():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        result = get_latest_icmp_summary(connection)

        assert result == [
            expected_summary(host_id, IP_1)
        ]


# ICMP-S03 — Single Measurement

def summary03():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(connection, host_id)

        result = get_latest_icmp_summary(connection)

        assert result == [
            expected_summary(
                host_id,
                IP_1,
                T1,
                10.0,
                20.0,
                15.0,
                0.0
            )
        ]


# ICMP-S04 — Multiple Measurements

def summary04():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection, host_id, T1, rtt_avg=10.0
        )

        insert_measurement(
            connection, host_id, T3, rtt_avg=30.0
        )

        insert_measurement(
            connection, host_id, T2, rtt_avg=20.0
        )

        result = get_latest_icmp_summary(connection)

        assert len(result) == 1
        assert result[0]["timestamp"] == T3
        assert result[0]["rtt_avg"] == 30.0


# ICMP-S05 — Timestamp Tie

def summary05():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        first_id = insert_measurement(
            connection, host_id, T1, rtt_avg=10.0
        )

        second_id = insert_measurement(
            connection, host_id, T1, rtt_avg=25.0
        )

        assert second_id > first_id

        result = get_latest_icmp_summary(connection)

        assert len(result) == 1
        assert result[0]["timestamp"] == T1
        assert result[0]["rtt_avg"] == 25.0


# ICMP-S06 — Multiple Hosts

def summary06():
    with temporary_database() as (_, connection):
        first = upsert_host(connection, IP_1)
        second = upsert_host(connection, IP_2)
        third = upsert_host(connection, IP_3)

        for host_id in (first, second, third):
            insert_measurement(
                connection, host_id, T1
            )

            insert_measurement(
                connection, host_id, T2
            )

        result = get_latest_icmp_summary(connection)

        assert len(result) == 3

        assert {
            row["host_id"] for row in result
        } == {first, second, third}

        assert all(
            row["timestamp"] == T2
            for row in result
        )


# ICMP-S07 — Zero Packet Loss

def summary07():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection,
            host_id,
            sent=4,
            received=4
        )

        result = get_latest_icmp_summary(connection)

        assert result[0]["packet_loss"] == 0.0


# ICMP-S08 — Partial Packet Loss

def summary08():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection,
            host_id,
            sent=4,
            received=3
        )

        result = get_latest_icmp_summary(connection)

        assert result[0]["packet_loss"] == 25.0


# ICMP-S09 — Total Packet Loss

def summary09():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection,
            host_id,
            sent=4,
            received=0
        )

        result = get_latest_icmp_summary(connection)

        assert result == [
            expected_summary(
                host_id,
                IP_1,
                timestamp=T1,
                packet_loss=100.0
            )
        ]


# ICMP-S10 — Fractional Packet Loss

def summary10():
    with temporary_database() as (_, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection,
            host_id,
            sent=3,
            received=2
        )

        result = get_latest_icmp_summary(connection)

        assert isclose(
            result[0]["packet_loss"],
            100.0 / 3.0
        )


# ICMP-S11 — Mixed Host States

def summary11():
    with temporary_database() as (_, connection):
        online = upsert_host(connection, IP_1)
        offline = upsert_host(connection, IP_2)
        unknown = upsert_host(connection, IP_3)

        insert_measurement(connection, online)

        insert_measurement(
            connection,
            offline,
            received=0
        )

        result = get_latest_icmp_summary(connection)

        assert result == [
            expected_summary(
                online,
                IP_1,
                T1,
                10.0,
                20.0,
                15.0,
                0.0
            ),
            expected_summary(
                offline,
                IP_2,
                timestamp=T1,
                packet_loss=100.0
            ),
            expected_summary(
                unknown,
                IP_3
            )
        ]


# ICMP-S12 — Host Ordering

def summary12():
    with temporary_database() as (_, connection):
        first = upsert_host(connection, IP_3)
        second = upsert_host(connection, IP_1)
        third = upsert_host(connection, IP_2)

        insert_measurement(connection, third)
        insert_measurement(connection, first)
        insert_measurement(connection, second)

        result = get_latest_icmp_summary(connection)

        assert [
            row["host_id"] for row in result
        ] == [first, second, third]

        assert [
            row["ip_address"] for row in result
        ] == [IP_3, IP_1, IP_2]


# ============================================================
# PYDANTIC RESPONSE MODELS
# ============================================================

# ICMP-S13 — Response Schema

def summary13():
    expected = expected_summary(
        1,
        IP_1,
        T1,
        10.0,
        20.0,
        15.0,
        25.0
    )

    response = LatestICMPSummaryResponse(**expected)

    assert response.model_dump() == expected


# ICMP-S14 — Nullable Response

def summary14():
    expected = expected_summary(1, IP_1)

    response = LatestICMPSummaryResponse(**expected)

    assert response.model_dump() == expected


# ICMP-S15 — Required Fields

def summary15():
    expected = expected_summary(1, IP_1)

    for field in expected:
        incomplete = expected.copy()
        del incomplete[field]

        try:
            LatestICMPSummaryResponse(**incomplete)

        except ValidationError as error:
            assert any(
                item["loc"] == (field,)
                and item["type"] == "missing"
                for item in error.errors()
            )

        else:
            raise AssertionError(
                f"Missing required field accepted: {field}"
            )


# ============================================================
# HTTP API TESTS
# ============================================================

# ICMP-S16 — Empty HTTP Response

def summary16():
    with temporary_database() as (db_path, connection):
        connection.commit()

        with http_client(db_path) as client:
            response = client.get(ENDPOINT)

        assert response.status_code == 200
        assert response.json() == []


# ICMP-S17 — HTTP Response Contract

def summary17():
    with temporary_database() as (db_path, connection):
        online = upsert_host(connection, IP_1)
        offline = upsert_host(connection, IP_2)
        unknown = upsert_host(connection, IP_3)

        insert_measurement(
            connection,
            online,
            received=3
        )

        insert_measurement(
            connection,
            offline,
            received=0
        )

        connection.commit()

        expected = [
            expected_summary(
                online,
                IP_1,
                T1,
                10.0,
                20.0,
                15.0,
                25.0
            ),
            expected_summary(
                offline,
                IP_2,
                timestamp=T1,
                packet_loss=100.0
            ),
            expected_summary(
                unknown,
                IP_3
            )
        ]

        with http_client(db_path) as client:
            response = client.get(ENDPOINT)

        assert response.status_code == 200
        assert response.json() == expected


# ICMP-S18 — Existing Endpoint Compatibility

def summary18():
    with temporary_database() as (db_path, connection):
        host_id = upsert_host(connection, IP_1)

        insert_measurement(
            connection,
            host_id,
            T1
        )

        latest_id = insert_measurement(
            connection,
            host_id,
            T2,
            received=3,
            rtt_avg=25.0
        )

        connection.commit()

        with http_client(db_path) as client:
            history = client.get(
                "/history/icmp",
                params={
                    "host_id": host_id,
                    "limit": 1
                }
            )

            summary = client.get(ENDPOINT)

        assert history.status_code == 200
        assert summary.status_code == 200

        assert history.json() == [
            {
                "id": latest_id,
                "host_id": host_id,
                "timestamp": T2,
                "packets_sent": 4,
                "packets_received": 3,
                "packets_lost": 1,
                "packet_loss": 25.0,
                "rtt_min": 20.0,
                "rtt_max": 30.0,
                "rtt_avg": 25.0
            }
        ]

        assert summary.json() == [
            expected_summary(
                host_id,
                IP_1,
                T2,
                20.0,
                30.0,
                25.0,
                25.0
            )
        ]


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (summary01, "Empty Database"),
    (summary02, "Unmonitored Host"),
    (summary03, "Single Measurement"),
    (summary04, "Multiple Measurements"),
    (summary05, "Timestamp Tie"),
    (summary06, "Multiple Hosts"),
    (summary07, "Zero Packet Loss"),
    (summary08, "Partial Packet Loss"),
    (summary09, "Total Packet Loss"),
    (summary10, "Fractional Packet Loss"),
    (summary11, "Mixed Host States"),
    (summary12, "Host Ordering"),
    (summary13, "Response Schema"),
    (summary14, "Nullable Response"),
    (summary15, "Required Fields"),
    (summary16, "Empty HTTP Response"),
    (summary17, "HTTP Response Contract"),
    (summary18, "Existing Endpoint Compatibility")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — LATEST ICMP SUMMARY TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test ICMP-S{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test ICMP-S{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} LATEST ICMP SUMMARY TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()