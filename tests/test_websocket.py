
import asyncio
import logging

from concurrent.futures import Future
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from api.app import app
from api.websocket_manager import ConnectionManager
from api.event_dispatcher import EventDispatcher

from netwatch.database import (
    initialize_database,
    get_connection
)

from netwatch.persistence import monitor_and_save

from netwatch.scheduler import (
    create_scheduler,
    add_monitoring_job
)


# ============================================================
# CONSTANTS
# ============================================================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOSTNAME = "localhost"
IP_ADDRESS = "127.0.0.1"

TIMESTAMP = "2026-12-11T10:00:00.000Z"

MESSAGE = {
    "event": "TEST_EVENT",
    "data": {
        "value": 42
    }
}


# ============================================================
# HELPERS
# ============================================================

def make_websocket():
    websocket = MagicMock()

    websocket.accept = AsyncMock()
    websocket.send_json = AsyncMock()
    websocket.receive_text = AsyncMock()
    websocket.close = AsyncMock()

    return websocket


def make_statistics(latency=50.0):
    return {
        "packets_sent": 4,
        "packets_received": 4,
        "packets_lost": 0,
        "packet_loss": 0.0,
        "rtt_min": latency,
        "rtt_max": latency,
        "rtt_avg": latency
    }


@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        initialize_database(db_path, SCHEMA)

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


def configure_alerts(
    db_path,
    latency_threshold=100.0,
    failure_threshold=1,
    recovery_threshold=1
):
    connection = get_connection(db_path)

    try:
        connection.execute(
            """
            UPDATE alert_config
            SET latency_threshold = ?,
                failure_threshold = ?,
                recovery_threshold = ?
            WHERE id = 1;
            """,
            (
                latency_threshold,
                failure_threshold,
                recovery_threshold
            )
        )

        connection.commit()

    finally:
        connection.close()


def count_rows(db_path, table):
    allowed_tables = {
        "hosts",
        "icmp_statistics",
        "alerts",
        "alert_states",
        "notifications"
    }

    assert table in allowed_tables

    connection = get_connection(db_path)

    try:
        return connection.execute(
            f"SELECT COUNT(*) FROM {table};"
        ).fetchone()[0]

    finally:
        connection.close()


def event_types(events):
    return [
        event["event"]
        for event in events
    ]


def fake_schedule(coroutine, loop):
    """
    Simulate successful coroutine scheduling without
    leaving an unawaited coroutine.
    """
    coroutine.close()

    future = Future()
    future.set_result(None)

    return future


# ============================================================
# CONNECTION MANAGER TESTS
# ============================================================

# WS-01
def test_manager_initialization():
    manager = ConnectionManager()

    assert manager.active_connections == []


# WS-02
def test_manager_connect():

    async def scenario():
        manager = ConnectionManager()
        websocket = make_websocket()

        await manager.connect(websocket)

        websocket.accept.assert_awaited_once()

        assert manager.active_connections == [
            websocket
        ]

    asyncio.run(scenario())


# WS-03
def test_manager_multiple_connections():

    async def scenario():
        manager = ConnectionManager()

        websockets = [
            make_websocket()
            for _ in range(3)
        ]

        for websocket in websockets:
            await manager.connect(websocket)

        assert len(manager.active_connections) == 3

        assert manager.active_connections == websockets

    asyncio.run(scenario())


# WS-04
def test_manager_failed_connection():

    async def scenario():
        manager = ConnectionManager()
        websocket = make_websocket()

        websocket.accept.side_effect = RuntimeError(
            "Connection failed"
        )

        try:
            await manager.connect(websocket)

        except RuntimeError as error:
            assert str(error) == "Connection failed"

        else:
            raise AssertionError(
                "Expected RuntimeError"
            )

        assert manager.active_connections == []

    asyncio.run(scenario())


# WS-05
def test_manager_disconnect():

    async def scenario():
        manager = ConnectionManager()
        websocket = make_websocket()

        await manager.connect(websocket)

        manager.disconnect(websocket)

        assert manager.active_connections == []

        websocket.close.assert_not_awaited()

    asyncio.run(scenario())


