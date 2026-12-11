
import asyncio
import os

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from api.app import app

from netwatch.database import (
    initialize_database,
    get_connection
)


# ============================================================
# CONSTANTS
# ============================================================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOSTNAME = "192.168.1.10"
IP_ADDRESS = "192.168.1.10"

TIMESTAMP = "2026-01-01T10:00:00.000Z"

ALERT_CONFIG = {
    "latency_threshold": 100.0,
    "packet_loss_threshold": 25.0,
    "failure_threshold": 1,
    "recovery_threshold": 1
}

DEFAULT_CONFIG = {
    "latency_threshold": 100.0,
    "packet_loss_threshold": 25.0,
    "failure_threshold": 3,
    "recovery_threshold": 3
}


# ============================================================
# HELPERS
# ============================================================

def make_statistics(latency=20.0, received=4):
    sent = 4
    lost = sent - received

    return {
        "packets_sent": sent,
        "packets_received": received,
        "packets_lost": lost,
        "packet_loss": lost / sent * 100,
        "rtt_min": latency if received else None,
        "rtt_max": latency if received else None,
        "rtt_avg": latency if received else None
    }


@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(
            Path(directory) / "test.db"
        )

        initialize_database(
            db_path,
            SCHEMA
        )

        with patch.dict(
            os.environ,
            {"NETWATCH_DB_PATH": db_path}
        ):
            yield db_path


@contextmanager
def mocked_monitoring(statistics):
    with (
        patch(
            "netwatch.persistence.resolve_hostname",
            return_value=[IP_ADDRESS]
        ),
        patch(
            "netwatch.persistence.measure_statistics",
            return_value=statistics
        ),
        patch(
            "netwatch.persistence.get_utc_timestamp",
            return_value=TIMESTAMP
        )
    ):
        yield


def configure_alerts(client, config=None):
    if config is None:
        config = ALERT_CONFIG.copy()

    response = client.put(
        "/alerts/config",
        json=config
    )

    assert response.status_code == 200
    assert response.json() == config


def monitor(client, statistics):
    with mocked_monitoring(statistics):
        response = client.post(
            "/monitoring/icmp",
            json={
                "hostname": HOSTNAME
            }
        )

    assert response.status_code == 200
    assert response.json() == statistics

    return response.json()


def get_host(client):
    response = client.get(
        f"/hosts/{IP_ADDRESS}"
    )

    assert response.status_code == 200

    host = response.json()

    assert host["ip_address"] == IP_ADDRESS
    assert host["hostname"] == HOSTNAME

    return host


def get_active_alerts(client):
    response = client.get(
        "/alerts/active"
    )

    assert response.status_code == 200

    return response.json()


def get_notifications(client):
    response = client.get(
        "/notifications"
    )

    assert response.status_code == 200

    return response.json()


def get_unread_count(client):
    response = client.get(
        "/notifications/unread/count"
    )

    assert response.status_code == 200

    return response.json()["count"]


def receive_event(client, websocket, timeout=5):
    """
    Receive a real WebSocket message with a bounded wait.

    Uses the TestClient's portal to run an asynchronous
    receive operation in its event loop.
    """

    async def receive():
        async with asyncio.timeout(timeout):
            message = await websocket._send_rx.receive()

        assert message["type"] == "websocket.send"

        import json

        return json.loads(message["text"])

    return client.portal.call(receive)


def receive_events(client, websocket, count):
    return [
        receive_event(client, websocket)
        for _ in range(count)
    ]


def find_event(events, event_type):
    matches = [
        event
        for event in events
        if event["event"] == event_type
    ]

    assert len(matches) == 1, (
        f"Expected one {event_type} event"
    )

    return matches[0]


# ============================================================
# E2E-01 — MONITORING AND HISTORICAL DATA
# ============================================================

def e2e01():
    with temporary_database():
        with TestClient(app) as client:

            first = make_statistics(20.0)
            second = make_statistics(40.0)

            monitor(client, first)
            monitor(client, second)

            host = get_host(client)

            response = client.get("/hosts")

            assert response.status_code == 200
            assert len(response.json()) == 1

            response = client.get(
                "/history/icmp",
                params={
                    "host_id": host["id"]
                }
            )

            assert response.status_code == 200

            history = response.json()

            assert len(history) == 2

            assert history[0]["rtt_avg"] == 40.0
            assert history[1]["rtt_avg"] == 20.0

            assert history[0]["packets_sent"] == 4
            assert history[0]["packets_received"] == 4
            assert history[0]["packets_lost"] == 0
            assert history[0]["packet_loss"] == 0.0

            assert get_active_alerts(client) == []

            assert get_notifications(client) == []


# ============================================================
# E2E-02 — COMPLETE ALERT LIFECYCLE
# ============================================================

