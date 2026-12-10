import sqlite3

from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from netwatch.alerts import (
    evaluate_alert_rules,
    calculate_next_state,
    get_alert_event,
    get_default_alert_state,
    get_alert_severity,
    process_alert_rule,
    process_alerts
)

from netwatch.database import (
    initialize_database,
    get_connection,
    upsert_host,
    get_alert_state,
    upsert_alert_state,
    get_active_alerts,
    get_alert_history
)


# CONSTANTS

IP = "192.168.1.1"
ALERT = "HIGH_LATENCY"
STAMP = "2026-12-09T20:00:00.000Z"
SCHEMA = Path(__file__).resolve().parent.parent / "data" / "schema.sql"


# HELPERS

def statistics(rtt_avg=50.0, packet_loss=0.0):
    return {
        "rtt_avg": rtt_avg,
        "packet_loss": packet_loss
    }


def state(name, failures=0, recoveries=0):
    return {
        "state": name,
        "failure_count": failures,
        "recovery_count": recoveries
    }


def expect_error(function, error_type, message, *args):
    try:
        function(*args)
    except error_type as error:
        assert str(error) == message
    else:
        raise AssertionError(
            f"Expected {error_type.__name__}"
        )


@contextmanager
def test_db():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, str(SCHEMA))

        connection = get_connection(db_path)

        try:
            yield connection
        finally:
            connection.close()


def process_rule(connection, host_id, anomaly):
    return process_alert_rule(
        connection,
        host_id,
        ALERT,
        anomaly,
        STAMP
    )


def stored_state(connection, host_id):
    result = get_alert_state(connection, host_id, ALERT)

    if result is None:
        return None

    return {
        "state": result["state"],
        "failure_count": result["failure_count"],
        "recovery_count": result["recovery_count"]
    }


# ALERT RULE EVALUATION

def alert01():
    assert evaluate_alert_rules(statistics()) == {
        "HIGH_LATENCY": False,
        "HIGH_PACKET_LOSS": False,
        "HOST_UNREACHABLE": False
    }


def alert02():
    for rtt, expected in (
        (99.0, False),
        (100.0, False),
        (101.0, True)
    ):
        result = evaluate_alert_rules(statistics(rtt))
        assert result["HIGH_LATENCY"] is expected


def alert03():
    for loss, expected in (
        (24.9, False),
        (25.0, True),
        (50.0, True)
    ):
        result = evaluate_alert_rules(statistics(50, loss))
        assert result["HIGH_PACKET_LOSS"] is expected


def alert04():
    assert evaluate_alert_rules(statistics(None, 100)) == {
        "HIGH_LATENCY": None,
        "HIGH_PACKET_LOSS": True,
        "HOST_UNREACHABLE": True
    }


def alert05():
    result = evaluate_alert_rules(
        statistics(80, 10),
        latency_threshold=70,
        packet_loss_threshold=10
    )

    assert result == {
        "HIGH_LATENCY": True,
        "HIGH_PACKET_LOSS": True,
        "HOST_UNREACHABLE": False
    }


# STATE MACHINE

def alert06():
    assert calculate_next_state(
        "NORMAL", 0, 0, False
    ) == state("NORMAL")

    assert calculate_next_state(
        "NORMAL", 0, 0, True
    ) == state("PENDING", 1)


def alert07():
    assert calculate_next_state(
        "PENDING", 1, 0, True
    ) == state("PENDING", 2)

    assert calculate_next_state(
        "PENDING", 2, 0, True
    ) == state("FIRING")


def alert08():
    assert calculate_next_state(
        "PENDING", 2, 0, False
    ) == state("NORMAL")


def alert09():
    assert calculate_next_state(
        "FIRING", 0, 0, False
    ) == state("FIRING", 0, 1)

    assert calculate_next_state(
        "FIRING", 0, 1, False
    ) == state("FIRING", 0, 2)

    assert calculate_next_state(
        "FIRING", 0, 2, False
    ) == state("NORMAL")


def alert10():
    assert calculate_next_state(
        "FIRING", 0, 2, True
    ) == state("FIRING")


