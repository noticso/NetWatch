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
    upsert_host,
    create_alert,
    get_active_alerts,
    get_alert_history,
    get_active_alert_id,
    get_host_by_id,
    create_notification,
    get_notifications,
    count_unread_notifications,
    mark_notification_as_read,
    mark_all_notifications_as_read
)

from netwatch.notifications import build_notification_message
from netwatch.alerts import process_alerts
from netwatch.persistence import monitor_and_save


SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOST = "127.0.0.1"

T1 = "2026-01-01T10:00:00.000Z"
T2 = "2026-01-01T10:05:00.000Z"
T3 = "2026-01-01T10:10:00.000Z"
T4 = "2026-01-01T10:15:00.000Z"

MESSAGE = f"High latency detected on {HOST}"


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


def expect_exception(exception_type, function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except exception_type:
        return

    raise AssertionError(
        f"Expected {exception_type.__name__}"
    )


def create_test_alert(connection):
    host_id = upsert_host(connection, HOST, "localhost")

    alert_id = create_alert(
        connection,
        host_id,
        "HIGH_LATENCY",
        "WARNING",
        T1
    )

    return host_id, alert_id


def create_test_notification(connection):
    host_id, alert_id = create_test_alert(connection)

    notification_id = create_notification(
        connection,
        alert_id,
        "TRIGGER",
        MESSAGE,
        T1
    )

    return host_id, alert_id, notification_id


def prepare_notifications(db_path, count=2):
    connection = get_connection(db_path)

    try:
        notification_ids = []

        for index in range(count):
            ip_address = f"192.168.1.{index + 10}"

            host_id = upsert_host(
                connection,
                ip_address,
                None
            )

            alert_id = create_alert(
                connection,
                host_id,
                "HIGH_LATENCY",
                "WARNING",
                T1
            )

            notification_id = create_notification(
                connection,
                alert_id,
                "TRIGGER",
                f"High latency detected on {ip_address}",
                T1
            )

            notification_ids.append(notification_id)

        connection.commit()

        return notification_ids

    finally:
        connection.close()


def make_statistics(latency=20.0):
    return {
        "packets_sent": 4,
        "packets_received": 4,
        "packets_lost": 0,
        "packet_loss": 0.0,
        "rtt_min": latency,
        "rtt_max": latency,
        "rtt_avg": latency
    }


def process_measurement(connection, host_id, latency, timestamp):
    return process_alerts(
        connection,
        host_id,
        make_statistics(latency),
        timestamp,
        failure_threshold=1,
        recovery_threshold=1
    )


def check_response(response, status_code, expected=None):
    assert response.status_code == status_code, (
        f"Expected status {status_code}, "
        f"got {response.status_code}: {response.text}"
    )

    if expected is not None:
        assert response.json() == expected, (
            f"Expected {expected}, got {response.json()}"
        )


# ============================================================
# DATABASE LAYER
# ============================================================

# Test 01 - Notification Creation

def test_notification_creation():
    with test_db() as connection:
        host_id, alert_id, notification_id = create_test_notification(
            connection
        )

        assert isinstance(notification_id, int)
        assert notification_id > 0

        assert get_notifications(connection) == [{
            "id": notification_id,
            "alert_id": alert_id,
            "event_type": "TRIGGER",
            "message": MESSAGE,
            "created_at": T1,
            "read_at": None,
            "host_id": host_id,
            "ip_address": HOST
        }]


# Test 02 - Invalid Alert ID

def test_invalid_alert_id():
    with test_db() as connection:
        for alert_id in (0, -1, -100):
            expect_exception(
                ValueError,
                create_notification,
                connection,
                alert_id,
                "TRIGGER",
                MESSAGE,
                T1
            )


# Test 03 - Invalid Event Type

def test_invalid_event_type():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        for event_type in ("", "UNKNOWN", "trigger"):
            expect_exception(
                ValueError,
                create_notification,
                connection,
                alert_id,
                event_type,
                MESSAGE,
                T1
            )


# Test 04 - Empty Notification Message

def test_empty_message():
    with test_db() as connection:
        _, alert_id = create_test_alert(connection)

        for message in ("", "   ", "\t", "\n"):
            expect_exception(
                ValueError,
                create_notification,
                connection,
                alert_id,
                "TRIGGER",
                message,
                T1
            )


# Test 05 - Foreign Key Enforcement

def test_notification_foreign_key():
    with test_db() as connection:
        expect_exception(
            sqlite3.IntegrityError,
            create_notification,
            connection,
            999999,
            "TRIGGER",
            MESSAGE,
            T1
        )


# Test 06 - Duplicate Notification Prevention

def test_duplicate_notification():
    with test_db() as connection:
        _, alert_id, _ = create_test_notification(connection)

        expect_exception(
            sqlite3.IntegrityError,
            create_notification,
            connection,
            alert_id,
            "TRIGGER",
            MESSAGE,
            T2
        )

        assert len(get_notifications(connection)) == 1


# Test 07 - Empty Notification List

def test_empty_notification_list():
    with test_db() as connection:
        assert get_notifications(connection) == []
        assert get_notifications(
            connection,
            unread_only=True
        ) == []


# Test 08 - Notification Ordering

def test_notification_ordering():
    with test_db() as connection:
        _, alert_id, first_id = create_test_notification(
            connection
        )

        second_id = create_notification(
            connection,
            alert_id,
            "RESOLVE",
            "Alert resolved",
            T2
        )

        notifications = get_notifications(connection)

        assert [n["id"] for n in notifications] == [
            second_id,
            first_id
        ]


# Test 09 - Notification Limit

def test_notification_limit():
    with temporary_database() as db_path:
        notification_ids = prepare_notifications(db_path, 5)

        connection = get_connection(db_path)

        try:
            notifications = get_notifications(
                connection,
                limit=2
            )

            assert len(notifications) == 2

            assert [n["id"] for n in notifications] == [
                notification_ids[4],
                notification_ids[3]
            ]
        finally:
            connection.close()


# Test 10 - Invalid Notification Limit

def test_invalid_notification_limit():
    with test_db() as connection:
        for limit in (0, -1, -100):
            expect_exception(
                ValueError,
                get_notifications,
                connection,
                limit=limit
            )


# Test 11 - Unread Notification Filter

def test_unread_notification_filter():
    with test_db() as connection:
        _, alert_id, first_id = create_test_notification(
            connection
        )

        second_id = create_notification(
            connection,
            alert_id,
            "RESOLVE",
            "Alert resolved",
            T2
        )

        mark_notification_as_read(
            connection,
            first_id,
            T3
        )

        notifications = get_notifications(
            connection,
            unread_only=True
        )

        assert len(notifications) == 1
        assert notifications[0]["id"] == second_id
        assert notifications[0]["read_at"] is None

        assert len(get_notifications(connection)) == 2


# Test 12 - Unread Notification Count

def test_unread_count():
    with test_db() as connection:
        assert count_unread_notifications(connection) == 0

        _, alert_id, first_id = create_test_notification(
            connection
        )

        create_notification(
            connection,
            alert_id,
            "RESOLVE",
            "Alert resolved",
            T2
        )

        assert count_unread_notifications(connection) == 2

        mark_notification_as_read(
            connection,
            first_id,
            T3
        )

        assert count_unread_notifications(connection) == 1


# Test 13 - Mark Notification as Read

def test_mark_notification_as_read():
    with test_db() as connection:
        _, _, notification_id = create_test_notification(
            connection
        )

        assert mark_notification_as_read(
            connection,
            notification_id,
            T2
        ) is True

        notification = get_notifications(connection)[0]

        assert notification["read_at"] == T2

        assert mark_notification_as_read(
            connection,
            notification_id,
            T3
        ) is False

        assert get_notifications(connection)[0]["read_at"] == T2

        assert mark_notification_as_read(
            connection,
            999999,
            T3
        ) is False

        for invalid_id in (0, -1):
            expect_exception(
                ValueError,
                mark_notification_as_read,
                connection,
                invalid_id,
                T3
            )


# Test 14 - Mark All Notifications as Read

def test_mark_all_notifications_as_read():
    with temporary_database() as db_path:
        notification_ids = prepare_notifications(db_path, 3)

        connection = get_connection(db_path)

        try:
            mark_notification_as_read(
                connection,
                notification_ids[0],
                T2
            )

            assert mark_all_notifications_as_read(
                connection,
                T3
            ) == 2

            assert count_unread_notifications(connection) == 0

            notifications = {
                n["id"]: n
                for n in get_notifications(connection)
            }

            assert notifications[
                notification_ids[0]
            ]["read_at"] == T2

            assert notifications[
                notification_ids[1]
            ]["read_at"] == T3

            assert notifications[
                notification_ids[2]
            ]["read_at"] == T3

            assert mark_all_notifications_as_read(
                connection,
                T4
            ) == 0

        finally:
            connection.close()


# Test 15 - Notification Timestamp Constraint

def test_notification_timestamp_constraint():
    with test_db() as connection:
        _, _, notification_id = create_test_notification(
            connection
        )

        expect_exception(
            sqlite3.IntegrityError,
            mark_notification_as_read,
            connection,
            notification_id,
            "2025-01-01T10:00:00.000Z"
        )

        assert get_notifications(connection)[0]["read_at"] is None


# ============================================================
# NOTIFICATION ENGINE
# ============================================================

# Test 16 - Trigger Notification Messages

def test_trigger_messages():
    expected = {
        "HIGH_LATENCY": f"High latency detected on {HOST}",
        "HIGH_PACKET_LOSS": f"High packet loss detected on {HOST}",
        "HOST_UNREACHABLE": f"Host {HOST} is unreachable"
    }

    for alert_type, message in expected.items():
        assert build_notification_message(
            alert_type,
            "TRIGGER",
            HOST
        ) == message


# Test 17 - Resolve Notification Messages

def test_resolve_messages():
    expected = {
        "HIGH_LATENCY": f"Latency returned to normal on {HOST}",
        "HIGH_PACKET_LOSS": f"Packet loss returned to normal on {HOST}",
        "HOST_UNREACHABLE": f"Host {HOST} is reachable again"
    }

    for alert_type, message in expected.items():
        assert build_notification_message(
            alert_type,
            "RESOLVE",
            HOST
        ) == message


# Test 18 - Invalid Alert Type

def test_invalid_message_alert_type():
    for alert_type in ("UNKNOWN", "", "high_latency"):
        expect_exception(
            ValueError,
            build_notification_message,
            alert_type,
            "TRIGGER",
            HOST
        )


# Test 19 - Invalid Message Event Type

def test_invalid_message_event_type():
    for event_type in ("UNKNOWN", "", "trigger"):
        expect_exception(
            ValueError,
            build_notification_message,
            "HIGH_LATENCY",
            event_type,
            HOST
        )


# ============================================================
# REST API
# ============================================================

# Test 20 - API Empty Notifications

def test_api_empty_notifications():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get("/notifications"),
                200,
                []
            )


