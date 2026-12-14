from contextlib import contextmanager, closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from datetime import datetime

from fastapi.testclient import TestClient

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.base import STATE_STOPPED, STATE_RUNNING
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.events import (
    JobExecutionEvent,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_ERROR
)

from api.app import app

from netwatch.database import (
    initialize_database,
    get_connection,
    get_saved_monitoring_jobs,
    get_host_by_ip
)

from netwatch.scheduler import (
    create_scheduler,
    add_monitoring_job,
    remove_monitoring_job,
    get_monitoring_jobs,
    update_monitoring_job,
    pause_monitoring_job,
    resume_monitoring_job,
    resolve_monitoring_target,
    restore_monitoring_jobs,
    _snapshot_job,
    _restore_job,
    _record_job_execution,
    _monitoring_transaction
)


# ==================== CONSTANTS ====================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

HOST = "192.168.1.10"
SECOND_HOST = "192.168.1.20"

INTERVAL = 60

JOB_ID = f"monitoring_{HOST}"

JOBS_URL = "/scheduler/jobs"

MONITOR_TARGET = "netwatch.scheduler.monitor_and_save"
DNS_TARGET = "netwatch.scheduler.resolve_hostname"


# ==================== TEST HELPERS ====================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)
        yield db_path


@contextmanager
def test_scheduler(db_path):
    scheduler = create_scheduler(db_path)

    try:
        scheduler.start(paused=True)
        yield scheduler
    finally:
        if scheduler.running:
            scheduler.shutdown(wait=True)


@contextmanager
def monitoring_environment():
    with temporary_database() as db_path:
        with patch(MONITOR_TARGET):
            with test_scheduler(db_path) as scheduler:
                yield scheduler, db_path


@contextmanager
def scheduler_client(db_path):
    with (
        patch("api.app.get_db_path", return_value=db_path),
        patch("api.routers.scheduler.get_db_path", return_value=db_path),
        patch("api.routers.hosts.get_db_path", return_value=db_path),
        patch("api.dependencies.get_db_path", return_value=db_path),
        patch(MONITOR_TARGET) as mock_monitor
    ):
        with TestClient(app) as client:
            yield client, mock_monitor


def persisted_jobs(db_path):
    with closing(get_connection(db_path)) as connection:
        return get_saved_monitoring_jobs(connection)


def expect_exception(exception_type, callback):
    try:
        callback()
    except exception_type:
        return

    raise AssertionError(
        f"Expected {exception_type.__name__}"
    )


def check_response(response, expected):
    assert response.status_code == 200
    assert response.json() == expected


def check_validation_error(response, field, location):
    assert response.status_code == 422

    assert any(
        error["loc"][:2] == [location, field]
        for error in response.json()["detail"]
    )


def check_job_response(data, ip_address, interval):
    assert set(data) == {
        "id",
        "host_id",
        "ip_address",
        "hostname",
        "interval",
        "paused",
        "last_run_time",
        "next_run_time"
    }

    assert data["id"] == f"monitoring_{ip_address}"
    assert data["ip_address"] == ip_address
    assert type(data["host_id"]) is int
    assert data["host_id"] > 0
    assert data["interval"] == interval
    assert isinstance(data["paused"], bool)

    if data["paused"]:
        assert data["next_run_time"] is None
    else:
        timestamp = datetime.fromisoformat(
            data["next_run_time"]
        )

        assert timestamp.tzinfo is not None

    if data["last_run_time"] is not None:
        timestamp = datetime.fromisoformat(
            data["last_run_time"]
        )

        assert timestamp.tzinfo is not None


def create_test_job(client, hostname=HOST, interval=60):
    response = client.post(
        JOBS_URL,
        json={
            "hostname": hostname,
            "interval": interval
        }
    )

    assert response.status_code == 200, response.text

    return response.json()


# ==================== SCHEDULER FACTORY ====================

def scheduler01():
    with temporary_database() as db_path:
        scheduler = create_scheduler(db_path)

        assert isinstance(
            scheduler,
            BackgroundScheduler
        )


def scheduler02():
    with temporary_database() as db_path:
        scheduler = create_scheduler(db_path)

        assert str(scheduler.timezone) == "UTC"


def scheduler03():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        job = scheduler.get_job(JOB_ID)

        assert job is not None
        assert job.max_instances == 1
        assert job.coalesce is True
        assert job.misfire_grace_time == 30


# ==================== ADD MONITORING JOB ====================