def alert11():
    assert calculate_next_state(
        "NORMAL", 0, 0, None
    ) == state("NORMAL")

    assert calculate_next_state(
        "PENDING", 2, 0, None
    ) == state("NORMAL")

    assert calculate_next_state(
        "FIRING", 0, 2, None
    ) == state("FIRING")


def alert12():
    assert calculate_next_state(
        "NORMAL", 0, 0, True, 1, 1
    ) == state("FIRING")

    assert calculate_next_state(
        "FIRING", 0, 0, False, 1, 1
    ) == state("NORMAL")

    assert calculate_next_state(
        "PENDING", 3, 0, True, 4, 5
    ) == state("FIRING")

    assert calculate_next_state(
        "FIRING", 0, 4, False, 4, 5
    ) == state("NORMAL")


def alert13():
    for invalid_threshold in (0, -1):
        expect_error(
            calculate_next_state,
            ValueError,
            "Failure threshold must be greater than zero",
            "NORMAL", 0, 0, True, invalid_threshold, 3
        )

        expect_error(
            calculate_next_state,
            ValueError,
            "Recovery threshold must be greater than zero",
            "NORMAL", 0, 0, True, 3, invalid_threshold
        )

    expect_error(
        calculate_next_state,
        ValueError,
        "Invalid alert state",
        "INVALID", 0, 0, True
    )


# EVENTS, DEFAULT STATE & SEVERITY

def alert14():
    states = ("NORMAL", "PENDING", "FIRING")

    expected = {
        ("NORMAL", "FIRING"): "TRIGGER",
        ("PENDING", "FIRING"): "TRIGGER",
        ("FIRING", "NORMAL"): "RESOLVE"
    }

    for previous in states:
        for next_state in states:
            assert get_alert_event(
                previous, next_state
            ) == expected.get((previous, next_state))


def alert15():
    first = get_default_alert_state()
    second = get_default_alert_state()

    assert first == state("NORMAL")
    assert second == state("NORMAL")
    assert first is not second

    first["state"] = "FIRING"

    assert second == state("NORMAL")


def alert16():
    assert get_alert_severity("HIGH_LATENCY") == "WARNING"
    assert get_alert_severity("HIGH_PACKET_LOSS") == "WARNING"
    assert get_alert_severity("HOST_UNREACHABLE") == "CRITICAL"


def alert17():
    for invalid_type in ("INVALID", "WARNING", ""):
        expect_error(
            get_alert_severity,
            ValueError,
            "Invalid alert type",
            invalid_type
        )


# DATABASE INTEGRATION

def alert18():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        assert process_rule(connection, host_id, True) is None
        assert stored_state(connection, host_id) == state("PENDING", 1)

        assert process_rule(connection, host_id, True) is None
        assert stored_state(connection, host_id) == state("PENDING", 2)

        assert process_rule(connection, host_id, True) == "TRIGGER"
        assert stored_state(connection, host_id) == state("FIRING")

        active = get_active_alerts(connection)

        assert len(active) == 1
        assert active[0]["severity"] == "WARNING"

        # Deduplication
        for _ in range(5):
            assert process_rule(connection, host_id, True) is None

        assert len(get_active_alerts(connection)) == 1
        assert len(get_alert_history(connection, host_id)) == 1

        # Recovery
        for recovery in (1, 2):
            assert process_rule(connection, host_id, False) is None

            assert stored_state(
                connection, host_id
            ) == state("FIRING", 0, recovery)

        assert process_rule(connection, host_id, False) == "RESOLVE"
        assert stored_state(connection, host_id) == state("NORMAL")
        assert get_active_alerts(connection) == []

        # Reactivation
        for _ in range(2):
            assert process_rule(connection, host_id, True) is None

        assert process_rule(connection, host_id, True) == "TRIGGER"

        assert len(get_active_alerts(connection)) == 1

        history = get_alert_history(connection, host_id)

        assert len(history) == 2
        assert history[0]["resolved_at"] is None
        assert history[1]["resolved_at"] == STAMP


