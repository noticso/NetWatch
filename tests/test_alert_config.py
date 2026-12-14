import sqlite3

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
    get_alert_config,
    update_alert_config,
    get_active_alerts
)

from netwatch.persistence import monitor_and_save


SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOST = "127.0.0.1"

DEFAULT_CONFIG = {
    "latency_threshold": 100.0,
    "packet_loss_threshold": 25.0,
    "failure_threshold": 3,
    "recovery_threshold": 3
}

CUSTOM_CONFIG = {
    "latency_threshold": 150.0,
    "packet_loss_threshold": 40.0,
    "failure_threshold": 2,
    "recovery_threshold": 4
}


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
def api_client(db_path: str):
    def override_get_db_connection():
        connection = get_connection(
            db_path,
            check_same_thread=False
        )

        try:
            yield connection
        finally:
            connection.close()

    previous_overrides = app.dependency_overrides.copy()

    app.dependency_overrides[
        get_db_connection
    ] = override_get_db_connection

    try:
        with patch("api.app.get_db_path", return_value=db_path):
            with TestClient(app) as client:
                yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def expect_exception(exception_type, function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except exception_type:
        return

    raise AssertionError(
        f"Expected {exception_type.__name__}"
    )


def configure_database(db_path: str, **kwargs):
    config = {**DEFAULT_CONFIG, **kwargs}

    connection = get_connection(db_path)

    try:
        update_alert_config(connection, **config)
        connection.commit()
    finally:
        connection.close()


def make_statistics(latency: float = 20.0, received: int = 4):
    sent = 4
    lost = sent - received

    return {
        "packets_sent": sent,
        "packets_received": received,
        "packets_lost": lost,
        "packet_loss": (lost / sent) * 100,
        "rtt_min": latency if received > 0 else None,
        "rtt_max": latency if received > 0 else None,
        "rtt_avg": latency if received > 0 else None
    }


def run_monitoring(db_path: str, statistics: dict, times: int = 1):
    with patch(
        "netwatch.persistence.resolve_hostname",
        return_value=[HOST]
    ), patch(
        "netwatch.persistence.measure_statistics",
        return_value=statistics
    ):
        for _ in range(times):
            result = monitor_and_save(db_path, HOST)
            assert result == statistics


def active_alert_types(db_path: str) -> set[str]:
    connection = get_connection(db_path)

    try:
        alerts = get_active_alerts(connection)

        return {
            alert["alert_type"]
            for alert in alerts
        }
    finally:
        connection.close()


def count_rows(connection, table: str) -> int:
    allowed_tables = {
        "hosts",
        "icmp_statistics",
        "alerts",
        "alert_states"
    }

    assert table in allowed_tables

    cursor = connection.execute(
        f"SELECT COUNT(*) FROM {table}"
    )

    try:
        return cursor.fetchone()[0]
    finally:
        cursor.close()


# ============================================================
# DATABASE LAYER
# ============================================================

# Test 01 - Default Configuration

def test_default_configuration():
    with test_db() as connection:
        assert get_alert_config(connection) == DEFAULT_CONFIG


# Test 02 - Update Configuration

def test_update_configuration():
    with test_db() as connection:
        update_alert_config(connection, **CUSTOM_CONFIG)

        assert get_alert_config(connection) == CUSTOM_CONFIG


# Test 03 - Configuration Persistence

def test_configuration_persistence():
    with temporary_database() as db_path:
        configure_database(db_path, **CUSTOM_CONFIG)

        connection = get_connection(db_path)

        try:
            assert get_alert_config(connection) == CUSTOM_CONFIG
        finally:
            connection.close()


# Test 04 - Missing Configuration GET

def test_missing_configuration_get():
    with test_db() as connection:
        connection.execute("DELETE FROM alert_config").close()

        expect_exception(
            RuntimeError,
            get_alert_config,
            connection
        )


# Test 05 - Missing Configuration UPDATE

def test_missing_configuration_update():
    with test_db() as connection:
        connection.execute("DELETE FROM alert_config").close()

        expect_exception(
            RuntimeError,
            update_alert_config,
            connection,
            **CUSTOM_CONFIG
        )


# Test 06 - Invalid Latency Threshold

def test_invalid_latency_threshold():
    with test_db() as connection:
        for value in (0, -1, -100.0):
            config = {
                **DEFAULT_CONFIG,
                "latency_threshold": value
            }

            expect_exception(
                ValueError,
                update_alert_config,
                connection,
                **config
            )


# Test 07 - Invalid Packet Loss Threshold

def test_invalid_packet_loss_threshold():
    with test_db() as connection:
        for value in (0, -1, 100.1, 101):
            config = {
                **DEFAULT_CONFIG,
                "packet_loss_threshold": value
            }

            expect_exception(
                ValueError,
                update_alert_config,
                connection,
                **config
            )


# Test 08 - Invalid Failure Threshold

def test_invalid_failure_threshold():
    with test_db() as connection:
        for value in (0, -1, -10):
            config = {
                **DEFAULT_CONFIG,
                "failure_threshold": value
            }

            expect_exception(
                ValueError,
                update_alert_config,
                connection,
                **config
            )


# Test 09 - Invalid Recovery Threshold

def test_invalid_recovery_threshold():
    with test_db() as connection:
        for value in (0, -1, -10):
            config = {
                **DEFAULT_CONFIG,
                "recovery_threshold": value
            }

            expect_exception(
                ValueError,
                update_alert_config,
                connection,
                **config
            )


# Test 10 - Configuration Rollback

def test_configuration_rollback():
    with test_db() as connection:
        update_alert_config(connection, **CUSTOM_CONFIG)

        assert get_alert_config(connection) == CUSTOM_CONFIG

        connection.rollback()

        assert get_alert_config(connection) == DEFAULT_CONFIG


# Test 11 - Initialization Preserves Configuration

def test_initialization_preserves_configuration():
    with temporary_database() as db_path:
        configure_database(db_path, **CUSTOM_CONFIG)

        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            assert get_alert_config(connection) == CUSTOM_CONFIG
        finally:
            connection.close()


# ============================================================
# REST API
# ============================================================

# Test 12 - GET Configuration

def test_api_get_configuration():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.get("/alerts/config")

            assert response.status_code == 200
            assert response.json() == DEFAULT_CONFIG


# Test 13 - PUT Configuration

def test_api_update_configuration():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.put(
                "/alerts/config",
                json=CUSTOM_CONFIG
            )

            assert response.status_code == 200
            assert response.json() == CUSTOM_CONFIG


# Test 14 - GET After PUT

def test_api_get_after_update():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            update_response = client.put(
                "/alerts/config",
                json=CUSTOM_CONFIG
            )

            assert update_response.status_code == 200

            response = client.get("/alerts/config")

            assert response.status_code == 200
            assert response.json() == CUSTOM_CONFIG


# Test 15 - Invalid Latency Threshold

def test_api_invalid_latency():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for value in (0, -1, -100.0):
                response = client.put(
                    "/alerts/config",
                    json={
                        **DEFAULT_CONFIG,
                        "latency_threshold": value
                    }
                )

                assert response.status_code == 422


# Test 16 - Invalid Packet Loss Threshold

def test_api_invalid_packet_loss():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for value in (0, -1, 100.1, 101):
                response = client.put(
                    "/alerts/config",
                    json={
                        **DEFAULT_CONFIG,
                        "packet_loss_threshold": value
                    }
                )

                assert response.status_code == 422


# Test 17 - Invalid Failure Threshold

def test_api_invalid_failure_threshold():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for value in (0, -1, -10):
                response = client.put(
                    "/alerts/config",
                    json={
                        **DEFAULT_CONFIG,
                        "failure_threshold": value
                    }
                )

                assert response.status_code == 422


# Test 18 - Invalid Recovery Threshold

def test_api_invalid_recovery_threshold():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for value in (0, -1, -10):
                response = client.put(
                    "/alerts/config",
                    json={
                        **DEFAULT_CONFIG,
                        "recovery_threshold": value
                    }
                )

                assert response.status_code == 422


# Test 19 - Missing Required Fields

def test_api_missing_fields():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for field in DEFAULT_CONFIG:
                config = DEFAULT_CONFIG.copy()
                del config[field]

                response = client.put(
                    "/alerts/config",
                    json=config
                )

                assert response.status_code == 422

            response = client.put(
                "/alerts/config",
                json={}
            )

            assert response.status_code == 422


# Test 20 - Invalid Data Types

def test_api_invalid_data_types():
    invalid_values = {
        "latency_threshold": ["invalid", None, []],
        "packet_loss_threshold": ["invalid", None, []],
        "failure_threshold": ["invalid", None, 1.5],
        "recovery_threshold": ["invalid", None, 2.5]
    }

    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for field, values in invalid_values.items():
                for value in values:
                    response = client.put(
                        "/alerts/config",
                        json={
                            **DEFAULT_CONFIG,
                            field: value
                        }
                    )

                    assert response.status_code == 422


# Test 21 - Invalid Request Preserves Configuration

def test_api_invalid_request_preserves_configuration():
    with temporary_database() as db_path:
        configure_database(db_path, **CUSTOM_CONFIG)

        with api_client(db_path) as client:
            response = client.put(
                "/alerts/config",
                json={
                    **DEFAULT_CONFIG,
                    "failure_threshold": 0
                }
            )

            assert response.status_code == 422

            response = client.get("/alerts/config")

            assert response.status_code == 200
            assert response.json() == CUSTOM_CONFIG


# Test 22 - Valid Boundary Values

def test_api_valid_boundary_values():
    config = {
        "latency_threshold": 0.1,
        "packet_loss_threshold": 100.0,
        "failure_threshold": 1,
        "recovery_threshold": 1
    }

    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.put(
                "/alerts/config",
                json=config
            )

            assert response.status_code == 200
            assert response.json() == config


# ============================================================
# INTEGRATION TESTING
# ============================================================

# Test 23 - Custom Latency Threshold

def test_custom_latency_threshold():
    with temporary_database() as db_path:
        configure_database(
            db_path,
            latency_threshold=50.0,
            failure_threshold=1
        )

        run_monitoring(
            db_path,
            make_statistics(latency=75.0)
        )

        assert active_alert_types(db_path) == {
            "HIGH_LATENCY"
        }


# Test 24 - Custom Packet Loss Threshold

def test_custom_packet_loss_threshold():
    with temporary_database() as db_path:
        configure_database(
            db_path,
            packet_loss_threshold=50.0,
            failure_threshold=1
        )

        # 25% packet loss: below custom threshold
        run_monitoring(
            db_path,
            make_statistics(received=3)
        )

        assert active_alert_types(db_path) == set()

        # 50% packet loss: reaches custom threshold
        run_monitoring(
            db_path,
            make_statistics(received=2)
        )

        assert active_alert_types(db_path) == {
            "HIGH_PACKET_LOSS"
        }


# Test 25 - Custom Failure Threshold

def test_custom_failure_threshold():
    with temporary_database() as db_path:
        configure_database(
            db_path,
            failure_threshold=2
        )

        statistics = make_statistics(latency=150.0)

        run_monitoring(db_path, statistics)

        assert active_alert_types(db_path) == set()

        run_monitoring(db_path, statistics)

        assert active_alert_types(db_path) == {
            "HIGH_LATENCY"
        }


# Test 26 - Custom Recovery Threshold

def test_custom_recovery_threshold():
    with temporary_database() as db_path:
        configure_database(
            db_path,
            failure_threshold=1,
            recovery_threshold=2
        )

        run_monitoring(
            db_path,
            make_statistics(latency=150.0)
        )

        assert active_alert_types(db_path) == {
            "HIGH_LATENCY"
        }

        # First successful recovery measurement
        run_monitoring(
            db_path,
            make_statistics(latency=20.0)
        )

        assert active_alert_types(db_path) == {
            "HIGH_LATENCY"
        }

        # Second successful recovery measurement
        run_monitoring(
            db_path,
            make_statistics(latency=20.0)
        )

        assert active_alert_types(db_path) == set()

        connection = get_connection(db_path)

        try:
            cursor = connection.execute(
                """
                SELECT resolved_at
                FROM alerts
                WHERE alert_type = 'HIGH_LATENCY'
                """
            )

            try:
                alert = cursor.fetchone()

                assert alert is not None
                assert alert[0] is not None
            finally:
                cursor.close()
        finally:
            connection.close()


# Test 27 - Configuration Reload During Monitoring

def test_configuration_reload():
    with temporary_database() as db_path:
        configure_database(
            db_path,
            latency_threshold=200.0,
            failure_threshold=1
        )

        statistics = make_statistics(latency=150.0)

        run_monitoring(db_path, statistics)

        assert active_alert_types(db_path) == set()

        # Update configuration through REST API
        with api_client(db_path) as client:
            response = client.put(
                "/alerts/config",
                json={
                    **DEFAULT_CONFIG,
                    "latency_threshold": 100.0,
                    "failure_threshold": 1
                }
            )

            assert response.status_code == 200

        # Same statistics, different configuration
        run_monitoring(db_path, statistics)

        assert active_alert_types(db_path) == {
            "HIGH_LATENCY"
        }


# Test 28 - Monitoring Rollback Without Configuration

def test_monitoring_rollback_missing_configuration():
    with temporary_database() as db_path:
        connection = get_connection(db_path)

        try:
            connection.execute(
                "DELETE FROM alert_config"
            ).close()

            connection.commit()
        finally:
            connection.close()

        expect_exception(
            RuntimeError,
            run_monitoring,
            db_path,
            make_statistics(latency=150.0)
        )

        connection = get_connection(db_path)

        try:
            assert count_rows(connection, "hosts") == 0
            assert count_rows(connection, "icmp_statistics") == 0
            assert count_rows(connection, "alerts") == 0
            assert count_rows(connection, "alert_states") == 0
        finally:
            connection.close()


# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    ("Default Configuration", test_default_configuration),
    ("Update Configuration", test_update_configuration),
    ("Configuration Persistence", test_configuration_persistence),
    ("Missing Configuration GET", test_missing_configuration_get),
    ("Missing Configuration UPDATE", test_missing_configuration_update),
    ("Invalid Latency Threshold", test_invalid_latency_threshold),
    ("Invalid Packet Loss Threshold", test_invalid_packet_loss_threshold),
    ("Invalid Failure Threshold", test_invalid_failure_threshold),
    ("Invalid Recovery Threshold", test_invalid_recovery_threshold),
    ("Configuration Rollback", test_configuration_rollback),
    ("Initialization Preserves Configuration", test_initialization_preserves_configuration),

    ("API GET Configuration", test_api_get_configuration),
    ("API PUT Configuration", test_api_update_configuration),
    ("API GET After PUT", test_api_get_after_update),
    ("API Invalid Latency Threshold", test_api_invalid_latency),
    ("API Invalid Packet Loss Threshold", test_api_invalid_packet_loss),
    ("API Invalid Failure Threshold", test_api_invalid_failure_threshold),
    ("API Invalid Recovery Threshold", test_api_invalid_recovery_threshold),
    ("API Missing Required Fields", test_api_missing_fields),
    ("API Invalid Data Types", test_api_invalid_data_types),
    ("API Invalid Request Preserves Configuration", test_api_invalid_request_preserves_configuration),
    ("API Valid Boundary Values", test_api_valid_boundary_values),

    ("Custom Latency Threshold", test_custom_latency_threshold),
    ("Custom Packet Loss Threshold", test_custom_packet_loss_threshold),
    ("Custom Failure Threshold", test_custom_failure_threshold),
    ("Custom Recovery Threshold", test_custom_recovery_threshold),
    ("Configuration Reload During Monitoring", test_configuration_reload),
    ("Monitoring Rollback Without Configuration", test_monitoring_rollback_missing_configuration)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(
                f"Test ALERT-CONFIG-{index:02d} "
                f"{name} - PASSED"
            )
        except Exception:
            print(
                f"Test ALERT-CONFIG-{index:02d} "
                f"{name} - FAILED"
            )
            raise

    print()
    print(f"ALL {len(TESTS)} ALERT CONFIGURATION TESTS PASSED")


if __name__ == "__main__":
    main()