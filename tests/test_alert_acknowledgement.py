from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import app
from api.dependencies import get_db_connection

from netwatch.database import (
    initialize_database,
    get_connection,
    upsert_host,
    create_alert,
    resolve_alert,
    acknowledge_alert,
    get_active_alerts,
    get_alert_history
)

from netwatch.alerts import process_alerts


SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOST = "127.0.0.1"

TRIGGERED_AT = "2026-01-01T10:00:00+00:00"
ACKNOWLEDGED_AT = "2026-01-01T10:05:00+00:00"
RESOLVED_AT = "2026-01-01T10:10:00+00:00"


# ============================================================
# HELPERS
# ============================================================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)
        yield db_path


@contextmanager
def test_db():
    with temporary_database() as db_path:
        connection = get_connection(db_path)

        try:
            yield connection
        finally:
            connection.close()


@contextmanager
def api_client(db_path):
    def override_get_db_connection():
        connection = get_connection(
            db_path,
            check_same_thread=False
        )

        try:
            yield connection
        finally:
            connection.close()

    previous = app.dependency_overrides.copy()

    app.dependency_overrides[
        get_db_connection
    ] = override_get_db_connection

    try:
        with patch("api.app.get_db_path", return_value=db_path):
            with TestClient(app) as client:
                yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)


def create_test_alert(connection):
    host_id = upsert_host(connection, HOST, "localhost")

    create_alert(
        connection,
        host_id,
        "HIGH_LATENCY",
        "WARNING",
        TRIGGERED_AT
    )

    alerts = get_active_alerts(connection)

    return host_id, alerts[0]["id"]


def prepare_database(db_path, acknowledged=False, resolved=False):
    connection = get_connection(db_path)

    try:
        host_id, alert_id = create_test_alert(connection)

        if acknowledged:
            acknowledge_alert(
                connection,
                alert_id,
                ACKNOWLEDGED_AT
            )

        if resolved:
            resolve_alert(
                connection,
                host_id,
                "HIGH_LATENCY",
                RESOLVED_AT
            )

        connection.commit()

        return host_id, alert_id
    finally:
        connection.close()


# ============================================================
# DATABASE LAYER
# ============================================================

# Test 01 - Default Acknowledgement

def test_default_acknowledgement():
    with test_db() as connection:
        create_test_alert(connection)

        alert = get_active_alerts(connection)[0]

        assert alert["acknowledged_at"] is None


# Test 02 - Acknowledge Active Alert

def test_acknowledge_active_alert():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        result = acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        assert result is True


# Test 03 - Acknowledgement Timestamp

def test_acknowledgement_timestamp():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        alert = get_active_alerts(connection)[0]

        assert alert["acknowledged_at"] == ACKNOWLEDGED_AT


# Test 04 - Duplicate Acknowledgement

def test_duplicate_acknowledgement():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        assert acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        ) is True

        assert acknowledge_alert(
            connection,
            alert_id,
            RESOLVED_AT
        ) is False


# Test 05 - Original Timestamp Preservation

def test_original_timestamp_preservation():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        acknowledge_alert(
            connection,
            alert_id,
            RESOLVED_AT
        )

        alert = get_active_alerts(connection)[0]

        assert alert["acknowledged_at"] == ACKNOWLEDGED_AT


# Test 06 - Unknown Alert

def test_unknown_alert():
    with test_db() as connection:
        result = acknowledge_alert(
            connection,
            999999,
            ACKNOWLEDGED_AT
        )

        assert result is False


# Test 07 - Invalid Alert ID

def test_invalid_alert_id():
    with test_db() as connection:
        for alert_id in (0, -1, -100):
            try:
                acknowledge_alert(
                    connection,
                    alert_id,
                    ACKNOWLEDGED_AT
                )
            except ValueError:
                continue

            raise AssertionError("Expected ValueError")


# Test 08 - Resolved Alert

def test_resolved_alert():
    with test_db() as connection:
        host_id, alert_id = create_test_alert(connection)

        resolve_alert(
            connection,
            host_id,
            "HIGH_LATENCY",
            RESOLVED_AT
        )

        assert acknowledge_alert(
            connection,
            alert_id,
            RESOLVED_AT
        ) is False


# Test 09 - Acknowledgement Persistence

def test_acknowledgement_persistence():
    with temporary_database() as db_path:
        prepare_database(db_path, acknowledged=True)

        connection = get_connection(db_path)

        try:
            alert = get_active_alerts(connection)[0]

            assert alert["acknowledged_at"] == ACKNOWLEDGED_AT
        finally:
            connection.close()


# Test 10 - Acknowledgement Rollback