# Test 21 - API Notification Response Model

def test_api_notification_response():
    with temporary_database() as db_path:
        connection = get_connection(db_path)

        try:
            host_id, alert_id, notification_id = create_test_notification(
                connection
            )

            connection.commit()
        finally:
            connection.close()

        with api_client(db_path) as client:
            check_response(
                client.get("/notifications"),
                200,
                [{
                    "id": notification_id,
                    "alert_id": alert_id,
                    "event_type": "TRIGGER",
                    "message": MESSAGE,
                    "created_at": T1,
                    "read_at": None,
                    "host_id": host_id,
                    "ip_address": HOST
                }]
            )


# Test 22 - API Unread Filter

def test_api_unread_filter():
    with temporary_database() as db_path:
        notification_ids = prepare_notifications(db_path, 2)

        connection = get_connection(db_path)

        try:
            mark_notification_as_read(
                connection,
                notification_ids[0],
                T2
            )

            connection.commit()
        finally:
            connection.close()

        with api_client(db_path) as client:
            response = client.get(
                "/notifications",
                params={"unread_only": True}
            )

            check_response(response, 200)

            assert len(response.json()) == 1

            assert response.json()[0]["id"] == (
                notification_ids[1]
            )

            assert response.json()[0]["read_at"] is None


# Test 23 - API Notification Limit