# WS-06
def test_manager_unknown_disconnect():
    manager = ConnectionManager()
    websocket = make_websocket()

    manager.disconnect(websocket)
    manager.disconnect(websocket)

    assert manager.active_connections == []


# WS-07
def test_personal_message():

    async def scenario():
        manager = ConnectionManager()

        websocket1 = make_websocket()
        websocket2 = make_websocket()

        await manager.connect(websocket1)
        await manager.connect(websocket2)

        await manager.send_personal_message(
            MESSAGE,
            websocket1
        )

        websocket1.send_json.assert_awaited_once_with(
            MESSAGE
        )

        websocket2.send_json.assert_not_awaited()

    asyncio.run(scenario())


# WS-08
def test_personal_message_unknown_client():

    async def scenario():
        manager = ConnectionManager()
        websocket = make_websocket()

        await manager.send_personal_message(
            MESSAGE,
            websocket
        )

        websocket.send_json.assert_not_awaited()

    asyncio.run(scenario())


# WS-09
def test_broadcast_multiple_clients():

    async def scenario():
        manager = ConnectionManager()

        websockets = [
            make_websocket()
            for _ in range(3)
        ]

        for websocket in websockets:
            await manager.connect(websocket)

        await manager.broadcast(MESSAGE)

        for websocket in websockets:
            websocket.send_json.assert_awaited_once_with(
                MESSAGE
            )

        assert len(manager.active_connections) == 3

    asyncio.run(scenario())


# WS-10
def test_broadcast_disconnected_clients():

    async def scenario():
        manager = ConnectionManager()

        websocket1 = make_websocket()
        websocket2 = make_websocket()
        websocket3 = make_websocket()
        websocket4 = make_websocket()

        websocket2.send_json.side_effect = (
            WebSocketDisconnect(code=1006)
        )

        websocket3.send_json.side_effect = OSError(
            "Connection lost"
        )

        for websocket in (
            websocket1,
            websocket2,
            websocket3,
            websocket4
        ):
            await manager.connect(websocket)

        await manager.broadcast(MESSAGE)

        assert manager.active_connections == [
            websocket1,
            websocket4
        ]

        websocket1.send_json.assert_awaited_once_with(
            MESSAGE
        )

        websocket4.send_json.assert_awaited_once_with(
            MESSAGE
        )

    asyncio.run(scenario())


# ============================================================
# EVENT DISPATCHER TESTS
# ============================================================

# WS-11
def test_dispatcher_initialization():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    try:
        dispatcher = EventDispatcher(manager, loop)

        assert dispatcher.manager is manager
        assert dispatcher.loop is loop

    finally:
        loop.close()


# WS-12
def test_dispatcher_scheduling():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    try:
        dispatcher = EventDispatcher(manager, loop)

        with patch(
            "api.event_dispatcher.asyncio.run_coroutine_threadsafe",
            side_effect=fake_schedule
        ) as schedule:

            dispatcher.dispatch(MESSAGE)

            schedule.assert_called_once()

            coroutine, scheduled_loop = (
                schedule.call_args.args
            )

            assert asyncio.iscoroutine(coroutine)
            assert scheduled_loop is loop

    finally:
        loop.close()


# WS-13
def test_dispatcher_callback_registration():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    future = MagicMock(spec=Future)

    def schedule(coroutine, target_loop):
        coroutine.close()
        return future

    try:
        dispatcher = EventDispatcher(manager, loop)

        with patch(
            "api.event_dispatcher.asyncio.run_coroutine_threadsafe",
            side_effect=schedule
        ):
            dispatcher.dispatch(MESSAGE)

        future.add_done_callback.assert_called_once_with(
            dispatcher._handle_result
        )

    finally:
        loop.close()


# WS-14
def test_dispatcher_successful_future():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    try:
        dispatcher = EventDispatcher(manager, loop)

        future = Future()
        future.set_result(None)

        with patch(
            "api.event_dispatcher.logger.error"
        ) as logger_error:

            dispatcher._handle_result(future)

            logger_error.assert_not_called()

    finally:
        loop.close()


