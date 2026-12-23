import asyncio
from concurrent.futures import Future
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import AsyncMock, MagicMock, Mock, patch

from apscheduler.events import EVENT_JOB_EXECUTED
from fastapi import WebSocketDisconnect
from fastapi.testclient import TestClient

from api.app import app
from api.event_dispatcher import EventDispatcher
from api.websocket_manager import ConnectionManager
from netwatch.database import (
    get_connection,
    get_saved_monitoring_jobs,
    initialize_database,
)
from netwatch.persistence import monitor_and_save
from netwatch.scheduler import add_monitoring_job, create_scheduler

SCHEMA = str(Path(__file__).resolve().parent.parent / "data" / "schema.sql")
HOSTNAME = "localhost"
IP_ADDRESS = "127.0.0.1"
JOB_ID = f"monitoring_{IP_ADDRESS}"
TIMESTAMP = "2026-12-11T10:00:00.000Z"
MESSAGE = {"event": "TEST_EVENT", "data": {"value": 42}}


# ==================== HELPERS ====================


def make_websocket():
    websocket = MagicMock()
    websocket.accept = AsyncMock()
    websocket.send_json = AsyncMock()
    websocket.receive_text = AsyncMock()
    websocket.close = AsyncMock()
    return websocket


def make_statistics(latency=50.0):
    return dict(
        packets_sent=4,
        packets_received=4,
        packets_lost=0,
        packet_loss=0.0,
        rtt_min=latency,
        rtt_max=latency,
        rtt_avg=latency,
    )


@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)
        yield db_path


@contextmanager
def websocket_client(db_path):
    with (
        patch("api.app.get_db_path", return_value=db_path),
        patch("api.dependencies.get_db_path", return_value=db_path),
        patch("api.routers.monitoring.get_db_path", return_value=db_path),
        patch("api.routers.scheduler.get_db_path", return_value=db_path),
        patch("api.routers.hosts.get_db_path", return_value=db_path),
        patch("netwatch.scheduler.resolve_hostname", return_value=[IP_ADDRESS]),
    ):
        with TestClient(app) as client:
            yield client


@contextmanager
def mocked_monitoring(statistics):
    with (
        patch("netwatch.persistence.resolve_hostname", return_value=[IP_ADDRESS]),
        patch("netwatch.persistence.measure_statistics", return_value=statistics),
        patch("netwatch.persistence.get_utc_timestamp", return_value=TIMESTAMP),
        patch("netwatch.scheduler.resolve_hostname", return_value=[IP_ADDRESS]),
    ):
        yield


def configure_alerts(
    db_path, latency_threshold=100.0, failure_threshold=1, recovery_threshold=1
):
    with closing(get_connection(db_path)) as connection:
        connection.execute(
            """UPDATE alert_config SET latency_threshold = ?,
            failure_threshold = ?, recovery_threshold = ? WHERE id = 1""",
            (latency_threshold, failure_threshold, recovery_threshold),
        ).close()
        connection.commit()


def count_rows(db_path, table):
    assert table in {
        "hosts",
        "icmp_statistics",
        "alerts",
        "alert_states",
        "notifications",
        "monitoring_jobs",
    }
    with closing(get_connection(db_path)) as connection:
        return connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def event_types(events):
    return [event["event"] for event in events]


def fake_schedule(coroutine, loop):
    coroutine.close()
    future = Future()
    future.set_result(None)
    return future


def saved_jobs(db_path):
    with closing(get_connection(db_path)) as connection:
        return get_saved_monitoring_jobs(connection)


# ==================== CONNECTION MANAGER ====================


def test_manager_initialization():
    assert ConnectionManager().active_connections == []


def test_manager_connect():
    async def scenario():
        manager, websocket = ConnectionManager(), make_websocket()
        await manager.connect(websocket)
        websocket.accept.assert_awaited_once()
        assert manager.active_connections == [websocket]

    asyncio.run(scenario())


def test_manager_multiple_connections():
    async def scenario():
        manager = ConnectionManager()
        websockets = [make_websocket() for _ in range(3)]
        for websocket in websockets:
            await manager.connect(websocket)
        assert len(manager.active_connections) == 3
        assert manager.active_connections == websockets

    asyncio.run(scenario())