def test_api_notification_limit():
    with temporary_database() as db_path:
        prepare_notifications(db_path, 5)

        with api_client(db_path) as client:
            response = client.get(
                "/notifications",
                params={"limit": 2}
            )

            check_response(response, 200)

            assert len(response.json()) == 2

            for limit in (1, 500):
                check_response(
                    client.get(
                        "/notifications",
                        params={"limit": limit}
                    ),
                    200
                )


# Test 24 - API Invalid Query Parameters

def test_api_invalid_query_parameters():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for limit in (0, -1, 501, "abc", 1.5):
                check_response(
                    client.get(
                        "/notifications",
                        params={"limit": limit}
                    ),
                    422
                )

            check_response(
                client.get(
                    "/notifications",
                    params={"unread_only": "invalid"}
                ),
                422
            )


# Test 25 - API Unread Count

def test_api_unread_count():
    with temporary_database() as db_path:
        prepare_notifications(db_path, 3)

        with api_client(db_path) as client:
            check_response(
                client.get("/notifications/unread/count"),
                200,
                {"count": 3}
            )


# Test 26 - API Mark Notification as Read

def test_api_mark_notification_as_read():
    with temporary_database() as db_path:
        notification_id = prepare_notifications(db_path, 1)[0]

        with api_client(db_path) as client:
            response = client.post(
                f"/notifications/{notification_id}/read"
            )

            check_response(response, 200)

            data = response.json()

            assert data["notification_id"] == notification_id
            assert isinstance(data["read_at"], str)

            timestamp = data["read_at"]

            response = client.get("/notifications")

            check_response(response, 200)

            assert response.json()[0]["read_at"] == timestamp

            check_response(
                client.get("/notifications/unread/count"),
                200,
                {"count": 0}
            )