# WS-15
def test_dispatcher_failed_future():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    try:
        dispatcher = EventDispatcher(manager, loop)

        future = Future()

        future.set_exception(
            RuntimeError("Broadcast failure")
        )

        with patch(
            "api.event_dispatcher.logger.error"
        ) as logger_error:

            dispatcher._handle_result(future)

            logger_error.assert_called_once()

    finally:
        loop.close()


# WS-16
def test_dispatcher_cancelled_future():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    try:
        dispatcher = EventDispatcher(manager, loop)

        future = Future()
        future.cancel()

        assert future.cancelled()

        with patch(
            "api.event_dispatcher.logger.error"
        ) as logger_error:

            dispatcher._handle_result(future)

            logger_error.assert_not_called()

    finally:
        loop.close()


# WS-17
def test_dispatcher_closed_loop():
    manager = ConnectionManager()
    loop = asyncio.new_event_loop()

    dispatcher = EventDispatcher(manager, loop)

    loop.close()

    with (
        patch(
            "api.event_dispatcher.logger.warning"
        ) as warning,
        patch(
            "api.event_dispatcher.asyncio.run_coroutine_threadsafe"
        ) as schedule
    ):
        dispatcher.dispatch(MESSAGE)

        warning.assert_called_once()
        schedule.assert_not_called()


# WS-18
def test_dispatcher_thread_safe_broadcast():

    async def scenario():
        manager = ConnectionManager()
        websocket = make_websocket()

        received = asyncio.Event()

        async def send_message(message):
            assert message == MESSAGE
            received.set()

        websocket.send_json.side_effect = send_message

        await manager.connect(websocket)

        loop = asyncio.get_running_loop()

        dispatcher = EventDispatcher(
            manager,
            loop
        )

        # Dispatch from another thread.
        await asyncio.to_thread(
            dispatcher.dispatch,
            MESSAGE
        )

        await asyncio.wait_for(
            received.wait(),
            timeout=5
        )

        websocket.send_json.assert_awaited_once_with(
            MESSAGE
        )

    asyncio.run(scenario())


# ============================================================
# PERSISTENCE EVENT TESTS
# ============================================================

# WS-19
def test_monitoring_without_callback():
    with temporary_database() as db_path:
        stats = make_statistics()

        with mocked_monitoring(stats):

            result = monitor_and_save(
                db_path,
                HOSTNAME
            )

        assert result == stats

        assert count_rows(
            db_path,
            "icmp_statistics"
        ) == 1


# WS-20
def test_icmp_event_structure():
    with temporary_database() as db_path:
        events = []
        stats = make_statistics()

        with mocked_monitoring(stats):

            result = monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        assert result == stats
        assert len(events) == 1

        assert events[0] == {
            "event": "ICMP_UPDATE",
            "data": {
                "host_id": 1,
                "hostname": HOSTNAME,
                "ip_address": IP_ADDRESS,
                "timestamp": TIMESTAMP,
                "statistics": stats
            }
        }


# WS-21
def test_event_after_database_commit():
    with temporary_database() as db_path:
        events = []
        committed_rows = []

        def callback(message):
            events.append(message)

            committed_rows.append(
                count_rows(
                    db_path,
                    "icmp_statistics"
                )
            )

        with mocked_monitoring(make_statistics()):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=callback
            )

        assert event_types(events) == [
            "ICMP_UPDATE"
        ]

        # A separate database connection must be able
        # to read the committed measurement.
        assert committed_rows == [1]


# WS-22
def test_alert_trigger_event():
    with temporary_database() as db_path:
        configure_alerts(db_path)

        events = []

        with mocked_monitoring(make_statistics(150.0)):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        assert event_types(events) == [
            "ICMP_UPDATE",
            "ALERT_UPDATE",
            "NOTIFICATION_UPDATE"
        ]

        alert_event = events[1]

        assert alert_event["data"]["alerts"] == [
            {
                "alert_type": "HIGH_LATENCY",
                "event": "TRIGGER"
            }
        ]

        assert count_rows(db_path, "alerts") == 1

        assert count_rows(
            db_path,
            "notifications"
        ) == 1