def test_manager_failed_connection():
    async def scenario():
        manager, websocket = ConnectionManager(), make_websocket()
        websocket.accept.side_effect = RuntimeError("Connection failed")
        try:
            await manager.connect(websocket)
        except RuntimeError as error:
            assert str(error) == "Connection failed"
        else:
            raise AssertionError("Expected RuntimeError")
        assert manager.active_connections == []

    asyncio.run(scenario())


def test_manager_disconnect():
    async def scenario():
        manager, websocket = ConnectionManager(), make_websocket()
        await manager.connect(websocket)
        manager.disconnect(websocket)
        assert manager.active_connections == []
        websocket.close.assert_not_awaited()

    asyncio.run(scenario())


def test_manager_unknown_disconnect():
    manager, websocket = ConnectionManager(), make_websocket()
    manager.disconnect(websocket)
    manager.disconnect(websocket)
    assert manager.active_connections == []


def test_personal_message():
    async def scenario():
        manager = ConnectionManager()
        first, second = make_websocket(), make_websocket()
        await manager.connect(first)
        await manager.connect(second)
        await manager.send_personal_message(MESSAGE, first)
        first.send_json.assert_awaited_once_with(MESSAGE)
        second.send_json.assert_not_awaited()

    asyncio.run(scenario())


def test_personal_message_unknown_client():
    async def scenario():
        manager, websocket = ConnectionManager(), make_websocket()
        await manager.send_personal_message(MESSAGE, websocket)
        websocket.send_json.assert_not_awaited()

    asyncio.run(scenario())


def test_broadcast_multiple_clients():
    async def scenario():
        manager = ConnectionManager()
        websockets = [make_websocket() for _ in range(3)]
        for websocket in websockets:
            await manager.connect(websocket)
        await manager.broadcast(MESSAGE)
        for websocket in websockets:
            websocket.send_json.assert_awaited_once_with(MESSAGE)
        assert len(manager.active_connections) == 3

    asyncio.run(scenario())


def test_broadcast_disconnected_clients():
    async def scenario():
        manager = ConnectionManager()
        first, second, third, fourth = [make_websocket() for _ in range(4)]
        second.send_json.side_effect = WebSocketDisconnect(code=1006)
        third.send_json.side_effect = OSError("Connection lost")
        for websocket in (first, second, third, fourth):
            await manager.connect(websocket)
        await manager.broadcast(MESSAGE)
        assert manager.active_connections == [first, fourth]
        first.send_json.assert_awaited_once_with(MESSAGE)
        fourth.send_json.assert_awaited_once_with(MESSAGE)

    asyncio.run(scenario())


# ==================== EVENT DISPATCHER ====================


def test_dispatcher_initialization():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    try:
        dispatcher = EventDispatcher(manager, loop)
        assert dispatcher.manager is manager
        assert dispatcher.loop is loop
    finally:
        loop.close()


def test_dispatcher_scheduling():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    try:
        dispatcher = EventDispatcher(manager, loop)
        with patch(
            "api.event_dispatcher.asyncio.run_coroutine_threadsafe",
            side_effect=fake_schedule,
        ) as schedule:
            dispatcher.dispatch(MESSAGE)
            schedule.assert_called_once()
            coroutine, scheduled_loop = schedule.call_args.args
            assert asyncio.iscoroutine(coroutine)
            assert scheduled_loop is loop
    finally:
        loop.close()


def test_dispatcher_callback_registration():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    future = MagicMock(spec=Future)

    def schedule(coroutine, target_loop):
        coroutine.close()
        return future

    try:
        dispatcher = EventDispatcher(manager, loop)
        with patch(
            "api.event_dispatcher.asyncio.run_coroutine_threadsafe",
            side_effect=schedule,
        ):
            dispatcher.dispatch(MESSAGE)
        future.add_done_callback.assert_called_once_with(dispatcher._handle_result)
    finally:
        loop.close()


def test_dispatcher_successful_future():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    try:
        dispatcher = EventDispatcher(manager, loop)
        future = Future()
        future.set_result(None)
        with patch("api.event_dispatcher.logger.error") as logger_error:
            dispatcher._handle_result(future)
            logger_error.assert_not_called()
    finally:
        loop.close()


def test_dispatcher_failed_future():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    try:
        dispatcher = EventDispatcher(manager, loop)
        future = Future()
        future.set_exception(RuntimeError("Broadcast failure"))
        with patch("api.event_dispatcher.logger.error") as logger_error:
            dispatcher._handle_result(future)
            logger_error.assert_called_once()
    finally:
        loop.close()