def e2e02():
    with temporary_database():
        with TestClient(app) as client:

            configure_alerts(client)

            # Trigger an alert.
            monitor(
                client,
                make_statistics(150.0)
            )

            host = get_host(client)

            alerts = get_active_alerts(client)

            assert len(alerts) == 1

            alert = alerts[0]

            assert alert["alert_type"] == "HIGH_LATENCY"
            assert alert["severity"] == "WARNING"
            assert alert["acknowledged_at"] is None

            alert_id = alert["id"]

            notifications = get_notifications(client)

            assert len(notifications) == 1

            assert notifications[0]["alert_id"] == alert_id

            assert (
                notifications[0]["event_type"]
                == "TRIGGER"
            )

            assert get_unread_count(client) == 1

            # Acknowledge the alert.
            response = client.post(
                f"/alerts/{alert_id}/acknowledge"
            )

            assert response.status_code == 200

            alerts = get_active_alerts(client)

            assert len(alerts) == 1

            assert alerts[0]["acknowledged_at"] is not None

            # Acknowledging an alert does not mark
            # its notification as read.
            assert get_unread_count(client) == 1

            # Recover normal conditions.
            monitor(
                client,
                make_statistics(20.0)
            )

            assert get_active_alerts(client) == []

            response = client.get(
                "/alerts/history",
                params={
                    "host_id": host["id"]
                }
            )

            assert response.status_code == 200

            history = response.json()

            assert len(history) == 1
            assert history[0]["id"] == alert_id
            assert history[0]["resolved_at"] is not None
            assert history[0]["acknowledged_at"] is not None

            notifications = get_notifications(client)

            assert len(notifications) == 2

            assert {
                item["event_type"]
                for item in notifications
            } == {
                "TRIGGER",
                "RESOLVE"
            }

            assert all(
                item["alert_id"] == alert_id
                for item in notifications
            )

            assert get_unread_count(client) == 2


# ============================================================
# E2E-03 — MULTIPLE ALERT GENERATION
# ============================================================

def e2e03():
    with temporary_database():
        with TestClient(app) as client:

            configure_alerts(client)

            # Complete packet loss.
            monitor(
                client,
                make_statistics(
                    latency=None,
                    received=0
                )
            )

            alerts = get_active_alerts(client)

            assert len(alerts) == 2

            assert {
                alert["alert_type"]: alert["severity"]
                for alert in alerts
            } == {
                "HIGH_PACKET_LOSS": "WARNING",
                "HOST_UNREACHABLE": "CRITICAL"
            }

            assert get_unread_count(client) == 2

            # Repeated failure must not create duplicates.
            monitor(
                client,
                make_statistics(
                    latency=None,
                    received=0
                )
            )

            assert len(get_active_alerts(client)) == 2

            assert len(get_notifications(client)) == 2

            # Recover both alerts.
            monitor(
                client,
                make_statistics(20.0)
            )

            assert get_active_alerts(client) == []

            notifications = get_notifications(client)

            assert len(notifications) == 4

            assert sum(
                item["event_type"] == "TRIGGER"
                for item in notifications
            ) == 2

            assert sum(
                item["event_type"] == "RESOLVE"
                for item in notifications
            ) == 2


# ============================================================
# E2E-04 — NOTIFICATION READ LIFECYCLE
# ============================================================

def e2e04():
    with temporary_database():
        with TestClient(app) as client:

            configure_alerts(client)

            monitor(
                client,
                make_statistics(150.0)
            )

            monitor(
                client,
                make_statistics(20.0)
            )

            notifications = get_notifications(client)

            assert len(notifications) == 2
            assert get_unread_count(client) == 2

            notification_id = notifications[0]["id"]

            response = client.post(
                f"/notifications/{notification_id}/read"
            )

            assert response.status_code == 200

            assert get_unread_count(client) == 1

            response = client.get(
                "/notifications",
                params={
                    "unread_only": True
                }
            )

            assert response.status_code == 200

            unread = response.json()

            assert len(unread) == 1

            assert unread[0]["id"] != notification_id

            response = client.post(
                "/notifications/read-all"
            )

            assert response.status_code == 200

            assert response.json() == {
                "updated_count": 1
            }

            assert get_unread_count(client) == 0

            notifications = get_notifications(client)

            assert len(notifications) == 2

            assert all(
                item["read_at"] is not None
                for item in notifications
            )

            response = client.post(
                "/notifications/read-all"
            )

            assert response.status_code == 200

            assert response.json() == {
                "updated_count": 0
            }


# ============================================================
# E2E-05 — ALERT CONFIGURATION PERSISTENCE
# ============================================================