# Test 27 - API Missing or Already Read Notification

def test_api_missing_or_read_notification():
    with temporary_database() as db_path:
        notification_id = prepare_notifications(db_path, 1)[0]

        with api_client(db_path) as client:
            check_response(
                client.post(
                    f"/notifications/{notification_id}/read"
                ),
                200
            )

            check_response(
                client.post(
                    f"/notifications/{notification_id}/read"
                ),
                404,
                {"detail": "No unread notification found"}
            )

            check_response(
                client.post("/notifications/999999/read"),
                404,
                {"detail": "No unread notification found"}
            )


# Test 28 - API Invalid Notification ID

def test_api_invalid_notification_id():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            for notification_id in ("0", "-1", "abc", "1.5"):
                check_response(
                    client.post(
                        f"/notifications/{notification_id}/read"
                    ),
                    422
                )


# Test 29 - API Mark All Notifications as Read

def test_api_mark_all_notifications_as_read():
    with temporary_database() as db_path:
        prepare_notifications(db_path, 3)

        with api_client(db_path) as client:
            check_response(
                client.post("/notifications/read-all"),
                200,
                {"updated_count": 3}
            )

            check_response(
                client.get("/notifications/unread/count"),
                200,
                {"count": 0}
            )

            check_response(
                client.get(
                    "/notifications",
                    params={"unread_only": True}
                ),
                200,
                []
            )

            check_response(
                client.post("/notifications/read-all"),
                200,
                {"updated_count": 0}
            )


# ============================================================
# INTEGRATION TESTING
# ============================================================

# Test 30 - Automatic Trigger Notification

def test_automatic_trigger_notification():
    with test_db() as connection:
        host_id = upsert_host(
            connection,
            HOST,
            "localhost"
        )

        events = process_measurement(
            connection,
            host_id,
            150.0,
            T1
        )

        assert events == [{
            "alert_type": "HIGH_LATENCY",
            "event": "TRIGGER"
        }]

        alert_id = get_active_alert_id(
            connection,
            host_id,
            "HIGH_LATENCY"
        )

        assert isinstance(alert_id, int)

        host = get_host_by_id(connection, host_id)

        assert host == {
            "id": host_id,
            "ip_address": HOST,
            "hostname": "localhost"
        }

        notifications = get_notifications(connection)

        assert len(notifications) == 1

        assert notifications[0]["alert_id"] == alert_id
        assert notifications[0]["event_type"] == "TRIGGER"
        assert notifications[0]["message"] == MESSAGE
        assert notifications[0]["created_at"] == T1
        assert notifications[0]["read_at"] is None