def test_dispatcher_cancelled_future():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    try:
        dispatcher = EventDispatcher(manager, loop)
        future = Future()
        future.cancel()
        assert future.cancelled()
        with patch("api.event_dispatcher.logger.error") as logger_error:
            dispatcher._handle_result(future)
            logger_error.assert_not_called()
    finally:
        loop.close()


def test_dispatcher_closed_loop():
    manager, loop = ConnectionManager(), asyncio.new_event_loop()
    dispatcher = EventDispatcher(manager, loop)
    loop.close()
    with (
        patch("api.event_dispatcher.logger.warning") as warning,
        patch("api.event_dispatcher.asyncio.run_coroutine_threadsafe") as schedule,
    ):
        dispatcher.dispatch(MESSAGE)
        warning.assert_called_once()
        schedule.assert_not_called()


def test_dispatcher_thread_safe_broadcast():
    async def scenario():
        manager, websocket = ConnectionManager(), make_websocket()
        received = asyncio.Event()

        async def send_message(message):
            assert message == MESSAGE
            received.set()

        websocket.send_json.side_effect = send_message
        await manager.connect(websocket)
        dispatcher = EventDispatcher(manager, asyncio.get_running_loop())
        await asyncio.to_thread(dispatcher.dispatch, MESSAGE)
        await asyncio.wait_for(received.wait(), timeout=5)
        websocket.send_json.assert_awaited_once_with(MESSAGE)

    asyncio.run(scenario())


# ==================== PERSISTENCE EVENTS ====================


def test_monitoring_without_callback():
    with temporary_database() as db_path:
        stats = make_statistics()
        with mocked_monitoring(stats):
            result = monitor_and_save(db_path, HOSTNAME)
        assert result == stats
        assert count_rows(db_path, "icmp_statistics") == 1


def test_icmp_event_structure():
    with temporary_database() as db_path:
        events, stats = [], make_statistics()
        with mocked_monitoring(stats):
            result = monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        assert result == stats
        assert len(events) == 1
        assert events[0] == {
            "event": "ICMP_UPDATE",
            "data": {
                "host_id": 1,
                "hostname": HOSTNAME,
                "ip_address": IP_ADDRESS,
                "timestamp": TIMESTAMP,
                "statistics": stats,
            },
        }


def test_event_after_database_commit():
    with temporary_database() as db_path:
        events, committed_rows = [], []

        def callback(message):
            events.append(message)
            committed_rows.append(count_rows(db_path, "icmp_statistics"))

        with mocked_monitoring(make_statistics()):
            monitor_and_save(db_path, HOSTNAME, event_callback=callback)
        assert event_types(events) == ["ICMP_UPDATE"]
        assert committed_rows == [1]


def test_alert_trigger_event():
    with temporary_database() as db_path:
        configure_alerts(db_path)
        events = []
        with mocked_monitoring(make_statistics(150.0)):
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        assert event_types(events) == [
            "ICMP_UPDATE",
            "ALERT_UPDATE",
            "NOTIFICATION_UPDATE",
        ]
        assert events[1]["data"]["alerts"] == [
            {"alert_type": "HIGH_LATENCY", "event": "TRIGGER"}
        ]
        assert count_rows(db_path, "alerts") == 1
        assert count_rows(db_path, "notifications") == 1


def test_notification_event_structure():
    with temporary_database() as db_path:
        configure_alerts(db_path)
        events = []
        with mocked_monitoring(make_statistics(150.0)):
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        assert events[2] == {
            "event": "NOTIFICATION_UPDATE",
            "data": {"host_id": 1, "timestamp": TIMESTAMP, "new_notifications": 1},
        }


def test_no_duplicate_alert_events():
    with temporary_database() as db_path:
        configure_alerts(db_path)
        events = []
        with mocked_monitoring(make_statistics(150.0)):
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
            events.clear()
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        assert event_types(events) == ["ICMP_UPDATE"]
        assert count_rows(db_path, "alerts") == 1
        assert count_rows(db_path, "notifications") == 1