def scheduler04():
    with monitoring_environment() as (scheduler, db_path):
        result = add_monitoring_job(
            scheduler,
            db_path,
            HOST
        )

        job = scheduler.get_job(JOB_ID)

        assert result == JOB_ID
        assert job is not None
        assert job.id == JOB_ID
        assert job.args == (
            db_path,
            HOST,
            None
        )


def scheduler05():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        job = scheduler.get_job(JOB_ID)

        assert isinstance(job.trigger, IntervalTrigger)
        assert job.trigger.interval.total_seconds() == 60


def scheduler06():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(
            scheduler,
            db_path,
            HOST,
            interval=120
        )

        job = scheduler.get_job(JOB_ID)

        assert job.trigger.interval.total_seconds() == 120


def scheduler07():
    with monitoring_environment() as (scheduler, db_path):
        for interval in (0, -1, 9, 86401):
            expect_exception(
                ValueError,
                lambda: add_monitoring_job(
                    scheduler, db_path, HOST, interval
                )
            )

        assert scheduler.get_jobs() == []
        assert persisted_jobs(db_path) == []


def scheduler08():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(
            scheduler, db_path, HOST, 60
        )

        add_monitoring_job(
            scheduler, db_path, HOST, 120
        )

        jobs = scheduler.get_jobs()

        assert len(jobs) == 1
        assert jobs[0].id == JOB_ID

        assert (
            jobs[0].trigger.interval.total_seconds() == 120
        )

        assert len(persisted_jobs(db_path)) == 1


# ==================== REMOVE MONITORING JOB ====================

def scheduler09():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        assert remove_monitoring_job(
            scheduler, db_path, HOST
        ) is True

        assert scheduler.get_job(JOB_ID) is None


def scheduler10():
    with monitoring_environment() as (scheduler, db_path):
        assert remove_monitoring_job(
            scheduler, db_path, HOST
        ) is False


def scheduler11():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        add_monitoring_job(
            scheduler, db_path, SECOND_HOST
        )

        assert remove_monitoring_job(
            scheduler, db_path, HOST
        ) is True

        assert scheduler.get_job(JOB_ID) is None

        assert scheduler.get_job(
            f"monitoring_{SECOND_HOST}"
        ) is not None

        assert len(scheduler.get_jobs()) == 1


# ==================== GET MONITORING JOBS ====================

def scheduler12():
    with monitoring_environment() as (scheduler, db_path):
        assert get_monitoring_jobs(
            scheduler, db_path
        ) == []


def scheduler13():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        jobs = get_monitoring_jobs(
            scheduler, db_path
        )

        assert len(jobs) == 1

        check_job_response(jobs[0], HOST, 60)

        assert jobs[0]["hostname"] is None
        assert jobs[0]["paused"] is False
        assert jobs[0]["last_run_time"] is None


def scheduler14():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(
            scheduler, db_path, HOST, 60
        )

        add_monitoring_job(
            scheduler, db_path, SECOND_HOST, 120
        )

        jobs = get_monitoring_jobs(
            scheduler, db_path
        )

        assert len(jobs) == 2

        actual = {
            job["ip_address"]: job["interval"]
            for job in jobs
        }

        assert actual == {
            HOST: 60,
            SECOND_HOST: 120
        }


def scheduler15():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        scheduler.add_job(
            func=lambda: None,
            trigger="interval",
            seconds=60,
            id="unrelated_job"
        )

        jobs = get_monitoring_jobs(
            scheduler, db_path
        )

        assert len(jobs) == 1
        assert jobs[0]["id"] == JOB_ID


def scheduler16():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        jobs = get_monitoring_jobs(
            scheduler, db_path
        )

        check_job_response(jobs[0], HOST, INTERVAL)


# ==================== SCHEDULER LIFECYCLE ====================

def scheduler17():
    with temporary_database() as db_path:
        scheduler = create_scheduler(db_path)

        assert scheduler.state == STATE_STOPPED

        try:
            scheduler.start()

            assert scheduler.state == STATE_RUNNING
            assert scheduler.running is True

        finally:
            if scheduler.running:
                scheduler.shutdown(wait=True)

        assert scheduler.state == STATE_STOPPED
        assert scheduler.running is False


