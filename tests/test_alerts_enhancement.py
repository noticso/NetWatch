from contextlib import contextmanager, closing

from netwatch.database import (
    get_connection,
    upsert_host,
    create_alert,
    resolve_alert,
    acknowledge_alert,
    create_notification,
    get_alert_by_id,
    get_notifications,
    mark_notification_as_read
)

from tests.test_notifications import (
    test_db,
    temporary_database,
    api_client,
    expect_exception,
    check_response
)


IP1 = "192.168.1.10"
IP2 = "192.168.1.20"

T1 = "2026-01-01T10:00:00.000Z"
T2 = "2026-01-01T10:05:00.000Z"
T3 = "2026-01-01T10:10:00.000Z"
T4 = "2026-01-01T10:15:00.000Z"


def prepare_alerts(connection):
    host1 = upsert_host(connection, IP1, None)
    host2 = upsert_host(connection, IP2, None)

    alert1 = create_alert(
        connection, host1, "HIGH_LATENCY", "WARNING", T1
    )

    alert2 = create_alert(
        connection, host2, "HOST_UNREACHABLE", "CRITICAL", T1
    )

    acknowledge_alert(connection, alert2, T2)
    resolve_alert(connection, host2, "HOST_UNREACHABLE", T3)

    active = {
        "id": alert1,
        "host_id": host1,
        "alert_type": "HIGH_LATENCY",
        "severity": "WARNING",
        "triggered_at": T1,
        "resolved_at": None,
        "acknowledged_at": None
    }

    resolved = {
        "id": alert2,
        "host_id": host2,
        "alert_type": "HOST_UNREACHABLE",
        "severity": "CRITICAL",
        "triggered_at": T1,
        "resolved_at": T3,
        "acknowledged_at": T2
    }

    return active, resolved


def prepare_notifications(connection):
    active, resolved = prepare_alerts(connection)

    first = create_notification(
        connection, active["id"], "TRIGGER", "First alert", T1
    )

    second = create_notification(
        connection, resolved["id"], "TRIGGER", "Second alert", T1
    )

    third = create_notification(
        connection, resolved["id"], "RESOLVE", "Alert resolved", T3
    )

    mark_notification_as_read(connection, first, T4)

    return [
        {
            "id": third,
            "alert_id": resolved["id"],
            "event_type": "RESOLVE",
            "message": "Alert resolved",
            "created_at": T3,
            "read_at": None,
            "host_id": resolved["host_id"],
            "ip_address": IP2
        },
        {
            "id": second,
            "alert_id": resolved["id"],
            "event_type": "TRIGGER",
            "message": "Second alert",
            "created_at": T1,
            "read_at": None,
            "host_id": resolved["host_id"],
            "ip_address": IP2
        },
        {
            "id": first,
            "alert_id": active["id"],
            "event_type": "TRIGGER",
            "message": "First alert",
            "created_at": T1,
            "read_at": T4,
            "host_id": active["host_id"],
            "ip_address": IP1
        }
    ]


@contextmanager
def prepared_api(prepare):
    with temporary_database() as db_path:
        with closing(get_connection(db_path)) as connection:
            expected = prepare(connection)
            connection.commit()

        with api_client(db_path) as client:
            yield client, expected


# ============================================================
# DATABASE - ALERT DETAIL
# ============================================================

def ae01():
    with test_db() as connection:
        active, _ = prepare_alerts(connection)

        assert get_alert_by_id(
            connection, active["id"]
        ) == active


def ae02():
    with test_db() as connection:
        _, resolved = prepare_alerts(connection)

        assert get_alert_by_id(
            connection, resolved["id"]
        ) == resolved


def ae03():
    with test_db() as connection:
        assert get_alert_by_id(connection, 99999) is None


def ae04():
    with test_db() as connection:
        for alert_id in (0, -1, -100):
            expect_exception(
                ValueError,
                get_alert_by_id,
                connection,
                alert_id
            )