def alert19():
    with test_db() as connection:
        host1 = upsert_host(connection, IP)
        host2 = upsert_host(connection, "192.168.1.2")

        # Complete packet loss on host1
        for _ in range(2):
            assert process_alerts(
                connection, host1,
                statistics(None, 100), STAMP
            ) == []

        events = process_alerts(
            connection, host1,
            statistics(None, 100), STAMP
        )

        assert events == [
            {
                "alert_type": "HIGH_PACKET_LOSS",
                "event": "TRIGGER"
            },
            {
                "alert_type": "HOST_UNREACHABLE",
                "event": "TRIGGER"
            }
        ]

        # Healthy second host
        assert process_alerts(
            connection, host2,
            statistics(), STAMP
        ) == []

        active = get_active_alerts(connection)

        assert len(active) == 2
        assert all(alert["host_id"] == host1 for alert in active)

        assert get_alert_history(connection, host2) == []

        assert stored_state(
            connection, host1
        ) == state("NORMAL")

        assert {
            alert["alert_type"]: alert["severity"]
            for alert in active
        } == {
            "HIGH_PACKET_LOSS": "WARNING",
            "HOST_UNREACHABLE": "CRITICAL"
        }

        # Resolve both rules
        for _ in range(2):
            assert process_alerts(
                connection, host1,
                statistics(), STAMP
            ) == []

        assert process_alerts(
            connection, host1,
            statistics(), STAMP
        ) == [
            {
                "alert_type": "HIGH_PACKET_LOSS",
                "event": "RESOLVE"
            },
            {
                "alert_type": "HOST_UNREACHABLE",
                "event": "RESOLVE"
            }
        ]

        assert get_active_alerts(connection) == []


def alert20():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        for _ in range(3):
            process_rule(connection, host_id, True)

        for _ in range(2):
            process_rule(connection, host_id, False)

        assert stored_state(
            connection, host_id
        ) == state("FIRING", 0, 2)

        # Missing measurements must not resolve the alert
        for _ in range(5):
            assert process_rule(
                connection, host_id, None
            ) is None

        assert stored_state(
            connection, host_id
        ) == state("FIRING")

        assert len(get_active_alerts(connection)) == 1


def alert21():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)
        connection.commit()

        for _ in range(3):
            process_rule(connection, host_id, True)

        assert len(get_active_alerts(connection)) == 1

        connection.rollback()

        assert get_alert_state(
            connection, host_id, ALERT
        ) is None

        assert get_active_alerts(connection) == []
        assert get_alert_history(connection, host_id) == []


def alert22():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        # Inconsistent database state:
        # FIRING without an active alert
        upsert_alert_state(
            connection, host_id, ALERT, "FIRING", 0, 2
        )

        expect_error(
            process_alert_rule,
            RuntimeError,
            "Failed to resolve active alert",
            connection, host_id, ALERT, False, STAMP
        )

        # State must not be updated after the failure
        assert stored_state(
            connection, host_id
        ) == state("FIRING", 0, 2)


# TEST REGISTRY

TESTS = [
    (alert01, "Normal Measurement"),
    (alert02, "Latency Threshold Boundary"),
    (alert03, "Packet Loss Threshold Boundary"),
    (alert04, "Unreachable Host"),
    (alert05, "Custom Rule Thresholds"),

    (alert06, "Normal State Transition"),
    (alert07, "Pending State Transition"),
    (alert08, "Interrupted Failure Sequence"),
    (alert09, "Recovery Sequence"),
    (alert10, "Interrupted Recovery Sequence"),
    (alert11, "Missing Measurement"),
    (alert12, "Custom State Thresholds"),
    (alert13, "Invalid State Parameters"),

    (alert14, "Alert Transition Events"),
    (alert15, "Default State Independence"),
    (alert16, "Alert Severity Mapping"),
    (alert17, "Invalid Alert Type"),

    (alert18, "Complete Alert Lifecycle"),
    (alert19, "Multiple Alert Processing"),
    (alert20, "Unknown Measurement Persistence"),
    (alert21, "Alert Engine Rollback"),
    (alert22, "Database Consistency")
]


# TEST RUNNER

if __name__ == "__main__":
    passed = 0

    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(f"Test ALERT-{index:02d} {name} - PASSED")

        except Exception as error:
            print(
                f"Test ALERT-{index:02d} {name} "
                f"- FAILED: {error!r}"
            )

    print(f"\nTests passed: {passed}/{len(TESTS)}")

    if passed != len(TESTS):
        raise SystemExit(1)