def scheduler18():
    with temporary_database() as db_path:
        completed = Event()
        recorded = Event()

        def fake_monitor(
            db_path,
            hostname,
            event_callback=None
        ):
            completed.set()

        with test_scheduler(db_path) as scheduler:
            scheduler.add_listener(
                lambda event: recorded.set(),
                EVENT_JOB_EXECUTED
            )

            with patch(
                MONITOR_TARGET,
                side_effect=fake_monitor
            ) as mock_monitor:

                add_monitoring_job(
                    scheduler,
                    db_path,
                    HOST,
                    60
                )

                scheduler.modify_job(
                    JOB_ID,
                    next_run_time=datetime.now(
                        scheduler.timezone
                    )
                )

                scheduler.resume()

                assert completed.wait(timeout=5)
                assert recorded.wait(timeout=5)

                mock_monitor.assert_called_once_with(
                    db_path,
                    HOST,
                    None
                )

                assert persisted_jobs(
                    db_path
                )[0]["last_run_time"] is not None


# ==================== ORIGINAL API TESTS ====================

def scheduler19():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            check_response(client.get(JOBS_URL), [])
            mock.assert_not_called()


def scheduler20():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            response = client.post(
                JOBS_URL,
                json={"hostname": HOST}
            )

            assert response.status_code == 200

            check_job_response(
                response.json(), HOST, 60
            )

            job = app.state.scheduler.get_job(JOB_ID)

            assert job is not None

            assert job.args == (
                db_path,
                HOST,
                app.state.event_dispatcher.dispatch
            )

            mock.assert_not_called()


def scheduler21():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            data = create_test_job(
                client, HOST, 120
            )

            check_job_response(data, HOST, 120)

            mock.assert_not_called()


def scheduler22():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            create_test_job(client, HOST, 60)

            data = create_test_job(client, HOST, 120)

            check_job_response(data, HOST, 120)

            response = client.get(JOBS_URL)

            assert response.status_code == 200

            jobs = response.json()

            assert len(jobs) == 1

            check_job_response(jobs[0], HOST, 120)

            mock.assert_not_called()


def scheduler23():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            create_test_job(client, HOST, 60)

            create_test_job(client, SECOND_HOST, 120)

            response = client.get(JOBS_URL)

            assert response.status_code == 200

            jobs = response.json()

            assert len(jobs) == 2

            assert {
                job["ip_address"]: job["interval"]
                for job in jobs
            } == {
                HOST: 60,
                SECOND_HOST: 120
            }

            mock.assert_not_called()


def scheduler24():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            create_test_job(client)

            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            check_response(response, {
                "status": "removed",
                "ip_address": HOST
            })

            check_response(client.get(JOBS_URL), [])

            mock.assert_not_called()


def scheduler25():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            assert response.status_code == 404

            assert response.json() == {
                "detail": "Monitoring job not found"
            }

            mock.assert_not_called()


def scheduler26():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            response = client.post(
                JOBS_URL,
                json={}
            )

            check_validation_error(
                response, "hostname", "body"
            )

            check_response(client.get(JOBS_URL), [])

            mock.assert_not_called()


def scheduler27():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            for hostname in (
                "",
                None,
                123,
                "a" * 254
            ):
                response = client.post(
                    JOBS_URL,
                    json={"hostname": hostname}
                )

                check_validation_error(
                    response, "hostname", "body"
                )

            check_response(client.get(JOBS_URL), [])

            mock.assert_not_called()


def scheduler28():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            for interval in (
                0, -1, 9, 86401, 1.5, "hello", None
            ):
                response = client.post(
                    JOBS_URL,
                    json={
                        "hostname": HOST,
                        "interval": interval
                    }
                )

                check_validation_error(
                    response, "interval", "body"
                )

            check_response(client.get(JOBS_URL), [])

            mock.assert_not_called()


def scheduler29():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            for interval in (10, 86400):
                data = create_test_job(
                    client, HOST, interval
                )

                check_job_response(
                    data, HOST, interval
                )

            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            assert response.status_code == 200

            mock.assert_not_called()


def scheduler30():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, mock):
            scheduler = app.state.scheduler

            assert scheduler.running is True
            assert scheduler.state == STATE_RUNNING

            create_test_job(client)

            check_response(client.get("/health"), {
                "status": "ok",
                "service": "NetWatch"
            })

        assert scheduler.running is False
        assert scheduler.state == STATE_STOPPED


# ==================== STEP 14.25 — TARGET RESOLUTION ====================

def scheduler31():
    with patch(DNS_TARGET) as resolver:
        assert resolve_monitoring_target(HOST) == HOST

        resolver.assert_not_called()