def test_acknowledgement_rollback():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        connection.commit()

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        connection.rollback()

        alert = get_active_alerts(connection)[0]

        assert alert["acknowledged_at"] is None


# Test 11 - Acknowledged Alert Remains Active

def test_acknowledged_alert_remains_active():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        alerts = get_active_alerts(connection)

        assert len(alerts) == 1
        assert alerts[0]["id"] == alert_id


# Test 12 - Alert History

def test_alert_history():
    with test_db() as connection:
        host_id, alert_id = create_test_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        resolve_alert(
            connection,
            host_id,
            "HIGH_LATENCY",
            RESOLVED_AT
        )

        history = get_alert_history(connection, host_id)

        assert len(history) == 1

        assert history[0]["acknowledged_at"] == ACKNOWLEDGED_AT
        assert history[0]["resolved_at"] == RESOLVED_AT


# ============================================================
# REST API
# ============================================================

# Test 13 - API Acknowledge Alert

def test_api_acknowledge_alert():
    with temporary_database() as db_path:
        _, alert_id = prepare_database(db_path)

        with api_client(db_path) as client:
            response = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert response.status_code == 200

            data = response.json()

            assert data["status"] == "acknowledged"
            assert data["alert_id"] == alert_id
            assert data["acknowledged_at"] is not None


# Test 14 - API Active Alert Timestamp

def test_api_active_alert_timestamp():
    with temporary_database() as db_path:
        _, alert_id = prepare_database(db_path)

        with api_client(db_path) as client:
            response = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert response.status_code == 200

            timestamp = response.json()["acknowledged_at"]

            response = client.get("/alerts/active")

            assert response.status_code == 200

            alert = response.json()[0]

            assert alert["id"] == alert_id
            assert alert["acknowledged_at"] == timestamp


# Test 15 - API Duplicate Acknowledgement

def test_api_duplicate_acknowledgement():
    with temporary_database() as db_path:
        _, alert_id = prepare_database(db_path)

        with api_client(db_path) as client:
            first = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            second = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert first.status_code == 200
            assert second.status_code == 404


# Test 16 - API Unknown Alert

def test_api_unknown_alert():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.post(
                "/alerts/999999/acknowledge"
            )

            assert response.status_code == 404

            assert response.json()["detail"] == (
                "No acknowledgeable alert found"
            )


# Test 17 - API Resolved Alert

def test_api_resolved_alert():
    with temporary_database() as db_path:
        _, alert_id = prepare_database(
            db_path,
            resolved=True
        )

        with api_client(db_path) as client:
            response = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert response.status_code == 404


# Test 18 - API Invalid Alert ID

def test_api_invalid_alert_id():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for alert_id in ("0", "-1", "abc", "1.5"):
                response = client.post(
                    f"/alerts/{alert_id}/acknowledge"
                )

                assert response.status_code == 422


# Test 19 - API Alert History

def test_api_alert_history():
    with temporary_database() as db_path:
        host_id, _ = prepare_database(
            db_path,
            acknowledged=True,
            resolved=True
        )

        with api_client(db_path) as client:
            response = client.get(
                "/alerts/history",
                params={"host_id": host_id}
            )

            assert response.status_code == 200

            alert = response.json()[0]

            assert alert["acknowledged_at"] == ACKNOWLEDGED_AT
            assert alert["resolved_at"] == RESOLVED_AT


# Test 20 - API Acknowledgement Persistence

def test_api_acknowledgement_persistence():
    with temporary_database() as db_path:
        _, alert_id = prepare_database(db_path)

        with api_client(db_path) as client:
            response = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert response.status_code == 200

            timestamp = response.json()["acknowledged_at"]

        with api_client(db_path) as client:
            response = client.get("/alerts/active")

            assert response.status_code == 200

            assert response.json()[0]["acknowledged_at"] == timestamp


# ============================================================
# INTEGRATION TESTING
# ============================================================

def make_statistics(latency):
    return {
        "packets_sent": 4,
        "packets_received": 4,
        "packets_lost": 0,
        "packet_loss": 0.0,
        "rtt_min": latency,
        "rtt_max": latency,
        "rtt_avg": latency
    }


def trigger_latency_alert(connection):
    host_id = upsert_host(connection, HOST, "localhost")

    events = process_alerts(
        connection,
        host_id,
        make_statistics(150.0),
        TRIGGERED_AT,
        failure_threshold=1,
        recovery_threshold=1
    )

    assert {
        "alert_type": "HIGH_LATENCY",
        "event": "TRIGGER"
    } in events

    alert_id = get_active_alerts(connection)[0]["id"]

    return host_id, alert_id


# Test 21 - Acknowledgement Does Not Resolve Alert