# WS-23
def test_notification_event_structure():
    with temporary_database() as db_path:
        configure_alerts(db_path)

        events = []

        with mocked_monitoring(make_statistics(150.0)):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        notification_event = events[2]

        assert notification_event == {
            "event": "NOTIFICATION_UPDATE",
            "data": {
                "host_id": 1,
                "timestamp": TIMESTAMP,
                "new_notifications": 1
            }
        }


# WS-24
def test_no_duplicate_alert_events():
    with temporary_database() as db_path:
        configure_alerts(db_path)

        events = []

        with mocked_monitoring(make_statistics(150.0)):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

            events.clear()

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        assert event_types(events) == [
            "ICMP_UPDATE"
        ]

        assert count_rows(db_path, "alerts") == 1

        assert count_rows(
            db_path,
            "notifications"
        ) == 1


# WS-25
def test_alert_resolution_event():
    with temporary_database() as db_path:
        configure_alerts(db_path)

        events = []

        # Trigger the alert.
        with mocked_monitoring(make_statistics(150.0)):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        events.clear()

        # Restore normal latency.
        with mocked_monitoring(make_statistics(20.0)):

            monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=events.append
            )

        assert event_types(events) == [
            "ICMP_UPDATE",
            "ALERT_UPDATE",
            "NOTIFICATION_UPDATE"
        ]

        assert events[1]["data"]["alerts"] == [
            {
                "alert_type": "HIGH_LATENCY",
                "event": "RESOLVE"
            }
        ]

        assert events[2]["data"]["new_notifications"] == 1

        assert count_rows(
            db_path,
            "notifications"
        ) == 2

        connection = get_connection(db_path)

        try:
            active_alerts = connection.execute(
                """
                SELECT COUNT(*)
                FROM alerts
                WHERE resolved_at IS NULL;
                """
            ).fetchone()[0]

            assert active_alerts == 0

        finally:
            connection.close()


# WS-26
def test_invalid_hostname_no_events():
    with temporary_database() as db_path:
        callback = Mock()

        with patch(
            "netwatch.persistence.resolve_hostname",
            return_value=[]
        ):
            result = monitor_and_save(
                db_path,
                "invalid-host",
                event_callback=callback
            )

        assert result is None

        callback.assert_not_called()

        assert count_rows(db_path, "hosts") == 0


# WS-27
def test_rollback_prevents_events():
    with temporary_database() as db_path:
        callback = Mock()

        with (
            mocked_monitoring(make_statistics()),
            patch(
                "netwatch.persistence.process_alerts",
                side_effect=RuntimeError(
                    "Simulated database failure"
                )
            )
        ):
            try:
                monitor_and_save(
                    db_path,
                    HOSTNAME,
                    event_callback=callback
                )

            except RuntimeError as error:
                assert str(error) == (
                    "Simulated database failure"
                )

            else:
                raise AssertionError(
                    "Expected RuntimeError"
                )

        callback.assert_not_called()

        for table in (
            "hosts",
            "icmp_statistics",
            "alerts",
            "alert_states",
            "notifications"
        ):
            assert count_rows(db_path, table) == 0


# WS-28
def test_callback_failure_isolation():
    with temporary_database() as db_path:
        configure_alerts(db_path)

        received_events = []

        stats = make_statistics(150.0)

        def callback(message):
            received_events.append(
                message["event"]
            )

            if message["event"] == "ICMP_UPDATE":
                raise RuntimeError(
                    "Simulated callback failure"
                )

        with (
            mocked_monitoring(stats),
            patch(
                "netwatch.persistence.logger.exception"
            ) as logger_exception
        ):
            result = monitor_and_save(
                db_path,
                HOSTNAME,
                event_callback=callback
            )

        assert result == stats

        assert received_events == [
            "ICMP_UPDATE",
            "ALERT_UPDATE",
            "NOTIFICATION_UPDATE"
        ]

        logger_exception.assert_called_once()

        assert count_rows(
            db_path,
            "icmp_statistics"
        ) == 1

        assert count_rows(db_path, "alerts") == 1

        assert count_rows(
            db_path,
            "notifications"
        ) == 1