def scheduler32():
    with patch(DNS_TARGET, return_value=[HOST]):
        assert resolve_monitoring_target(
            "desktop-pc"
        ) == HOST


def scheduler33():
    with patch(
        DNS_TARGET,
        return_value=[
            "192.168.1.100",
            "192.168.1.20",
            "192.168.1.5"
        ]
    ):
        assert resolve_monitoring_target(
            "desktop-pc"
        ) == "192.168.1.5"


def scheduler34():
    with monitoring_environment() as (scheduler, db_path):
        with patch(DNS_TARGET, return_value=[]):
            assert resolve_monitoring_target(
                "invalid.local"
            ) is None

            expect_exception(
                ValueError,
                lambda: add_monitoring_job(
                    scheduler,
                    db_path,
                    "invalid.local"
                )
            )

        assert scheduler.get_jobs() == []
        assert persisted_jobs(db_path) == []


def scheduler35():
    with monitoring_environment() as (scheduler, db_path):
        first_id = add_monitoring_job(
            scheduler, db_path, HOST
        )

        with patch(DNS_TARGET, return_value=[HOST]):
            second_id = add_monitoring_job(
                scheduler,
                db_path,
                "desktop-pc",
                120
            )

        assert first_id == second_id == JOB_ID

        assert len(scheduler.get_jobs()) == 1

        jobs = persisted_jobs(db_path)

        assert len(jobs) == 1
        assert jobs[0]["interval"] == 120


# ==================== MONITORING JOB MANAGEMENT ====================

def scheduler36():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        assert update_monitoring_job(
            scheduler, db_path, HOST, 120
        ) is True

        assert persisted_jobs(
            db_path
        )[0]["interval"] == 120

        assert scheduler.get_job(
            JOB_ID
        ).trigger.interval.total_seconds() == 120


def scheduler37():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        for interval in (0, -1, 9, 86401):
            expect_exception(
                ValueError,
                lambda: update_monitoring_job(
                    scheduler, db_path, HOST, interval
                )
            )

        assert persisted_jobs(
            db_path
        )[0]["interval"] == 60

        assert scheduler.get_job(
            JOB_ID
        ).trigger.interval.total_seconds() == 60


def scheduler38():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        assert pause_monitoring_job(
            scheduler, db_path, HOST
        ) is True

        assert scheduler.get_job(
            JOB_ID
        ).next_run_time is None

        assert persisted_jobs(
            db_path
        )[0]["paused"] is True


def scheduler39():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        pause_monitoring_job(
            scheduler, db_path, HOST
        )

        assert resume_monitoring_job(
            scheduler, db_path, HOST
        ) is True

        assert scheduler.get_job(
            JOB_ID
        ).next_run_time is not None

        assert persisted_jobs(
            db_path
        )[0]["paused"] is False


def scheduler40():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        pause_monitoring_job(
            scheduler, db_path, HOST
        )

        update_monitoring_job(
            scheduler, db_path, HOST, 120
        )

        job = scheduler.get_job(JOB_ID)

        assert job.next_run_time is None
        assert job.trigger.interval.total_seconds() == 120

        saved = persisted_jobs(db_path)[0]

        assert saved["paused"] is True
        assert saved["interval"] == 120


def scheduler41():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        pause_monitoring_job(
            scheduler, db_path, HOST
        )

        add_monitoring_job(
            scheduler, db_path, HOST, 180
        )

        assert len(scheduler.get_jobs()) == 1

        assert scheduler.get_job(
            JOB_ID
        ).next_run_time is None

        saved = persisted_jobs(db_path)[0]

        assert saved["interval"] == 180
        assert saved["paused"] is True


def scheduler42():
    with monitoring_environment() as (scheduler, db_path):
        assert update_monitoring_job(
            scheduler, db_path, HOST, 120
        ) is False

        assert pause_monitoring_job(
            scheduler, db_path, HOST
        ) is False

        assert resume_monitoring_job(
            scheduler, db_path, HOST
        ) is False

        assert remove_monitoring_job(
            scheduler, db_path, HOST
        ) is False


def scheduler43():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        assert remove_monitoring_job(
            scheduler, db_path, HOST
        ) is True

        assert scheduler.get_job(JOB_ID) is None
        assert persisted_jobs(db_path) == []

        with closing(get_connection(db_path)) as connection:
            assert get_host_by_ip(
                connection, HOST
            ) is not None


# ==================== RESTORATION ====================