def ae05():
    with test_db() as connection:
        active, _ = prepare_alerts(connection)

        acknowledge_alert(
            connection, active["id"], T2
        )

        active["acknowledged_at"] = T2

        assert get_alert_by_id(
            connection, active["id"]
        ) == active


# ============================================================
# DATABASE - ENRICHED NOTIFICATIONS
# ============================================================

def ae06():
    with test_db() as connection:
        expected = prepare_notifications(connection)

        assert get_notifications(connection) == expected


def ae07():
    with test_db() as connection:
        expected = prepare_notifications(connection)

        assert get_notifications(
            connection, unread_only=True
        ) == expected[:2]


def ae08():
    with test_db() as connection:
        expected = prepare_notifications(connection)

        assert get_notifications(
            connection, limit=1
        ) == expected[:1]


def ae09():
    with test_db() as connection:
        expected = prepare_notifications(connection)

        for notification in get_notifications(connection):
            alert = get_alert_by_id(
                connection, notification["alert_id"]
            )

            assert alert is not None
            assert notification["host_id"] == alert["host_id"]

        assert get_notifications(connection) == expected


# ============================================================
# REST API - ALERT DETAIL
# ============================================================

def ae10():
    with prepared_api(prepare_alerts) as (client, expected):
        for alert in expected:
            check_response(
                client.get(f"/alerts/{alert['id']}"),
                200,
                alert
            )


def ae11():
    with prepared_api(prepare_alerts) as (client, _):
        check_response(
            client.get("/alerts/99999"),
            404,
            {"detail": "Alert not found"}
        )


def ae12():
    with prepared_api(prepare_alerts) as (client, _):
        for alert_id in ("0", "-1", "abc", "1.5"):
            check_response(
                client.get(f"/alerts/{alert_id}"),
                422
            )


def ae13():
    with prepared_api(prepare_alerts) as (client, expected):
        active, _ = expected

        check_response(
            client.get("/alerts/active"), 200
        )

        check_response(
            client.get(
                "/alerts/history",
                params={"host_id": active["host_id"]}
            ),
            200,
            [active]
        )

        check_response(
            client.get("/alerts/config"), 200
        )


# ============================================================
# REST API - ENRICHED NOTIFICATIONS
# ============================================================

def ae14():
    with prepared_api(prepare_notifications) as (client, expected):
        check_response(
            client.get("/notifications"),
            200,
            expected
        )


def ae15():
    with prepared_api(prepare_notifications) as (client, expected):
        check_response(
            client.get(
                "/notifications",
                params={"unread_only": True, "limit": 1}
            ),
            200,
            expected[:1]
        )


def ae16():
    with prepared_api(prepare_notifications) as (client, _):
        response = client.get("/notifications")

        check_response(response, 200)

        for notification in response.json():
            alert_response = client.get(
                f"/alerts/{notification['alert_id']}"
            )

            check_response(alert_response, 200)

            assert alert_response.json()["host_id"] == (
                notification["host_id"]
            )


# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    ("Active Alert Retrieval", ae01),
    ("Resolved Alert Retrieval", ae02),
    ("Missing Alert", ae03),
    ("Invalid Alert ID", ae04),
    ("Acknowledged Active Alert", ae05),
    ("Enriched Notifications", ae06),
    ("Unread Notification Filter", ae07),
    ("Notification Limit", ae08),
    ("Notification Alert Association", ae09),
    ("API Alert Detail", ae10),
    ("API Missing Alert", ae11),
    ("API Invalid Alert ID", ae12),
    ("API Static Routes Compatibility", ae13),
    ("API Enriched Notifications", ae14),
    ("API Notification Filter and Limit", ae15),
    ("API Notification Alert Navigation", ae16)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test AE-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test AE-{index:02d} {name} - FAILED")
            raise

    print()
    print(f"ALL {len(TESTS)} ALERT ENHANCEMENT TESTS PASSED")


if __name__ == "__main__":
    main()