def test_alert_resolution_event():
    with temporary_database() as db_path:
        configure_alerts(db_path)
        events = []
        with mocked_monitoring(make_statistics(150.0)):
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        events.clear()
        with mocked_monitoring(make_statistics(20.0)):
            monitor_and_save(db_path, HOSTNAME, event_callback=events.append)
        assert event_types(events) == [
            "ICMP_UPDATE",
            "ALERT_UPDATE",
            "NOTIFICATION_UPDATE",
        ]
        assert events[1]["data"]["alerts"] == [
            {"alert_type": "HIGH_LATENCY", "event": "RESOLVE"}
        ]
        assert events[2]["data"]["new_notifications"] == 1
        assert count_rows(db_path, "notifications") == 2
        with closing(get_connection(db_path)) as connection:
            assert (
                connection.execute(
                    "SELECT COUNT(*) FROM alerts WHERE resolved_at IS NULL"
                ).fetchone()[0]
                == 0
            )


def test_invalid_hostname_no_events():
    with temporary_database() as db_path:
        callback = Mock()
        with patch("netwatch.persistence.resolve_hostname", return_value=[]):
            result = monitor_and_save(db_path, "invalid-host", event_callback=callback)
        assert result is None
        callback.assert_not_called()
        assert count_rows(db_path, "hosts") == 0


def test_rollback_prevents_events():
    with temporary_database() as db_path:
        callback = Mock()
        with (
            mocked_monitoring(make_statistics()),
            patch(
                "netwatch.persistence.process_alerts",
                side_effect=RuntimeError("Simulated database failure"),
            ),
        ):
            try:
                monitor_and_save(db_path, HOSTNAME, event_callback=callback)
            except RuntimeError as error:
                assert str(error) == "Simulated database failure"
            else:
                raise AssertionError("Expected RuntimeError")
        callback.assert_not_called()
        for table in (
            "hosts",
            "icmp_statistics",
            "alerts",
            "alert_states",
            "notifications",
        ):
            assert count_rows(db_path, table) == 0


def test_callback_failure_isolation():
    with temporary_database() as db_path:
        configure_alerts(db_path)
        received_events, stats = [], make_statistics(150.0)

        def callback(message):
            received_events.append(message["event"])
            if message["event"] == "ICMP_UPDATE":
                raise RuntimeError("Simulated callback failure")

        with (
            mocked_monitoring(stats),
            patch("netwatch.persistence.logger.exception") as logger_exception,
        ):
            result = monitor_and_save(db_path, HOSTNAME, event_callback=callback)
        assert result == stats
        assert received_events == ["ICMP_UPDATE", "ALERT_UPDATE", "NOTIFICATION_UPDATE"]
        logger_exception.assert_called_once()
        for table in ("icmp_statistics", "alerts", "notifications"):
            assert count_rows(db_path, table) == 1


# ==================== WEBSOCKET ENDPOINT ====================


def test_websocket_lifespan():
    with temporary_database() as db_path, websocket_client(db_path):
        assert isinstance(app.state.connection_manager, ConnectionManager)
        assert isinstance(app.state.event_dispatcher, EventDispatcher)
        assert app.state.event_dispatcher.manager is app.state.connection_manager
        assert app.state.event_dispatcher.loop.is_running()


def test_websocket_connection():
    with temporary_database() as db_path, websocket_client(db_path) as client:
        with client.websocket_connect("/ws"):
            assert len(app.state.connection_manager.active_connections) == 1


def test_websocket_multiple_clients():
    with temporary_database() as db_path, websocket_client(db_path) as client:
        manager = app.state.connection_manager
        with client.websocket_connect("/ws"):
            assert len(manager.active_connections) == 1
            with client.websocket_connect("/ws"):
                assert len(manager.active_connections) == 2
            assert len(manager.active_connections) == 1
        assert manager.active_connections == []


# ==================== REST INTEGRATION ====================


def test_rest_monitoring_dispatch():
    with temporary_database() as db_path:
        stats = make_statistics()
        with websocket_client(db_path) as client:
            with (
                mocked_monitoring(stats),
                patch.object(app.state.event_dispatcher, "dispatch") as dispatch,
            ):
                response = client.post("/monitoring/icmp", json={"hostname": HOSTNAME})
            assert response.status_code == 200
            assert response.json() == stats
            dispatch.assert_called_once()
            message = dispatch.call_args.args[0]
            assert message["event"] == "ICMP_UPDATE"
            assert message["data"]["statistics"] == stats
            assert message["data"]["hostname"] == HOSTNAME


def test_rest_invalid_hostname_no_dispatch():
    with temporary_database() as db_path, websocket_client(db_path) as client:
        with (
            patch("netwatch.persistence.resolve_hostname", return_value=[]),
            patch.object(app.state.event_dispatcher, "dispatch") as dispatch,
        ):
            response = client.post(
                "/monitoring/icmp", json={"hostname": "invalid-host"}
            )
        assert response.status_code == 422
        dispatch.assert_not_called()