def e2e05():
    with temporary_database():
        with TestClient(app) as client:

            response = client.get(
                "/alerts/config"
            )

            assert response.status_code == 200

            assert response.json() == DEFAULT_CONFIG

            custom_config = {
                "latency_threshold": 70.0,
                "packet_loss_threshold": 50.0,
                "failure_threshold": 2,
                "recovery_threshold": 2
            }

            configure_alerts(
                client,
                custom_config
            )

            # First anomalous measurement.
            monitor(
                client,
                make_statistics(80.0)
            )

            assert get_active_alerts(client) == []

            # Second anomalous measurement.
            monitor(
                client,
                make_statistics(80.0)
            )

            alerts = get_active_alerts(client)

            assert len(alerts) == 1

            assert (
                alerts[0]["alert_type"]
                == "HIGH_LATENCY"
            )

            # One healthy measurement is insufficient.
            monitor(
                client,
                make_statistics(20.0)
            )

            assert len(get_active_alerts(client)) == 1

            # Second healthy measurement resolves the alert.
            monitor(
                client,
                make_statistics(20.0)
            )

            assert get_active_alerts(client) == []

        # Restart the application with the same database.
        with TestClient(app) as client:

            response = client.get(
                "/alerts/config"
            )

            assert response.status_code == 200

            assert response.json() == custom_config


# ============================================================
# E2E-06 — REAL-TIME WEBSOCKET MONITORING
# ============================================================

def e2e06():
    with temporary_database():
        with TestClient(app) as client:

            with client.websocket_connect("/ws") as websocket:

                stats = make_statistics(35.0)

                monitor(client, stats)

                event = receive_event(
                    client,
                    websocket
                )

                assert event["event"] == "ICMP_UPDATE"

                data = event["data"]

                assert data["hostname"] == HOSTNAME

                assert data["ip_address"] == IP_ADDRESS

                assert data["statistics"] == stats

                host = get_host(client)

                assert data["host_id"] == host["id"]

                response = client.get(
                    "/history/icmp",
                    params={
                        "host_id": host["id"]
                    }
                )

                assert response.status_code == 200

                history = response.json()

                assert len(history) == 1

                assert history[0]["rtt_avg"] == 35.0

                assert (
                    history[0]["timestamp"]
                    == data["timestamp"]
                )


# ============================================================
# E2E-07 — REAL-TIME ALERT AND NOTIFICATION
# ============================================================

def e2e07():
    with temporary_database():
        with TestClient(app) as client:

            configure_alerts(client)

            with client.websocket_connect("/ws") as websocket:

                monitor(
                    client,
                    make_statistics(150.0)
                )

                events = receive_events(
                    client,
                    websocket,
                    3
                )

                icmp_event = find_event(
                    events,
                    "ICMP_UPDATE"
                )

                alert_event = find_event(
                    events,
                    "ALERT_UPDATE"
                )

                notification_event = find_event(
                    events,
                    "NOTIFICATION_UPDATE"
                )

                host = get_host(client)

                assert (
                    icmp_event["data"]["host_id"]
                    == host["id"]
                )

                assert alert_event["data"]["alerts"] == [
                    {
                        "alert_type": "HIGH_LATENCY",
                        "event": "TRIGGER"
                    }
                ]

                assert (
                    notification_event["data"]["new_notifications"]
                    == 1
                )

                assert len(get_active_alerts(client)) == 1
                assert get_unread_count(client) == 1

                # Recover normal latency.
                monitor(
                    client,
                    make_statistics(20.0)
                )

                events = receive_events(
                    client,
                    websocket,
                    3
                )

                alert_event = find_event(
                    events,
                    "ALERT_UPDATE"
                )

                assert alert_event["data"]["alerts"] == [
                    {
                        "alert_type": "HIGH_LATENCY",
                        "event": "RESOLVE"
                    }
                ]

                notification_event = find_event(
                    events,
                    "NOTIFICATION_UPDATE"
                )

                assert (
                    notification_event["data"]["new_notifications"]
                    == 1
                )

                assert get_active_alerts(client) == []

                assert get_unread_count(client) == 2


# ============================================================
# E2E-08 — MULTIPLE WEBSOCKET CLIENTS
# ============================================================

def e2e08():
    with temporary_database():
        with TestClient(app) as client:

            with client.websocket_connect("/ws") as websocket1:

                with client.websocket_connect("/ws") as websocket2:

                    stats = make_statistics(25.0)

                    monitor(client, stats)

                    event1 = receive_event(
                        client,
                        websocket1
                    )

                    event2 = receive_event(
                        client,
                        websocket2
                    )

                    assert event1 == event2

                    assert event1["event"] == "ICMP_UPDATE"

                    assert event1["data"]["statistics"] == stats

                # Client 2 is now disconnected.
                # Client 1 must continue receiving events.

                stats = make_statistics(45.0)

                monitor(client, stats)

                event = receive_event(
                    client,
                    websocket1
                )

                assert event["event"] == "ICMP_UPDATE"

                assert event["data"]["statistics"] == stats