# Test 31 - Automatic Resolve Notification

def test_automatic_resolve_notification():
    with test_db() as connection:
        host_id = upsert_host(
            connection,
            HOST,
            "localhost"
        )

        process_measurement(
            connection,
            host_id,
            150.0,
            T1
        )

        alert_id = get_active_alert_id(
            connection,
            host_id,
            "HIGH_LATENCY"
        )

        events = process_measurement(
            connection,
            host_id,
            20.0,
            T2
        )

        assert events == [{
            "alert_type": "HIGH_LATENCY",
            "event": "RESOLVE"
        }]

        notifications = get_notifications(connection)

        assert len(notifications) == 2

        assert notifications[0]["event_type"] == "RESOLVE"
        assert notifications[0]["alert_id"] == alert_id

        assert notifications[0]["message"] == (
            f"Latency returned to normal on {HOST}"
        )

        assert notifications[0]["created_at"] == T2

        assert notifications[1]["event_type"] == "TRIGGER"
        assert notifications[1]["alert_id"] == alert_id

        assert get_active_alerts(connection) == []

        assert get_active_alert_id(
            connection,
            host_id,
            "HIGH_LATENCY"
        ) is None


# Test 32 - No Duplicate Notifications

def test_no_duplicate_notifications():
    with test_db() as connection:
        host_id = upsert_host(
            connection,
            HOST,
            "localhost"
        )

        process_measurement(
            connection,
            host_id,
            20.0,
            T1
        )

        assert get_notifications(connection) == []

        process_measurement(
            connection,
            host_id,
            150.0,
            T2
        )

        assert len(get_notifications(connection)) == 1

        events = process_measurement(
            connection,
            host_id,
            150.0,
            T3
        )

        assert events == []
        assert len(get_notifications(connection)) == 1

        process_measurement(
            connection,
            host_id,
            20.0,
            T4
        )

        assert len(get_notifications(connection)) == 2

        events = process_measurement(
            connection,
            host_id,
            20.0,
            "2026-01-01T10:20:00.000Z"
        )

        assert events == []
        assert len(get_notifications(connection)) == 2


# Test 33 - Notification Read Is Independent of Alert

def test_notification_read_independence():
    with test_db() as connection:
        host_id = upsert_host(
            connection,
            HOST,
            "localhost"
        )

        process_measurement(
            connection,
            host_id,
            150.0,
            T1
        )

        notification = get_notifications(connection)[0]

        assert mark_notification_as_read(
            connection,
            notification["id"],
            T2
        ) is True

        alerts = get_active_alerts(connection)

        assert len(alerts) == 1
        assert alerts[0]["acknowledged_at"] is None

        history = get_alert_history(connection, host_id)

        assert history[0]["resolved_at"] is None
        assert history[0]["acknowledged_at"] is None

        assert count_unread_notifications(connection) == 0


# Test 34 - Notification Transaction Rollback

def test_notification_transaction_rollback():
    with temporary_database() as db_path:
        connection = get_connection(db_path)

        try:
            connection.execute(
                """
                UPDATE alert_config
                SET failure_threshold = 1
                WHERE id = 1
                """
            ).close()

            connection.commit()
        finally:
            connection.close()

        with patch(
            "netwatch.persistence.resolve_hostname",
            return_value=[HOST]
        ), patch(
            "netwatch.persistence.measure_statistics",
            return_value=make_statistics(150.0)
        ), patch(
            "netwatch.persistence.get_utc_timestamp",
            return_value=T1
        ), patch(
            "netwatch.alerts.upsert_alert_state",
            side_effect=RuntimeError("Simulated failure")
        ):
            expect_exception(
                RuntimeError,
                monitor_and_save,
                db_path,
                HOST
            )

        connection = get_connection(db_path)

        try:
            assert get_notifications(connection) == []
            assert get_active_alerts(connection) == []

            for table in (
                "hosts",
                "icmp_statistics",
                "alerts",
                "alert_states",
                "notifications"
            ):
                cursor = connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                )

                try:
                    assert cursor.fetchone()[0] == 0, (
                        f"Rollback failed for table {table}"
                    )
                finally:
                    cursor.close()

        finally:
            connection.close()