def scheduler44():
    with temporary_database() as db_path:
        with patch(MONITOR_TARGET):
            with test_scheduler(db_path) as scheduler:
                add_monitoring_job(
                    scheduler, db_path, HOST, 120
                )

                add_monitoring_job(
                    scheduler, db_path, SECOND_HOST, 180
                )

                pause_monitoring_job(
                    scheduler, db_path, SECOND_HOST
                )

            with test_scheduler(db_path) as scheduler:
                restore_monitoring_jobs(
                    scheduler, db_path
                )

                assert len(scheduler.get_jobs()) == 2

                jobs = {
                    job["ip_address"]: job
                    for job in get_monitoring_jobs(
                        scheduler, db_path
                    )
                }

                assert jobs[HOST]["interval"] == 120
                assert jobs[HOST]["paused"] is False

                assert jobs[SECOND_HOST]["interval"] == 180
                assert jobs[SECOND_HOST]["paused"] is True
                assert jobs[SECOND_HOST]["next_run_time"] is None


# ==================== SNAPSHOT AND COMPENSATION ====================

def scheduler45():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        pause_monitoring_job(
            scheduler, db_path, HOST
        )

        snapshot = _snapshot_job(
            scheduler, JOB_ID
        )

        scheduler.remove_job(JOB_ID)

        _restore_job(scheduler, JOB_ID, snapshot)

        restored = scheduler.get_job(JOB_ID)

        assert restored is not None
        assert restored.next_run_time is None
        assert restored.trigger.interval.total_seconds() == 60
        assert restored.max_instances == 1
        assert restored.coalesce is True


def scheduler46():
    with monitoring_environment() as (scheduler, db_path):
        snapshot = _snapshot_job(
            scheduler, JOB_ID
        )

        assert snapshot is None

        scheduler.add_job(
            func=lambda: None,
            trigger="interval",
            seconds=60,
            id=JOB_ID
        )

        _restore_job(scheduler, JOB_ID, snapshot)

        assert scheduler.get_job(JOB_ID) is None


def scheduler47():
    with monitoring_environment() as (scheduler, db_path):
        original_add = scheduler.add_job

        def failing_add(*args, **kwargs):
            original_add(*args, **kwargs)
            raise RuntimeError("Simulated scheduler failure")

        with patch.object(
            scheduler,
            "add_job",
            side_effect=failing_add
        ):
            expect_exception(
                RuntimeError,
                lambda: add_monitoring_job(
                    scheduler, db_path, HOST
                )
            )

        assert scheduler.get_job(JOB_ID) is None
        assert persisted_jobs(db_path) == []

        with closing(get_connection(db_path)) as connection:
            assert get_host_by_ip(connection, HOST) is None


def scheduler48():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        original_reschedule = scheduler.reschedule_job

        def failing_reschedule(*args, **kwargs):
            original_reschedule(*args, **kwargs)
            raise RuntimeError("Simulated reschedule failure")

        with patch.object(
            scheduler,
            "reschedule_job",
            side_effect=failing_reschedule
        ):
            expect_exception(
                RuntimeError,
                lambda: update_monitoring_job(
                    scheduler, db_path, HOST, 120
                )
            )

        assert persisted_jobs(
            db_path
        )[0]["interval"] == 60

        assert scheduler.get_job(
            JOB_ID
        ).trigger.interval.total_seconds() == 60


def scheduler49():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        original_remove = scheduler.remove_job

        def failing_remove(*args, **kwargs):
            original_remove(*args, **kwargs)
            raise RuntimeError("Simulated removal failure")

        with patch.object(
            scheduler,
            "remove_job",
            side_effect=failing_remove
        ):
            expect_exception(
                RuntimeError,
                lambda: remove_monitoring_job(
                    scheduler, db_path, HOST
                )
            )

        assert scheduler.get_job(JOB_ID) is not None
        assert len(persisted_jobs(db_path)) == 1


# ==================== EXECUTION EVENTS ====================

def scheduler50():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        event = JobExecutionEvent(
            EVENT_JOB_EXECUTED,
            JOB_ID,
            "default",
            datetime.now(scheduler.timezone)
        )

        _record_job_execution(event, db_path)

        timestamp = persisted_jobs(
            db_path
        )[0]["last_run_time"]

        assert timestamp is not None
        assert datetime.fromisoformat(timestamp).tzinfo is not None


def scheduler51():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        event = JobExecutionEvent(
            EVENT_JOB_ERROR,
            JOB_ID,
            "default",
            datetime.now(scheduler.timezone),
            exception=RuntimeError("Monitoring failed")
        )

        _record_job_execution(event, db_path)

        assert persisted_jobs(
            db_path
        )[0]["last_run_time"] is not None


