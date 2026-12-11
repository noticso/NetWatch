
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import patch
from datetime import datetime

from fastapi.testclient import TestClient

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.schedulers.base import STATE_STOPPED, STATE_RUNNING
from apscheduler.triggers.interval import IntervalTrigger

from api.app import app

from netwatch.database import initialize_database
from netwatch.scheduler import (
    create_scheduler,
    add_monitoring_job,
    remove_monitoring_job,
    get_monitoring_jobs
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
DB_PATH_TARGET = "api.routers.scheduler.get_db_path"


# ==================== TEST HELPERS ====================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        initialize_database(db_path, SCHEMA)

        yield db_path


@contextmanager
def test_scheduler(start=False):
    scheduler = create_scheduler()

    try:
        if start:
            scheduler.start(paused=True)

        yield scheduler

    finally:
        if scheduler.running:
            scheduler.shutdown(wait=True)


@contextmanager
def scheduler_client(db_path):
    with patch(
        DB_PATH_TARGET,
        return_value=db_path
    ):
        with patch(MONITOR_TARGET) as mock_monitor:
            with TestClient(app) as client:
                yield client, mock_monitor


def check_response(response, expected):
    assert response.status_code == 200, (
        f"Expected HTTP 200, got {response.status_code}"
    )

    assert response.json() == expected, (
        f"Expected {expected}, got {response.json()}"
    )


def check_validation_error(response, field, location):
    assert response.status_code == 422, (
        f"Expected HTTP 422 for {field}"
    )

    errors = response.json()["detail"]

    assert any(
        error["loc"][:2] == [location, field]
        for error in errors
    ), f"Expected validation error for {field}"


def check_job_response(data, hostname, interval):
    assert set(data) == {
        "id",
        "hostname",
        "interval",
        "next_run_time"
    }, "Invalid job response fields"

    assert data["id"] == f"monitoring_{hostname}"

    assert data["hostname"] == hostname

    assert data["interval"] == interval

    assert isinstance(data["next_run_time"], str)

    timestamp = datetime.fromisoformat(
        data["next_run_time"]
    )

    assert timestamp.tzinfo is not None, (
        "Next run time must contain timezone information"
    )


def create_test_job(client, hostname=HOST, interval=60):
    response = client.post(
        JOBS_URL,
        json={
            "hostname": hostname,
            "interval": interval
        }
    )

    assert response.status_code == 200, (
        "Monitoring job creation failed"
    )

    return response.json()


# ==================== SCHEDULER FACTORY ====================

def scheduler01():
    scheduler = create_scheduler()

    assert isinstance(
        scheduler,
        BackgroundScheduler
    ), "Expected BackgroundScheduler instance"


def scheduler02():
    scheduler = create_scheduler()

    assert str(scheduler.timezone) == "UTC", (
        "Scheduler timezone must be UTC"
    )


def scheduler03():
    with test_scheduler(start=True) as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            job = scheduler.get_job(JOB_ID)

            assert job is not None

            assert job.max_instances == 1, (
                "Maximum instances must be one"
            )

            assert job.coalesce is True, (
                "Coalescing must be enabled"
            )

            assert job.misfire_grace_time == 30, (
                "Misfire grace time must be 30 seconds"
            )


# ==================== ADD MONITORING JOB ====================

def scheduler04():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            job = scheduler.get_job(JOB_ID)

            assert job is not None, (
                "Monitoring job was not registered"
            )

            assert job.id == JOB_ID

            assert job.args == (
                "test.db",
                HOST,
                None
            )


def scheduler05():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            job = scheduler.get_job(JOB_ID)

            assert isinstance(
                job.trigger,
                IntervalTrigger
            )

            assert (
                job.trigger.interval.total_seconds() == 60
            ), "Default interval must be 60 seconds"


def scheduler06():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST,
                interval=120
            )

            job = scheduler.get_job(JOB_ID)

            assert (
                job.trigger.interval.total_seconds() == 120
            ), "Custom interval was not applied"


def scheduler07():
    with test_scheduler() as scheduler:
        for interval in (0, -1, -60):
            try:
                add_monitoring_job(
                    scheduler,
                    "test.db",
                    HOST,
                    interval
                )

            except ValueError as error:
                assert str(error) == (
                    "Interval must be greater than zero"
                )

            else:
                raise AssertionError(
                    "Invalid interval must raise ValueError"
                )

        assert scheduler.get_jobs() == [], (
            "Invalid intervals must not create jobs"
        )