# Test 35 - Notification Persistence Across API Restart

def test_notification_persistence():
    with temporary_database() as db_path:
        connection = get_connection(db_path)

        try:
            host_id = upsert_host(
                connection,
                HOST,
                "localhost"
            )

            process_measurement(
                connection,
                host_id,
                150.0,
                T1
            )

            process_measurement(
                connection,
                host_id,
                20.0,
                T2
            )

            connection.commit()

        finally:
            connection.close()

        with api_client(db_path) as client:
            response = client.get("/notifications")

            check_response(response, 200)

            notifications = response.json()

            assert len(notifications) == 2

            notification_id = notifications[0]["id"]

            check_response(
                client.post(
                    f"/notifications/{notification_id}/read"
                ),
                200
            )

            response = client.get("/notifications")

            check_response(response, 200)

            expected = response.json()

        with api_client(db_path) as client:
            check_response(
                client.get("/notifications"),
                200,
                expected
            )

            check_response(
                client.get("/notifications/unread/count"),
                200,
                {"count": 1}
            )


# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    (
        "Notification Creation",
        test_notification_creation
    ),
    (
        "Invalid Alert ID",
        test_invalid_alert_id
    ),
    (
        "Invalid Event Type",
        test_invalid_event_type
    ),
    (
        "Empty Notification Message",
        test_empty_message
    ),
    (
        "Foreign Key Enforcement",
        test_notification_foreign_key
    ),
    (
        "Duplicate Notification Prevention",
        test_duplicate_notification
    ),
    (
        "Empty Notification List",
        test_empty_notification_list
    ),
    (
        "Notification Ordering",
        test_notification_ordering
    ),
    (
        "Notification Limit",
        test_notification_limit
    ),
    (
        "Invalid Notification Limit",
        test_invalid_notification_limit
    ),
    (
        "Unread Notification Filter",
        test_unread_notification_filter
    ),
    (
        "Unread Notification Count",
        test_unread_count
    ),
    (
        "Mark Notification as Read",
        test_mark_notification_as_read
    ),
    (
        "Mark All Notifications as Read",
        test_mark_all_notifications_as_read
    ),
    (
        "Notification Timestamp Constraint",
        test_notification_timestamp_constraint
    ),

    (
        "Trigger Notification Messages",
        test_trigger_messages
    ),
    (
        "Resolve Notification Messages",
        test_resolve_messages
    ),
    (
        "Invalid Message Alert Type",
        test_invalid_message_alert_type
    ),
    (
        "Invalid Message Event Type",
        test_invalid_message_event_type
    ),

    (
        "API Empty Notifications",
        test_api_empty_notifications
    ),
    (
        "API Notification Response Model",
        test_api_notification_response
    ),
    (
        "API Unread Filter",
        test_api_unread_filter
    ),
    (
        "API Notification Limit",
        test_api_notification_limit
    ),
    (
        "API Invalid Query Parameters",
        test_api_invalid_query_parameters
    ),
    (
        "API Unread Count",
        test_api_unread_count
    ),
    (
        "API Mark Notification as Read",
        test_api_mark_notification_as_read
    ),
    (
        "API Missing or Already Read Notification",
        test_api_missing_or_read_notification
    ),
    (
        "API Invalid Notification ID",
        test_api_invalid_notification_id
    ),
    (
        "API Mark All Notifications as Read",
        test_api_mark_all_notifications_as_read
    ),

    (
        "Automatic Trigger Notification",
        test_automatic_trigger_notification
    ),
    (
        "Automatic Resolve Notification",
        test_automatic_resolve_notification
    ),
    (
        "No Duplicate Notifications",
        test_no_duplicate_notifications
    ),
    (
        "Notification Read Independence",
        test_notification_read_independence
    ),
    (
        "Notification Transaction Rollback",
        test_notification_transaction_rollback
    ),
    (
        "Notification Persistence",
        test_notification_persistence
    )
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()

            print(
                f"Test NOTIFICATION-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception:
            print(
                f"Test NOTIFICATION-{index:02d} "
                f"{name} - FAILED"
            )
            raise

    print()
    print(f"ALL {len(TESTS)} NOTIFICATION TESTS PASSED")


if __name__ == "__main__":
    main()