def scheduler52():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        event = JobExecutionEvent(
            EVENT_JOB_EXECUTED,
            "unrelated_job",
            "default",
            datetime.now(scheduler.timezone)
        )

        _record_job_execution(event, db_path)

        assert persisted_jobs(
            db_path
        )[0]["last_run_time"] is None


# ==================== CONCURRENCY ====================

def scheduler53():
    with monitoring_environment() as (scheduler, db_path):

        def create(interval):
            return add_monitoring_job(
                scheduler, db_path, HOST, interval
            )

        with ThreadPoolExecutor(max_workers=4) as executor:
            results = list(
                executor.map(
                    create,
                    [60, 120, 180, 240]
                )
            )

        assert all(
            result == JOB_ID for result in results
        )

        assert len(scheduler.get_jobs()) == 1
        assert len(persisted_jobs(db_path)) == 1

        assert persisted_jobs(
            db_path
        )[0]["interval"] == (
            scheduler.get_job(
                JOB_ID
            ).trigger.interval.total_seconds()
        )


# ==================== NEW API ENDPOINTS ====================

def scheduler54():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            create_test_job(client)

            response = client.patch(
                f"{JOBS_URL}/{HOST}",
                json={"interval": 120}
            )

            assert response.status_code == 200
            assert response.json()["interval"] == 120

            response = client.post(
                f"{JOBS_URL}/{HOST}/pause"
            )

            assert response.status_code == 200
            assert response.json()["paused"] is True
            assert response.json()["next_run_time"] is None

            response = client.post(
                f"{JOBS_URL}/{HOST}/resume"
            )

            assert response.status_code == 200
            assert response.json()["paused"] is False
            assert response.json()["next_run_time"] is not None


def scheduler55():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            create_test_job(client, HOST, 120)

            response = client.post(
                f"{JOBS_URL}/{HOST}/pause"
            )

            assert response.status_code == 200

        with scheduler_client(db_path) as (client, _):
            response = client.get(JOBS_URL)

            assert response.status_code == 200

            jobs = response.json()

            assert len(jobs) == 1
            assert jobs[0]["ip_address"] == HOST
            assert jobs[0]["interval"] == 120
            assert jobs[0]["paused"] is True
            assert jobs[0]["next_run_time"] is None


# ==================== ADDITIONAL REGRESSION TESTS ====================

def scheduler56():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            with patch(DNS_TARGET, return_value=[]):
                response = client.post(
                    JOBS_URL,
                    json={"hostname": "invalid.local"}
                )

                assert response.status_code == 400

            check_response(client.get(JOBS_URL), [])


def scheduler57():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            create_test_job(client, HOST, 60)

            with patch(DNS_TARGET, return_value=[HOST]):
                result = create_test_job(
                    client, "desktop-pc", 120
                )

            assert result["id"] == JOB_ID
            assert result["ip_address"] == HOST

            jobs = client.get(JOBS_URL).json()

            assert len(jobs) == 1
            assert jobs[0]["interval"] == 120


def scheduler58():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            create_test_job(client)

            for interval in (0, 9, 86401, None, "invalid"):
                response = client.patch(
                    f"{JOBS_URL}/{HOST}",
                    json={"interval": interval}
                )

                check_validation_error(
                    response, "interval", "body"
                )

            assert client.get(
                JOBS_URL
            ).json()[0]["interval"] == 60


def scheduler59():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            responses = [
                client.patch(
                    f"{JOBS_URL}/{HOST}",
                    json={"interval": 120}
                ),
                client.post(f"{JOBS_URL}/{HOST}/pause"),
                client.post(f"{JOBS_URL}/{HOST}/resume")
            ]

            for response in responses:
                assert response.status_code == 404


def scheduler60():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            invalid_ip = "999.999.999.999"

            responses = [
                client.delete(
                    f"{JOBS_URL}/{invalid_ip}"
                ),
                client.patch(
                    f"{JOBS_URL}/{invalid_ip}",
                    json={"interval": 120}
                ),
                client.post(
                    f"{JOBS_URL}/{invalid_ip}/pause"
                ),
                client.post(
                    f"{JOBS_URL}/{invalid_ip}/resume"
                )
            ]

            for response in responses:
                check_validation_error(
                    response,
                    "ip_address",
                    "path"
                )