def test_acknowledgement_does_not_resolve():
    with test_db() as connection:
        host_id, alert_id = trigger_latency_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        events = process_alerts(
            connection,
            host_id,
            make_statistics(150.0),
            RESOLVED_AT,
            failure_threshold=1,
            recovery_threshold=1
        )

        assert events == []

        alerts = get_active_alerts(connection)

        assert len(alerts) == 1
        assert alerts[0]["id"] == alert_id
        assert alerts[0]["acknowledged_at"] == ACKNOWLEDGED_AT


# Test 22 - Automatic Resolution After Acknowledgement

def test_resolution_after_acknowledgement():
    with test_db() as connection:
        host_id, alert_id = trigger_latency_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        events = process_alerts(
            connection,
            host_id,
            make_statistics(20.0),
            RESOLVED_AT,
            failure_threshold=1,
            recovery_threshold=1
        )

        assert {
            "alert_type": "HIGH_LATENCY",
            "event": "RESOLVE"
        } in events

        assert get_active_alerts(connection) == []

        history = get_alert_history(connection, host_id)

        assert history[0]["acknowledged_at"] == ACKNOWLEDGED_AT
        assert history[0]["resolved_at"] == RESOLVED_AT


# Test 23 - Resolution Without Acknowledgement

def test_resolution_without_acknowledgement():
    with test_db() as connection:
        host_id, _ = trigger_latency_alert(connection)

        process_alerts(
            connection,
            host_id,
            make_statistics(20.0),
            RESOLVED_AT,
            failure_threshold=1,
            recovery_threshold=1
        )

        assert get_active_alerts(connection) == []

        history = get_alert_history(connection, host_id)

        assert history[0]["acknowledged_at"] is None
        assert history[0]["resolved_at"] == RESOLVED_AT


# Test 24 - New Alert After Resolution

def test_new_alert_after_resolution():
    with test_db() as connection:
        host_id, alert_id = trigger_latency_alert(connection)

        acknowledge_alert(
            connection,
            alert_id,
            ACKNOWLEDGED_AT
        )

        process_alerts(
            connection,
            host_id,
            make_statistics(20.0),
            RESOLVED_AT,
            failure_threshold=1,
            recovery_threshold=1
        )

        process_alerts(
            connection,
            host_id,
            make_statistics(150.0),
            "2026-01-01T10:15:00+00:00",
            failure_threshold=1,
            recovery_threshold=1
        )

        alerts = get_active_alerts(connection)

        assert len(alerts) == 1
        assert alerts[0]["id"] != alert_id
        assert alerts[0]["acknowledged_at"] is None


# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    ("Default Acknowledgement", test_default_acknowledgement),
    ("Acknowledge Active Alert", test_acknowledge_active_alert),
    ("Acknowledgement Timestamp", test_acknowledgement_timestamp),
    ("Duplicate Acknowledgement", test_duplicate_acknowledgement),
    ("Original Timestamp Preservation", test_original_timestamp_preservation),
    ("Unknown Alert", test_unknown_alert),
    ("Invalid Alert ID", test_invalid_alert_id),
    ("Resolved Alert", test_resolved_alert),
    ("Acknowledgement Persistence", test_acknowledgement_persistence),
    ("Acknowledgement Rollback", test_acknowledgement_rollback),
    ("Acknowledged Alert Remains Active", test_acknowledged_alert_remains_active),
    ("Alert History", test_alert_history),

    ("API Acknowledge Alert", test_api_acknowledge_alert),
    ("API Active Alert Timestamp", test_api_active_alert_timestamp),
    ("API Duplicate Acknowledgement", test_api_duplicate_acknowledgement),
    ("API Unknown Alert", test_api_unknown_alert),
    ("API Resolved Alert", test_api_resolved_alert),
    ("API Invalid Alert ID", test_api_invalid_alert_id),
    ("API Alert History", test_api_alert_history),
    ("API Acknowledgement Persistence", test_api_acknowledgement_persistence),

    ("Acknowledgement Does Not Resolve Alert", test_acknowledgement_does_not_resolve),
    ("Automatic Resolution After Acknowledgement", test_resolution_after_acknowledgement),
    ("Resolution Without Acknowledgement", test_resolution_without_acknowledgement),
    ("New Alert After Resolution", test_new_alert_after_resolution)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()

            print(
                f"Test ALERT-ACK-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception:
            print(
                f"Test ALERT-ACK-{index:02d} "
                f"{name} - FAILED"
            )
            raise

    print()
    print(f"ALL {len(TESTS)} ALERT ACKNOWLEDGEMENT TESTS PASSED")


if __name__ == "__main__":
    main()