def scheduler08():
    with test_scheduler(start=True) as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST,
                interval=60
            )

            add_monitoring_job(
                scheduler,
                "test.db",
                HOST,
                interval=120
            )

            jobs = scheduler.get_jobs()

            assert len(jobs) == 1, (
                "Duplicate hostname must replace existing job"
            )

            job = jobs[0]

            assert job.id == JOB_ID

            assert (
                job.trigger.interval.total_seconds() == 120
            ), "Existing interval was not updated"


# ==================== REMOVE MONITORING JOB ====================

def scheduler09():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            result = remove_monitoring_job(
                scheduler,
                HOST
            )

            assert result is True

            assert scheduler.get_job(JOB_ID) is None


def scheduler10():
    with test_scheduler() as scheduler:
        result = remove_monitoring_job(
            scheduler,
            HOST
        )

        assert result is False, (
            "Unknown job must return False"
        )


def scheduler11():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            add_monitoring_job(
                scheduler,
                "test.db",
                SECOND_HOST
            )

            assert remove_monitoring_job(
                scheduler,
                HOST
            ) is True

            assert scheduler.get_job(JOB_ID) is None

            assert scheduler.get_job(
                f"monitoring_{SECOND_HOST}"
            ) is not None, (
                "Removing one job must not remove other jobs"
            )

            assert len(scheduler.get_jobs()) == 1


# ==================== GET MONITORING JOBS ====================

def scheduler12():
    with test_scheduler() as scheduler:
        assert get_monitoring_jobs(scheduler) == [], (
            "Empty scheduler must return an empty list"
        )


def scheduler13():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            assert get_monitoring_jobs(scheduler) == [
                {
                    "id": JOB_ID,
                    "hostname": HOST,
                    "interval": 60,
                    "next_run_time": None
                }
            ], "Invalid pending job response"


def scheduler14():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST,
                interval=60
            )

            add_monitoring_job(
                scheduler,
                "test.db",
                SECOND_HOST,
                interval=120
            )

            jobs = get_monitoring_jobs(scheduler)

            assert len(jobs) == 2

            actual = {
                job["hostname"]: job["interval"]
                for job in jobs
            }

            assert actual == {
                HOST: 60,
                SECOND_HOST: 120
            }


def scheduler15():
    with test_scheduler() as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            scheduler.add_job(
                func=lambda: None,
                trigger="interval",
                seconds=60,
                id="unrelated_job"
            )

            jobs = get_monitoring_jobs(scheduler)

            assert len(jobs) == 1, (
                "Non-monitoring jobs must be excluded"
            )

            assert jobs[0]["id"] == JOB_ID


def scheduler16():
    with test_scheduler(start=True) as scheduler:
        with patch(MONITOR_TARGET):
            add_monitoring_job(
                scheduler,
                "test.db",
                HOST
            )

            jobs = get_monitoring_jobs(scheduler)

            assert len(jobs) == 1

            check_job_response(
                jobs[0],
                HOST,
                INTERVAL
            )


# ==================== SCHEDULER LIFECYCLE ====================

def scheduler17():
    scheduler = create_scheduler()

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
    completed = Event()

    def fake_monitor(db_path, hostname, event_callback=None):
        completed.set()

    scheduler = create_scheduler()

    try:
        with patch(
            MONITOR_TARGET,
            side_effect=fake_monitor
        ) as mock_monitor:

            add_monitoring_job(
                scheduler,
                "test.db",
                HOST,
                interval=60
            )

            scheduler.start(paused=True)

            scheduler.modify_job(
                JOB_ID,
                next_run_time=datetime.now(
                    scheduler.timezone
                )
            )

            scheduler.resume()

            assert completed.wait(timeout=5), (
                "Scheduled monitoring did not execute"
            )

            scheduler.shutdown(wait=True)

            mock_monitor.assert_called_once_with(
                "test.db",
                HOST,
                None
            )

    finally:
        if scheduler.running:
            scheduler.shutdown(wait=True)

    assert scheduler.running is False


# ==================== SCHEDULER API ====================

def scheduler19():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            response = client.get(JOBS_URL)

            check_response(response, [])

            mock_monitor.assert_not_called()