# ============================================================
# WEBSOCKET ENDPOINT TESTS
# ============================================================

# WS-29
def test_websocket_lifespan():
    with TestClient(app):

        assert isinstance(
            app.state.connection_manager,
            ConnectionManager
        )

        assert isinstance(
            app.state.event_dispatcher,
            EventDispatcher
        )

        assert (
            app.state.event_dispatcher.manager
            is app.state.connection_manager
        )

        assert app.state.event_dispatcher.loop.is_running()


# WS-30
def test_websocket_connection():
    with TestClient(app) as client:

        with client.websocket_connect("/ws"):

            manager = app.state.connection_manager

            assert len(manager.active_connections) == 1


# WS-31
def test_websocket_multiple_clients():
    with TestClient(app) as client:

        manager = app.state.connection_manager

        with client.websocket_connect("/ws"):

            assert len(manager.active_connections) == 1

            with client.websocket_connect("/ws"):

                assert len(
                    manager.active_connections
                ) == 2

            assert len(
                manager.active_connections
            ) == 1

        assert manager.active_connections == []


# ============================================================
# REST API INTEGRATION TESTS
# ============================================================

# WS-32
def test_rest_monitoring_dispatch():
    with temporary_database() as db_path:
        stats = make_statistics()

        with TestClient(app) as client:

            with (
                mocked_monitoring(stats),
                patch(
                    "api.routers.monitoring.get_db_path",
                    return_value=db_path
                ),
                patch.object(
                    app.state.event_dispatcher,
                    "dispatch"
                ) as dispatch
            ):
                response = client.post(
                    "/monitoring/icmp",
                    json={
                        "hostname": HOSTNAME
                    }
                )

            assert response.status_code == 200
            assert response.json() == stats

            dispatch.assert_called_once()

            message = dispatch.call_args.args[0]

            assert message["event"] == "ICMP_UPDATE"

            assert message["data"]["statistics"] == stats

            assert message["data"]["hostname"] == HOSTNAME


# WS-33
def test_rest_invalid_hostname_no_dispatch():
    with temporary_database() as db_path:

        with TestClient(app) as client:

            with (
                patch(
                    "api.routers.monitoring.get_db_path",
                    return_value=db_path
                ),
                patch(
                    "netwatch.persistence.resolve_hostname",
                    return_value=[]
                ),
                patch.object(
                    app.state.event_dispatcher,
                    "dispatch"
                ) as dispatch
            ):
                response = client.post(
                    "/monitoring/icmp",
                    json={
                        "hostname": "invalid-host"
                    }
                )

            assert response.status_code == 422

            dispatch.assert_not_called()


# ============================================================
# SCHEDULER INTEGRATION TESTS
# ============================================================

# WS-34
def test_scheduler_callback_execution():
    with temporary_database() as db_path:
        scheduler = create_scheduler()

        received = Event()
        events = []

        def callback(message):
            events.append(message)
            received.set()

        with mocked_monitoring(make_statistics()):

            scheduler.start(paused=True)

            try:
                add_monitoring_job(
                    scheduler,
                    db_path,
                    HOSTNAME,
                    interval=1,
                    event_callback=callback
                )

                job = scheduler.get_job(
                    f"monitoring_{HOSTNAME}"
                )

                assert job is not None

                assert job.args[0] == db_path
                assert job.args[1] == HOSTNAME
                assert job.args[2] is callback

                scheduler.resume()

                assert received.wait(timeout=5), (
                    "Scheduler did not dispatch an event"
                )

            finally:
                scheduler.shutdown(wait=True)

        assert events

        assert events[0]["event"] == "ICMP_UPDATE"

        assert events[0]["data"]["hostname"] == HOSTNAME

        assert count_rows(
            db_path,
            "icmp_statistics"
        ) >= 1