def scheduler61():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        event = JobExecutionEvent(
            EVENT_JOB_EXECUTED,
            JOB_ID,
            "default",
            datetime.now(scheduler.timezone)
        )

        remove_monitoring_job(
            scheduler, db_path, HOST
        )

        _record_job_execution(event, db_path)

        assert persisted_jobs(db_path) == []


def scheduler62():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        scheduler.remove_job(JOB_ID)

        expect_exception(
            RuntimeError,
            lambda: get_monitoring_jobs(
                scheduler, db_path
            )
        )


def scheduler63():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        original_pause = scheduler.pause_job

        def failing_pause(*args, **kwargs):
            original_pause(*args, **kwargs)
            raise RuntimeError("Simulated pause failure")

        with patch.object(
            scheduler,
            "pause_job",
            side_effect=failing_pause
        ):
            expect_exception(
                RuntimeError,
                lambda: pause_monitoring_job(
                    scheduler, db_path, HOST
                )
            )

        assert persisted_jobs(
            db_path
        )[0]["paused"] is False

        assert scheduler.get_job(
            JOB_ID
        ).next_run_time is not None


def scheduler64():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        pause_monitoring_job(
            scheduler, db_path, HOST
        )

        original_resume = scheduler.resume_job

        def failing_resume(*args, **kwargs):
            original_resume(*args, **kwargs)
            raise RuntimeError("Simulated resume failure")

        with patch.object(
            scheduler,
            "resume_job",
            side_effect=failing_resume
        ):
            expect_exception(
                RuntimeError,
                lambda: resume_monitoring_job(
                    scheduler, db_path, HOST
                )
            )

        assert persisted_jobs(
            db_path
        )[0]["paused"] is True

        assert scheduler.get_job(
            JOB_ID
        ).next_run_time is None


def scheduler65():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        original_connection = get_connection(db_path)

        class FailingCommitConnection:

            def __getattr__(self, name):
                return getattr(
                    original_connection,
                    name
                )

            def commit(self):
                raise RuntimeError("Simulated commit failure")

        with patch(
            "netwatch.scheduler.get_connection",
            return_value=FailingCommitConnection()
        ):
            expect_exception(
                RuntimeError,
                lambda: update_monitoring_job(
                    scheduler,
                    db_path,
                    HOST,
                    120
                )
            )

        assert persisted_jobs(
            db_path
        )[0]["interval"] == 60

        assert scheduler.get_job(
            JOB_ID
        ).trigger.interval.total_seconds() == 60


def scheduler66():
    with monitoring_environment() as (scheduler, db_path):
        add_monitoring_job(scheduler, db_path, HOST)

        before = persisted_jobs(db_path)

        restore_monitoring_jobs(scheduler, db_path)
        restore_monitoring_jobs(scheduler, db_path)

        assert len(scheduler.get_jobs()) == 1

        assert persisted_jobs(db_path) == before


def scheduler67():
    with temporary_database() as db_path:
        recorded = Event()

        def failing_monitor(*args, **kwargs):
            raise RuntimeError("Simulated monitor failure")

        with test_scheduler(db_path) as scheduler:
            scheduler.add_listener(
                lambda event: recorded.set(),
                EVENT_JOB_ERROR
            )

            with patch(
                MONITOR_TARGET,
                side_effect=failing_monitor
            ):
                add_monitoring_job(
                    scheduler, db_path, HOST
                )

                scheduler.modify_job(
                    JOB_ID,
                    next_run_time=datetime.now(
                        scheduler.timezone
                    )
                )

                scheduler.resume()

                assert recorded.wait(timeout=5)

                assert persisted_jobs(
                    db_path
                )[0]["last_run_time"] is not None


def scheduler68():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (client, _):
            create_test_job(client, HOST, 120)

        with scheduler_client(db_path) as (client, _):
            job = app.state.scheduler.get_job(JOB_ID)

            assert job is not None

            assert job.args == (
                db_path,
                HOST,
                app.state.event_dispatcher.dispatch
            )

            data = client.get(JOBS_URL).json()[0]

            assert data["paused"] is False
            assert data["interval"] == 120

            check_job_response(data, HOST, 120)


# ==================== TEST REGISTRY ====================