# ==================== SCHEDULER INTEGRATION ====================


def test_scheduler_callback_execution():
    with temporary_database() as db_path:
        scheduler = create_scheduler(db_path)
        received, completed = Event(), Event()
        events = []

        def callback(message):
            events.append(message)
            received.set()

        scheduler.add_listener(lambda event: completed.set(), EVENT_JOB_EXECUTED)
        with mocked_monitoring(make_statistics()):
            scheduler.start(paused=True)
            try:
                job_id = add_monitoring_job(
                    scheduler, db_path, HOSTNAME, interval=3600, event_callback=callback
                )
                assert job_id == JOB_ID
                job = scheduler.get_job(job_id)
                assert job is not None
                assert job.args == (db_path, IP_ADDRESS, callback)
                scheduler.modify_job(
                    job_id, next_run_time=datetime.now(scheduler.timezone)
                )
                scheduler.resume()
                assert received.wait(timeout=5), "Scheduler did not dispatch an event"
                assert completed.wait(timeout=5), "Scheduler did not finish execution"
            finally:
                scheduler.shutdown(wait=True)
        assert events[0]["event"] == "ICMP_UPDATE"
        assert events[0]["data"]["ip_address"] == IP_ADDRESS
        assert count_rows(db_path, "icmp_statistics") == 1
        assert saved_jobs(db_path)[0]["last_run_time"] is not None
        assert saved_jobs(db_path)[0]["hostname"] == HOSTNAME


def create_job(client):
    response = client.post(
        "/scheduler/jobs", json={"hostname": HOSTNAME, "interval": 3600}
    )
    assert response.status_code == 200, response.text
    job = response.json()
    assert job["id"] == JOB_ID
    assert job["ip_address"] == IP_ADDRESS
    assert job["hostname"] == HOSTNAME
    return job


def test_scheduler_api_dispatcher_registration():
    with temporary_database() as db_path, websocket_client(db_path) as client:
        create_job(client)
        job = app.state.scheduler.get_job(JOB_ID)
        assert job is not None
        assert job.args == (db_path, IP_ADDRESS, app.state.event_dispatcher.dispatch)
        response = client.delete(f"/scheduler/jobs/{IP_ADDRESS}")
        assert response.status_code == 200
        assert app.state.scheduler.get_job(JOB_ID) is None
        assert saved_jobs(db_path) == []


def test_restored_scheduler_dispatcher():
    with temporary_database() as db_path:
        with websocket_client(db_path) as client:
            create_job(client)
            previous_dispatcher = app.state.event_dispatcher
        with websocket_client(db_path) as client:
            assert app.state.event_dispatcher is not previous_dispatcher
            job = app.state.scheduler.get_job(JOB_ID)
            assert job is not None
            assert job.args == (
                db_path,
                IP_ADDRESS,
                app.state.event_dispatcher.dispatch,
            )
            assert client.get("/scheduler/jobs").json()[0]["paused"] is False


def test_paused_scheduler_restoration():
    with temporary_database() as db_path:
        with websocket_client(db_path) as client:
            create_job(client)
            response = client.post(f"/scheduler/jobs/{IP_ADDRESS}/pause")
            assert response.status_code == 200
            assert response.json()["paused"] is True
        with websocket_client(db_path) as client:
            job = app.state.scheduler.get_job(JOB_ID)
            assert job is not None
            assert job.next_run_time is None
            assert job.args[2] == app.state.event_dispatcher.dispatch
            response = client.post(f"/scheduler/jobs/{IP_ADDRESS}/resume")
            assert response.status_code == 200
            assert response.json()["paused"] is False
            assert app.state.scheduler.get_job(JOB_ID).next_run_time is not None


def test_removed_scheduler_not_restored():
    with temporary_database() as db_path:
        with websocket_client(db_path) as client:
            create_job(client)
            assert client.delete(f"/scheduler/jobs/{IP_ADDRESS}").status_code == 200
        with websocket_client(db_path) as client:
            assert app.state.scheduler.get_job(JOB_ID) is None
            assert client.get("/scheduler/jobs").json() == []