def scheduler20():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            response = client.post(
                JOBS_URL,
                json={"hostname": HOST}
            )

            assert response.status_code == 200

            check_job_response(
                response.json(),
                HOST,
                60
            )

            scheduler = app.state.scheduler

            job = scheduler.get_job(JOB_ID)

            assert job is not None

            assert job.args == (
                db_path,
                HOST,
                app.state.event_dispatcher.dispatch
            ), "Job must use temporary database path"

            mock_monitor.assert_not_called()


def scheduler21():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            response = client.post(
                JOBS_URL,
                json={
                    "hostname": HOST,
                    "interval": 120
                }
            )

            assert response.status_code == 200

            check_job_response(
                response.json(),
                HOST,
                120
            )

            mock_monitor.assert_not_called()


def scheduler22():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            create_test_job(
                client,
                HOST,
                60
            )

            updated = create_test_job(
                client,
                HOST,
                120
            )

            check_job_response(
                updated,
                HOST,
                120
            )

            response = client.get(JOBS_URL)

            assert response.status_code == 200

            jobs = response.json()

            assert len(jobs) == 1, (
                "Updating a job must not create duplicates"
            )

            check_job_response(
                jobs[0],
                HOST,
                120
            )

            mock_monitor.assert_not_called()


def scheduler23():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            create_test_job(client, HOST, 60)

            create_test_job(
                client,
                SECOND_HOST,
                120
            )

            response = client.get(JOBS_URL)

            assert response.status_code == 200

            jobs = response.json()

            assert len(jobs) == 2

            actual = {
                job["hostname"]: job["interval"]
                for job in jobs
            }

            assert actual == {
                HOST: 60,
                SECOND_HOST: 120
            }

            mock_monitor.assert_not_called()


def scheduler24():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            create_test_job(client)

            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            check_response(response, {
                "status": "removed",
                "hostname": HOST
            })

            check_response(
                client.get(JOBS_URL),
                []
            )

            mock_monitor.assert_not_called()


def scheduler25():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            assert response.status_code == 404

            assert response.json() == {
                "detail": "Monitoring job not found"
            }

            mock_monitor.assert_not_called()


def scheduler26():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            response = client.post(
                JOBS_URL,
                json={}
            )

            check_validation_error(
                response,
                "hostname",
                "body"
            )

            check_response(
                client.get(JOBS_URL),
                []
            )

            mock_monitor.assert_not_called()


def scheduler27():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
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
                    response,
                    "hostname",
                    "body"
                )

            check_response(
                client.get(JOBS_URL),
                []
            )

            mock_monitor.assert_not_called()


def scheduler28():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            for interval in (
                0,
                -1,
                9,
                86401,
                1.5,
                "hello",
                None
            ):
                response = client.post(
                    JOBS_URL,
                    json={
                        "hostname": HOST,
                        "interval": interval
                    }
                )

                check_validation_error(
                    response,
                    "interval",
                    "body"
                )

            check_response(
                client.get(JOBS_URL),
                []
            )

            mock_monitor.assert_not_called()


def scheduler29():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            for interval in (86400, 10):
                data = create_test_job(
                    client,
                    HOST,
                    interval
                )

                check_job_response(
                    data,
                    HOST,
                    interval
                )

            response = client.delete(
                f"{JOBS_URL}/{HOST}"
            )

            assert response.status_code == 200

            mock_monitor.assert_not_called()


def scheduler30():
    with temporary_database() as db_path:
        with scheduler_client(db_path) as (
            client,
            mock_monitor
        ):
            scheduler = app.state.scheduler

            assert scheduler.running is True

            assert scheduler.state == STATE_RUNNING

            create_test_job(client)

            check_response(
                client.get("/health"),
                {
                    "status": "ok",
                    "service": "NetWatch"
                }
            )

        assert scheduler.running is False, (
            "FastAPI shutdown must stop the scheduler"
        )

        assert scheduler.state == STATE_STOPPED


# ==================== TEST RUNNER ====================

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
    (scheduler13, "Pending Monitoring Job Response"),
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
    (scheduler30, "API Scheduler Lifecycle Integration")
]


def main():
    for number, (test, name) in enumerate(
        TESTS,
        start=1
    ):
        test()

        print(
            f"Test SCHEDULER-{number:02d} "
            f"{name} - PASSED"
        )

    print()
    print("=" * 60)
    print(f"ALL {len(TESTS)} SCHEDULER TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()