# ============================================================
# E2E-09 — SCHEDULER AND WEBSOCKET INTEGRATION
# ============================================================

def e2e09():
    with temporary_database():
        with TestClient(app) as client:

            stats = make_statistics(30.0)

            with client.websocket_connect("/ws") as websocket:

                with mocked_monitoring(stats):

                    response = client.post(
                        "/scheduler/jobs",
                        json={
                            "hostname": HOSTNAME,
                            "interval": 3600
                        }
                    )

                    assert response.status_code == 200

                    job_id = response.json()["id"]

                    scheduler = app.state.scheduler

                    job = scheduler.get_job(job_id)

                    assert job is not None

                    try:
                        # Execute the scheduled job immediately,
                        # without waiting one hour.
                        scheduler.modify_job(
                            job_id,
                            next_run_time=datetime.now(
                                timezone.utc
                            )
                        )

                        event = receive_event(
                            client,
                            websocket
                        )

                        assert event["event"] == "ICMP_UPDATE"

                        assert event["data"]["hostname"] == HOSTNAME

                        assert event["data"]["statistics"] == stats

                        host = get_host(client)

                        response = client.get(
                            "/history/icmp",
                            params={
                                "host_id": host["id"]
                            }
                        )

                        assert response.status_code == 200

                        history = response.json()

                        assert len(history) == 1

                        assert history[0]["rtt_avg"] == 30.0

                    finally:
                        response = client.delete(
                            f"/scheduler/jobs/{HOSTNAME}"
                        )

                        assert response.status_code == 200

                    assert scheduler.get_job(job_id) is None


# ============================================================
# E2E-10 — APPLICATION RESTART AND DATA PERSISTENCE
# ============================================================

def e2e10():
    with temporary_database():

        with TestClient(app) as client:

            configure_alerts(client)

            # No WebSocket client is connected.
            monitor(
                client,
                make_statistics(150.0)
            )

            host = get_host(client)

            host_id = host["id"]

            alerts = get_active_alerts(client)

            assert len(alerts) == 1

            alert_id = alerts[0]["id"]

            notifications = get_notifications(client)

            assert len(notifications) == 1

            notification_id = notifications[0]["id"]

            assert get_unread_count(client) == 1

            old_manager = app.state.connection_manager
            old_dispatcher = app.state.event_dispatcher
            old_scheduler = app.state.scheduler

        assert not old_scheduler.running

        # Start a new application lifecycle.
        with TestClient(app) as client:

            assert (
                app.state.connection_manager
                is not old_manager
            )

            assert (
                app.state.event_dispatcher
                is not old_dispatcher
            )

            assert (
                app.state.scheduler
                is not old_scheduler
            )

            assert app.state.connection_manager.active_connections == []

            host = get_host(client)

            assert host["id"] == host_id

            alerts = get_active_alerts(client)

            assert len(alerts) == 1

            assert alerts[0]["id"] == alert_id

            notifications = get_notifications(client)

            assert len(notifications) == 1

            assert notifications[0]["id"] == notification_id

            assert get_unread_count(client) == 1

            # The notification generated while offline
            # remains available through the REST API.
            response = client.post(
                f"/notifications/{notification_id}/read"
            )

            assert response.status_code == 200

            assert get_unread_count(client) == 0

            # Monitoring continues after restart.
            monitor(
                client,
                make_statistics(20.0)
            )

            assert get_active_alerts(client) == []

            assert len(get_notifications(client)) == 2

            assert get_unread_count(client) == 1


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (
        e2e01,
        "Monitoring and Historical Data"
    ),
    (
        e2e02,
        "Complete Alert Lifecycle"
    ),
    (
        e2e03,
        "Multiple Alert Generation"
    ),
    (
        e2e04,
        "Notification Read Lifecycle"
    ),
    (
        e2e05,
        "Alert Configuration Persistence"
    ),
    (
        e2e06,
        "Real-Time WebSocket Monitoring"
    ),
    (
        e2e07,
        "Real-Time Alert and Notification"
    ),
    (
        e2e08,
        "Multiple WebSocket Clients"
    ),
    (
        e2e09,
        "Scheduler and WebSocket Integration"
    ),
    (
        e2e10,
        "Application Restart and Data Persistence"
    )
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    passed = 0

    print("\n" + "=" * 70)
    print("NETWATCH — END-TO-END TEST SUITE")
    print("=" * 70 + "\n")

    for index, (test, name) in enumerate(TESTS, 1):

        try:
            test()

            passed += 1

            print(
                f"Test E2E-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:

            print(
                f"Test E2E-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)

    print(
        f"Tests passed: {passed}/{len(TESTS)}"
    )

    print(
        f"ALL {len(TESTS)} E2E TESTS PASSED"
    )

    print("=" * 70)


if __name__ == "__main__":
    main()