def test_restored_scheduler_execution_dispatch():
    with temporary_database() as db_path:
        with websocket_client(db_path) as client:
            create_job(client)
        with mocked_monitoring(make_statistics()), websocket_client(db_path):
            scheduler = app.state.scheduler
            completed = Event()
            scheduler.add_listener(lambda event: completed.set(), EVENT_JOB_EXECUTED)
            # Spy on the broadcast coroutine, while retaining the actual dispatcher path.
            manager = app.state.connection_manager
            broadcast = AsyncMock(wraps=manager.broadcast)
            delivered = Event()

            async def track(message):
                await broadcast(message)
                delivered.set()

            with patch.object(manager, "broadcast", side_effect=track):
                scheduler.modify_job(
                    JOB_ID, next_run_time=datetime.now(scheduler.timezone)
                )
                assert completed.wait(timeout=5), "Restored job did not complete"
                assert delivered.wait(timeout=5), "Restored callback did not broadcast"
                broadcast.assert_awaited_once()
                message = broadcast.call_args.args[0]
                assert message["event"] == "ICMP_UPDATE"
                assert message["data"]["ip_address"] == IP_ADDRESS
            assert saved_jobs(db_path)[0]["last_run_time"] is not None
            assert count_rows(db_path, "icmp_statistics") == 1


TESTS = [
    (test_manager_initialization, "Connection Manager Initialization"),
    (test_manager_connect, "Client Connection"),
    (test_manager_multiple_connections, "Multiple Connections"),
    (test_manager_failed_connection, "Failed Connection Handling"),
    (test_manager_disconnect, "Client Disconnection"),
    (test_manager_unknown_disconnect, "Unknown Client Disconnection"),
    (test_personal_message, "Personal Message"),
    (test_personal_message_unknown_client, "Unknown Client Message"),
    (test_broadcast_multiple_clients, "Broadcast Multiple Clients"),
    (test_broadcast_disconnected_clients, "Broadcast Disconnection Handling"),
    (test_dispatcher_initialization, "Event Dispatcher Initialization"),
    (test_dispatcher_scheduling, "Coroutine Scheduling"),
    (test_dispatcher_callback_registration, "Future Callback Registration"),
    (test_dispatcher_successful_future, "Successful Future"),
    (test_dispatcher_failed_future, "Failed Future"),
    (test_dispatcher_cancelled_future, "Cancelled Future"),
    (test_dispatcher_closed_loop, "Closed Event Loop Handling"),
    (test_dispatcher_thread_safe_broadcast, "Thread-Safe Broadcast"),
    (test_monitoring_without_callback, "Monitoring Backward Compatibility"),
    (test_icmp_event_structure, "ICMP Event Structure"),
    (test_event_after_database_commit, "Post-Commit Event Dispatch"),
    (test_alert_trigger_event, "Alert Trigger Event"),
    (test_notification_event_structure, "Notification Event Structure"),
    (test_no_duplicate_alert_events, "Alert Event Deduplication"),
    (test_alert_resolution_event, "Alert Resolution Event"),
    (test_invalid_hostname_no_events, "Invalid Hostname Event Prevention"),
    (test_rollback_prevents_events, "Rollback Event Prevention"),
    (test_callback_failure_isolation, "Callback Failure Isolation"),
    (test_websocket_lifespan, "WebSocket Lifespan Integration"),
    (test_websocket_connection, "WebSocket Endpoint Connection"),
    (test_websocket_multiple_clients, "WebSocket Multiple Clients"),
    (test_rest_monitoring_dispatch, "REST Monitoring Event Integration"),
    (test_rest_invalid_hostname_no_dispatch, "REST Invalid Hostname"),
    (test_scheduler_callback_execution, "Scheduled Event Execution"),
    (
        test_scheduler_api_dispatcher_registration,
        "Scheduler API Dispatcher Registration",
    ),
    (test_restored_scheduler_dispatcher, "Restored Scheduler Dispatcher Registration"),
    (test_paused_scheduler_restoration, "Paused Scheduler Restoration and Resume"),
    (test_removed_scheduler_not_restored, "Removed Scheduler Not Restored"),
    (test_restored_scheduler_execution_dispatch, "Restored Scheduler Event Dispatch"),
]


def main():
    if not __debug__:
        raise RuntimeError("Run tests without Python optimization (-O)")
    passed = 0
    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(f"Test WS-{index:02d} {name} - PASSED")
        except Exception as error:
            print(f"Test WS-{index:02d} {name} - FAILED: {error!r}")
            raise
    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} WEBSOCKET TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()