# WS-35
def test_scheduler_api_dispatcher_registration():
    with temporary_database() as db_path:

        with TestClient(app) as client:

            with patch(
                "api.routers.scheduler.get_db_path",
                return_value=db_path
            ):
                response = client.post(
                    "/scheduler/jobs",
                    json={
                        "hostname": HOSTNAME,
                        "interval": 3600
                    }
                )

            assert response.status_code == 200

            job = app.state.scheduler.get_job(
                f"monitoring_{HOSTNAME}"
            )

            assert job is not None

            assert job.args[0] == db_path
            assert job.args[1] == HOSTNAME

            assert (
                job.args[2]
                == app.state.event_dispatcher.dispatch
            )

            response = client.delete(
                f"/scheduler/jobs/{HOSTNAME}"
            )

            assert response.status_code == 200

            assert app.state.scheduler.get_job(
                f"monitoring_{HOSTNAME}"
            ) is None


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (
        test_manager_initialization,
        "Connection Manager Initialization"
    ),
    (
        test_manager_connect,
        "Client Connection"
    ),
    (
        test_manager_multiple_connections,
        "Multiple Connections"
    ),
    (
        test_manager_failed_connection,
        "Failed Connection Handling"
    ),
    (
        test_manager_disconnect,
        "Client Disconnection"
    ),
    (
        test_manager_unknown_disconnect,
        "Unknown Client Disconnection"
    ),
    (
        test_personal_message,
        "Personal Message"
    ),
    (
        test_personal_message_unknown_client,
        "Unknown Client Message"
    ),
    (
        test_broadcast_multiple_clients,
        "Broadcast Multiple Clients"
    ),
    (
        test_broadcast_disconnected_clients,
        "Broadcast Disconnection Handling"
    ),
    (
        test_dispatcher_initialization,
        "Event Dispatcher Initialization"
    ),
    (
        test_dispatcher_scheduling,
        "Coroutine Scheduling"
    ),
    (
        test_dispatcher_callback_registration,
        "Future Callback Registration"
    ),
    (
        test_dispatcher_successful_future,
        "Successful Future"
    ),
    (
        test_dispatcher_failed_future,
        "Failed Future"
    ),
    (
        test_dispatcher_cancelled_future,
        "Cancelled Future"
    ),
    (
        test_dispatcher_closed_loop,
        "Closed Event Loop Handling"
    ),
    (
        test_dispatcher_thread_safe_broadcast,
        "Thread-Safe Broadcast"
    ),
    (
        test_monitoring_without_callback,
        "Monitoring Backward Compatibility"
    ),
    (
        test_icmp_event_structure,
        "ICMP Event Structure"
    ),
    (
        test_event_after_database_commit,
        "Post-Commit Event Dispatch"
    ),
    (
        test_alert_trigger_event,
        "Alert Trigger Event"
    ),
    (
        test_notification_event_structure,
        "Notification Event Structure"
    ),
    (
        test_no_duplicate_alert_events,
        "Alert Event Deduplication"
    ),
    (
        test_alert_resolution_event,
        "Alert Resolution Event"
    ),
    (
        test_invalid_hostname_no_events,
        "Invalid Hostname Event Prevention"
    ),
    (
        test_rollback_prevents_events,
        "Rollback Event Prevention"
    ),
    (
        test_callback_failure_isolation,
        "Callback Failure Isolation"
    ),
    (
        test_websocket_lifespan,
        "WebSocket Lifespan Integration"
    ),
    (
        test_websocket_connection,
        "WebSocket Endpoint Connection"
    ),
    (
        test_websocket_multiple_clients,
        "WebSocket Multiple Clients"
    ),
    (
        test_rest_monitoring_dispatch,
        "REST Monitoring Event Integration"
    ),
    (
        test_rest_invalid_hostname_no_dispatch,
        "REST Invalid Hostname"
    ),
    (
        test_scheduler_callback_execution,
        "Scheduled Event Execution"
    ),
    (
        test_scheduler_api_dispatcher_registration,
        "Scheduler API Dispatcher Registration"
    )
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    passed = 0

    print("\n" + "=" * 70)
    print("NETWATCH — WEBSOCKET TEST SUITE")
    print("=" * 70 + "\n")

    for index, (test, name) in enumerate(TESTS, 1):

        try:
            test()

            passed += 1

            print(
                f"Test WS-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:

            print(
                f"Test WS-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            # Preserve the full traceback.
            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} WEBSOCKET TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()