TESTS = [
    (scheduler01, "Scheduler Factory Instance"),
    (scheduler02, "Scheduler UTC Timezone"),
    (scheduler03, "Scheduler Default Job Configuration"),
    (scheduler04, "Add Monitoring Job"),
    (scheduler05, "Default Monitoring Interval"),
    (scheduler06, "Custom Monitoring Interval"),
    (scheduler07, "Invalid Monitoring Interval"),
    (scheduler08, "Replace Existing Monitoring Job"),
    (scheduler09, "Remove Existing Monitoring Job"),
    (scheduler10, "Remove Unknown Monitoring Job"),
    (scheduler11, "Remove Job Isolation"),
    (scheduler12, "Empty Monitoring Job List"),
    (scheduler13, "Monitoring Job Response"),
    (scheduler14, "Multiple Monitoring Jobs"),
    (scheduler15, "Monitoring Job Filtering"),
    (scheduler16, "Next Run Time Serialization"),
    (scheduler17, "Scheduler Startup and Shutdown"),
    (scheduler18, "Automatic Monitoring Execution"),
    (scheduler19, "API Empty Monitoring Job List"),
    (scheduler20, "API Default Monitoring Job"),
    (scheduler21, "API Custom Monitoring Interval"),
    (scheduler22, "API Monitoring Job Replacement"),
    (scheduler23, "API Multiple Monitoring Jobs"),
    (scheduler24, "API Remove Monitoring Job"),
    (scheduler25, "API Monitoring Job Not Found"),
    (scheduler26, "API Missing Hostname"),
    (scheduler27, "API Invalid Hostname"),
    (scheduler28, "API Invalid Monitoring Interval"),
    (scheduler29, "API Monitoring Interval Boundaries"),
    (scheduler30, "API Scheduler Lifecycle Integration"),
    (scheduler31, "IPv4 Target Resolution"),
    (scheduler32, "DNS Target Resolution"),
    (scheduler33, "Deterministic Target Resolution"),
    (scheduler34, "DNS Resolution Failure"),
    (scheduler35, "Canonical Target Deduplication"),
    (scheduler36, "Monitoring Interval Update"),
    (scheduler37, "Invalid Interval Update"),
    (scheduler38, "Monitoring Pause"),
    (scheduler39, "Monitoring Resume"),
    (scheduler40, "Paused Job Rescheduling"),
    (scheduler41, "Paused Job Replacement"),
    (scheduler42, "Unknown Job Operations"),
    (scheduler43, "Persistent Job Removal"),
    (scheduler44, "Monitoring Job Restoration"),
    (scheduler45, "Job Snapshot Restoration"),
    (scheduler46, "Empty Snapshot Restoration"),
    (scheduler47, "Creation Compensation"),
    (scheduler48, "Update Compensation"),
    (scheduler49, "Removal Compensation"),
    (scheduler50, "Last Execution Recording"),
    (scheduler51, "Failed Execution Recording"),
    (scheduler52, "Unrelated Event Filtering"),
    (scheduler53, "Concurrent Job Creation"),
    (scheduler54, "API Job Management"),
    (scheduler55, "API Restart Persistence"),
    (scheduler56, "API DNS Resolution Failure"),
    (scheduler57, "API Canonical Deduplication"),
    (scheduler58, "API Invalid Interval Update"),
    (scheduler59, "API Unknown Job Management"),
    (scheduler60, "API Invalid Path Address"),
    (scheduler61, "Execution Event After Job Removal"),
    (scheduler62, "Scheduler Database Inconsistency"),
    (scheduler63, "Pause Compensation"),
    (scheduler64, "Resume Compensation"),
    (scheduler65, "Database Commit Compensation"),
    (scheduler66, "Restoration Idempotency"),
    (scheduler67, "Automatic Failed Execution Recording"),
    (scheduler68, "Restored Event Dispatcher Callback")
]


# ==================== TEST RUNNER ====================

def main():
    if not __debug__:
        raise RuntimeError(
            "Run tests without Python optimization (-O)"
        )

    passed = 0
    failures = []

    for number, (test, name) in enumerate(
        TESTS,
        start=1
    ):
        try:
            test()
            passed += 1

            print(
                f"Test SCHEDULER-{number:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            failures.append((number, name, error))

            print(
                f"Test SCHEDULER-{number:02d} "
                f"{name} - FAILED: {error!r}"
            )

    print()
    print("=" * 60)
    print(f"SCHEDULER TESTS PASSED: {passed}/{len(TESTS)}")
    print("=" * 60)

    if failures:
        for number, name, error in failures:
            print(
                f"SCHEDULER-{number:02d} "
                f"{name}: {error!r}"
            )

        raise SystemExit(1)


if __name__ == "__main__":
    main()