
import sqlite3

from contextlib import contextmanager, closing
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
    save_icmp_statistics,
    get_icmp_history
)


# ==================== CONSTANTS ====================

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

IP = "192.168.1.10"
HOST = "Test-Host"

SECOND_IP = "192.168.1.20"
SECOND_HOST = "Second-Host"

UNKNOWN_IP = "192.168.1.99"

STAMP = "2026-12-10T12:00:00.000Z"
LATER_STAMP = "2026-12-10T13:00:00.000Z"

SUBNET = "192.168.1.0/24"

STATS = {
    "packets_sent": 4,
    "packets_received": 3,
    "packets_lost": 1,
    "packet_loss": 25.0,
    "rtt_min": 10.0,
    "rtt_max": 20.0,
    "rtt_avg": 15.0
}

UNREACHABLE_STATS = {
    "packets_sent": 4,
    "packets_received": 0,
    "packets_lost": 4,
    "packet_loss": 100.0,
    "rtt_min": None,
    "rtt_max": None,
    "rtt_avg": None
}

DISCOVERED_HOSTS = [
    {
        "ip": IP,
        "rtt": 10.0
    },
    {
        "ip": SECOND_IP,
        "rtt": 15.0
    }
]

ADVANCED_DISCOVERED_HOSTS = [
    {
        "ip": IP,
        "rtt": 10.0,
        "mac": None,
        "discovery_method": "ICMP"
    },
    {
        "ip": SECOND_IP,
        "rtt": None,
        "mac": "00:11:22:33:44:55",
        "discovery_method": "ARP"
    },
    {
        "ip": "192.168.1.30",
        "rtt": None,
        "mac": None,
        "discovery_method": "TCP"
    }
]

TCP_RESULTS = {
    "host": IP,
    "ports": [
        {
            "port": 22,
            "status": "open",
            "service": "SSH",
            "banner": "SSH-2.0-OpenSSH"
        },
        {
            "port": 443,
            "status": "closed",
            "service": None,
            "banner": None
        }
    ]
}

DISCOVERY_URL = "/discovery/local"
ADVANCED_DISCOVERY_URL = "/discovery/local/advanced"
TCP_SCAN_URL = "/tcp/scan"

NETWORK_HISTORY_URL = "/history/network"
TCP_HISTORY_URL = "/history/tcp"
ALERT_HISTORY_URL = "/alerts/history"

DISCOVERY_TARGET = (
    "api.routers.discovery.discover_local_and_save"
)

ADVANCED_DISCOVERY_TARGET = (
    "api.routers.discovery.discover_advanced_local_and_save"
)

TCP_TARGET = "api.routers.tcp.scan_and_save"

MONITORING_TARGET = (
    "api.routers.monitoring.monitor_and_save"
)


# ==================== TEST HELPERS ====================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        initialize_database(db_path, SCHEMA)

        yield db_path


@contextmanager
def api_client(db_path):
    def override_get_db_connection():
        with closing(get_connection(db_path, check_same_thread=False)) as connection:
            yield connection

    previous_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db_connection] = override_get_db_connection

    try:
        with (
            patch("api.app.get_db_path", return_value=db_path),
            patch("api.dependencies.get_db_path", return_value=db_path),
            patch("api.routers.monitoring.get_db_path", return_value=db_path),
            patch("api.routers.discovery.get_db_path", return_value=db_path),
            patch("api.routers.tcp.get_db_path", return_value=db_path),
            patch("api.routers.scheduler.get_db_path", return_value=db_path),
            patch("api.routers.hosts.get_db_path", return_value=db_path),
            patch("netwatch.scheduler.monitor_and_save")
        ):
            with TestClient(app) as client:
                yield client
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous_overrides)


def insert_host(db_path, ip=IP, hostname=HOST):
    with closing(get_connection(db_path)) as connection:
        host_id = upsert_host(connection, ip, hostname)
        connection.commit()

        return host_id


def insert_measurements(db_path, host_id, amount=3):
    with closing(get_connection(db_path)) as connection:
        for _ in range(amount):
            save_icmp_statistics(
                connection,
                host_id,
                STAMP,
                STATS.copy()
            )

        connection.commit()


def insert_network_scan(
    db_path,
    timestamp=STAMP,
    subnet=SUBNET,
    max_workers=20,
    timeout=1.0
):
    with closing(get_connection(db_path)) as connection:
        with closing(connection.execute(
            """
            INSERT INTO network_scans (
                timestamp,
                subnet,
                max_workers,
                timeout
            )
            VALUES (?, ?, ?, ?);
            """,
            (
                timestamp,
                subnet,
                max_workers,
                timeout
            )
        )) as cursor:
            scan_id = cursor.lastrowid

        connection.commit()

        return scan_id


def insert_network_scan_host(
    db_path,
    scan_id,
    host_id,
    rtt=10.0,
    mac=None,
    discovery_method="ICMP"
):
    with closing(get_connection(db_path)) as connection:
        with closing(connection.execute(
            """
            INSERT INTO network_scan_hosts (
                network_scan_id,
                host_id,
                rtt,
                mac_address,
                discovery_method
            )
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                scan_id,
                host_id,
                rtt,
                mac,
                discovery_method
            )
        )):
            pass

        connection.commit()


def insert_tcp_scan(
    db_path,
    host_id,
    timestamp=STAMP,
    timeout=2.0
):
    with closing(get_connection(db_path)) as connection:
        with closing(connection.execute(
            """
            INSERT INTO tcp_scans (
                host_id,
                timestamp,
                timeout
            )
            VALUES (?, ?, ?);
            """,
            (
                host_id,
                timestamp,
                timeout
            )
        )) as cursor:
            scan_id = cursor.lastrowid

        connection.commit()

        return scan_id


def insert_tcp_result(
    db_path,
    scan_id,
    port=22,
    status="open",
    banner=None
):
    with closing(get_connection(db_path)) as connection:
        with closing(connection.execute(
            """
            INSERT INTO tcp_results (
                tcp_scan_id,
                port,
                status,
                banner
            )
            VALUES (?, ?, ?, ?);
            """,
            (
                scan_id,
                port,
                status,
                banner
            )
        )) as cursor:
            result_id = cursor.lastrowid

        connection.commit()

        return result_id


def insert_alert(
    db_path,
    host_id,
    alert_type="HOST_UNREACHABLE",
    severity="CRITICAL",
    triggered_at=STAMP,
    resolved_at=None
):
    with closing(get_connection(db_path)) as connection:
        with closing(connection.execute(
            """
            INSERT INTO alerts (
                host_id,
                alert_type,
                severity,
                triggered_at,
                resolved_at
            )
            VALUES (?, ?, ?, ?, ?);
            """,
            (
                host_id,
                alert_type,
                severity,
                triggered_at,
                resolved_at
            )
        )) as cursor:
            alert_id = cursor.lastrowid

        connection.commit()

        return alert_id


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


def check_invalid_post(url, target, payload, field):
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(target) as mock_operation:
                response = client.post(
                    url,
                    json=payload
                )

                check_validation_error(
                    response,
                    field,
                    "body"
                )

                mock_operation.assert_not_called()


def check_invalid_query(url, params, field):
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.get(
                url,
                params=params
            )

            check_validation_error(
                response,
                field,
                "query"
            )


def check_invalid_path(url, field):
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.get(url)

            check_validation_error(
                response,
                field,
                "path"
            )


def check_missing_body(url, target):
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(target) as mock_operation:
                response = client.post(url)

                assert response.status_code == 422, (
                    "Missing body must return HTTP 422"
                )

                mock_operation.assert_not_called()


def check_mocked_post(
    url,
    target,
    payload,
    expected,
    *expected_args
):
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(
                target,
                return_value=expected
            ) as mock_operation:

                response = client.post(
                    url,
                    json=payload
                )

                expected_response = expected

                if target == DISCOVERY_TARGET:
                    expected_response = [
                        {
                            "hostname": None,
                            **host
                        }
                        for host in expected
                    ]

                elif target == ADVANCED_DISCOVERY_TARGET:
                    expected_response = [
                        {
                            "hostname": None,
                            "vendor": None,
                            **host
                        }
                        for host in expected
                    ]

                check_response(
                    response,
                    expected_response
                )

                expected_kwargs = {}

                if target == MONITORING_TARGET:
                    expected_kwargs["event_callback"] = (
                        app.state.event_dispatcher.dispatch
                    )

                mock_operation.assert_called_once_with(
                    db_path,
                    *expected_args,
                    **expected_kwargs
                )

def check_history_limit(
    url,
    insert_function,
    amount,
    expected_count,
    limit=None,
    requires_host=False
):
    with temporary_database() as db_path:
        params = {}

        if requires_host:
            host_id = insert_host(db_path)
            params["host_id"] = host_id

        for _ in range(amount):
            if requires_host:
                insert_function(db_path, host_id)
            else:
                insert_function(db_path)

        if limit is not None:
            params["limit"] = limit

        with api_client(db_path) as client:
            response = client.get(
                url,
                params=params
            )

            assert response.status_code == 200

            assert len(response.json()) == expected_count, (
                f"Expected {expected_count} results"
            )


# ==================== HEALTH ENDPOINT ====================

def api01():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(client.get("/health"), {
                "status": "ok",
                "service": "NetWatch"
            })


# ==================== HOSTS ENDPOINT ====================

def api02():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get("/hosts"),
                []
            )


def api03():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get("/hosts"),
                [
                    {
                        "id": host_id,
                        "ip_address": IP,
                        "hostname": HOST,
                        "reachability": "UNKNOWN",
                        "severity": None
                    }
                ]
            )


def api04():
    with temporary_database() as db_path:
        first_id = insert_host(db_path)

        second_id = insert_host(
            db_path,
            SECOND_IP,
            SECOND_HOST
        )

        with api_client(db_path) as client:
            check_response(
                client.get("/hosts"),
                [
                    {
                        "id": first_id,
                        "ip_address": IP,
                        "hostname": HOST,
                        "reachability": "UNKNOWN",
                        "severity": None
                    },
                    {
                        "id": second_id,
                        "ip_address": SECOND_IP,
                        "hostname": SECOND_HOST,
                        "reachability": "UNKNOWN",
                        "severity": None
                    }
                ]
            )


def api05():
    with temporary_database() as db_path:
        host_id = insert_host(db_path, IP, None)

        with api_client(db_path) as client:
            check_response(
                client.get("/hosts"),
                [
                    {
                        "id": host_id,
                        "ip_address": IP,
                        "hostname": None,
                        "reachability": "UNKNOWN",
                        "severity": None
                    }
                ]
            )


# ==================== SINGLE HOST ENDPOINT ====================

def api06():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get(f"/hosts/{IP}"),
                {
                    "id": host_id,
                    "ip_address": IP,
                    "hostname": HOST,
                    "reachability": "UNKNOWN",
                    "severity": None
                }
            )


def api07():
    with temporary_database() as db_path:
        host_id = insert_host(db_path, IP, None)

        with api_client(db_path) as client:
            check_response(
                client.get(f"/hosts/{IP}"),
                {
                    "id": host_id,
                    "ip_address": IP,
                    "hostname": None,
                    "reachability": "UNKNOWN",
                    "severity": None
                }
            )


def api08():
    with temporary_database() as db_path:
        insert_host(db_path)

        with api_client(db_path) as client:
            response = client.get(f"/hosts/{UNKNOWN_IP}")

            assert response.status_code == 404

            assert response.json() == {
                "detail": "Host not found"
            }


def api09():
    check_invalid_path(
        "/hosts/hello",
        "ip_address"
    )


def api10():
    check_invalid_path(
        "/hosts/192.168.1.999",
        "ip_address"
    )


def api11():
    check_invalid_path(
        "/hosts/::1",
        "ip_address"
    )


# ==================== ICMP HISTORY ENDPOINT ====================

def api12():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get(
                    "/history/icmp",
                    params={"host_id": host_id}
                ),
                []
            )


def api13():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id, 1)

        with closing(get_connection(db_path)) as connection:
            expected = get_icmp_history(
                connection,
                host_id
            )

        with api_client(db_path) as client:
            response = client.get(
                "/history/icmp",
                params={"host_id": host_id}
            )

            check_response(response, expected)

            assert len(response.json()) == 1

            assert set(response.json()[0]) == {
                "id",
                "host_id",
                "timestamp",
                "packets_sent",
                "packets_received",
                "packets_lost",
                "packet_loss",
                "rtt_min",
                "rtt_max",
                "rtt_avg"
            }


def api14():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id, 3)

        with api_client(db_path) as client:
            response = client.get(
                "/history/icmp",
                params={"host_id": host_id}
            )

            assert response.status_code == 200

            measurements = response.json()

            assert len(measurements) == 3

            ids = [
                measurement["id"]
                for measurement in measurements
            ]

            assert ids == sorted(ids, reverse=True)


def api15():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id, 101)

        with api_client(db_path) as client:
            response = client.get(
                "/history/icmp",
                params={"host_id": host_id}
            )

            assert response.status_code == 200
            assert len(response.json()) == 100


def api16():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id, 3)

        with api_client(db_path) as client:
            response = client.get(
                "/history/icmp",
                params={
                    "host_id": host_id,
                    "limit": 1
                }
            )

            assert response.status_code == 200
            assert len(response.json()) == 1


def api17():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id, 501)

        with api_client(db_path) as client:
            response = client.get(
                "/history/icmp",
                params={
                    "host_id": host_id,
                    "limit": 500
                }
            )

            assert response.status_code == 200
            assert len(response.json()) == 500


def api18():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(
                    "/history/icmp",
                    params={"host_id": 999999}
                ),
                []
            )


def api19():
    check_invalid_query(
        "/history/icmp",
        {},
        "host_id"
    )


def api20():
    for host_id in (0, -1):
        check_invalid_query(
            "/history/icmp",
            {"host_id": host_id},
            "host_id"
        )


def api21():
    check_invalid_query(
        "/history/icmp",
        {
            "host_id": 1,
            "limit": 0
        },
        "limit"
    )


def api22():
    check_invalid_query(
        "/history/icmp",
        {
            "host_id": 1,
            "limit": 501
        },
        "limit"
    )


def api23():
    check_invalid_query(
        "/history/icmp",
        {
            "host_id": 1,
            "limit": "hello"
        },
        "limit"
    )


# ==================== ICMP MONITORING ENDPOINT ====================

def api24():
    check_mocked_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": IP},
        STATS.copy(),
        IP
    )


def api25():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(
                MONITORING_TARGET,
                return_value=None
            ) as mock_monitor:

                response = client.post(
                    "/monitoring/icmp",
                    json={"hostname": "netwatch.invalid"}
                )

                assert response.status_code == 422

                assert response.json() == {
                    "detail": "Unable to resolve hostname"
                }

                mock_monitor.assert_called_once_with(
                    db_path,
                    "netwatch.invalid",
                    event_callback=app.state.event_dispatcher.dispatch
                )


def api26():
    check_mocked_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": IP},
        UNREACHABLE_STATS.copy(),
        IP
    )


def api27():
    check_invalid_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {},
        "hostname"
    )


def api28():
    check_invalid_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": ""},
        "hostname"
    )


def api29():
    check_invalid_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": None},
        "hostname"
    )


def api30():
    check_invalid_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": 123},
        "hostname"
    )


def api31():
    check_invalid_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": "a" * 254},
        "hostname"
    )


def api32():
    hostname = "a" * 253

    check_mocked_post(
        "/monitoring/icmp",
        MONITORING_TARGET,
        {"hostname": hostname},
        STATS.copy(),
        hostname
    )


def api33():
    check_missing_body(
        "/monitoring/icmp",
        MONITORING_TARGET
    )


def api34():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(
                "netwatch.persistence.resolve_hostname",
                return_value=[IP]
            ) as mock_resolve:
                with patch(
                    "netwatch.persistence.measure_statistics",
                    return_value=STATS.copy()
                ) as mock_measure:

                    response = client.post(
                        "/monitoring/icmp",
                        json={"hostname": HOST}
                    )

                    check_response(response, STATS)

                    mock_resolve.assert_called_once_with(HOST)
                    mock_measure.assert_called_once_with(IP)

            hosts_response = client.get("/hosts")

            assert hosts_response.status_code == 200

            hosts = hosts_response.json()

            assert len(hosts) == 1
            assert hosts[0]["ip_address"] == IP
            assert hosts[0]["hostname"] == HOST

            history_response = client.get(
                "/history/icmp",
                params={"host_id": hosts[0]["id"]}
            )

            assert history_response.status_code == 200

            history = history_response.json()

            assert len(history) == 1

            for field, value in STATS.items():
                assert history[0][field] == value


def api35():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch(
                "netwatch.persistence.resolve_hostname",
                return_value=[]
            ) as mock_resolve:
                with patch(
                    "netwatch.persistence.measure_statistics"
                ) as mock_measure:

                    response = client.post(
                        "/monitoring/icmp",
                        json={"hostname": "netwatch.invalid"}
                    )

                    assert response.status_code == 422

                    assert response.json() == {
                        "detail": "Unable to resolve hostname"
                    }

                    mock_resolve.assert_called_once_with(
                        "netwatch.invalid"
                    )

                    mock_measure.assert_not_called()

            check_response(
                client.get("/hosts"),
                []
            )

        with closing(get_connection(db_path)) as connection:
            with closing(connection.execute(
                "SELECT COUNT(*) FROM icmp_statistics;"
            )) as cursor:
                assert cursor.fetchone()[0] == 0


# ==================== NETWORK DISCOVERY ENDPOINT ====================

def api36():
    check_mocked_post(
        DISCOVERY_URL,
        DISCOVERY_TARGET,
        {},
        DISCOVERED_HOSTS,
        1.0,
        20
    )


def api37():
    check_mocked_post(
        DISCOVERY_URL,
        DISCOVERY_TARGET,
        {
            "timeout": 2.5,
            "max_workers": 10
        },
        DISCOVERED_HOSTS,
        2.5,
        10
    )


def api38():
    check_mocked_post(
        DISCOVERY_URL,
        DISCOVERY_TARGET,
        {},
        [],
        1.0,
        20
    )


def api39():
    for timeout in (0, -1, 5.1, "hello"):
        check_invalid_post(
            DISCOVERY_URL,
            DISCOVERY_TARGET,
            {"timeout": timeout},
            "timeout"
        )


def api40():
    for max_workers in (0, -1, 51, 1.5, "hello"):
        check_invalid_post(
            DISCOVERY_URL,
            DISCOVERY_TARGET,
            {"max_workers": max_workers},
            "max_workers"
        )


def api41():
    check_mocked_post(
        DISCOVERY_URL,
        DISCOVERY_TARGET,
        {
            "timeout": 5.0,
            "max_workers": 50
        },
        DISCOVERED_HOSTS,
        5.0,
        50
    )


def api42():
    check_missing_body(
        DISCOVERY_URL,
        DISCOVERY_TARGET
    )


# ==================== ADVANCED DISCOVERY ENDPOINT ====================

def api43():
    check_mocked_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {},
        ADVANCED_DISCOVERED_HOSTS,
        1.0,
        20,
        None
    )


def api44():
    check_mocked_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {
            "timeout": 2.0,
            "max_workers": 15,
            "tcp_ports": [22, 80, 443]
        },
        ADVANCED_DISCOVERED_HOSTS,
        2.0,
        15,
        [22, 80, 443]
    )


def api45():
    check_mocked_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {},
        [],
        1.0,
        20,
        None
    )


def api46():
    for timeout in (0, -1, 6, "hello"):
        check_invalid_post(
            ADVANCED_DISCOVERY_URL,
            ADVANCED_DISCOVERY_TARGET,
            {"timeout": timeout},
            "timeout"
        )


def api47():
    for max_workers in (0, -1, 51, 1.5):
        check_invalid_post(
            ADVANCED_DISCOVERY_URL,
            ADVANCED_DISCOVERY_TARGET,
            {"max_workers": max_workers},
            "max_workers"
        )


def api48():
    for port in (0, -1, 65536, 1.5, "hello"):
        check_invalid_post(
            ADVANCED_DISCOVERY_URL,
            ADVANCED_DISCOVERY_TARGET,
            {"tcp_ports": [port]},
            "tcp_ports"
        )


def api49():
    check_invalid_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {"tcp_ports": list(range(1, 22))},
        "tcp_ports"
    )


def api50():
    check_mocked_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {
            "timeout": 5.0,
            "max_workers": 50,
            "tcp_ports": list(range(1, 21))
        },
        ADVANCED_DISCOVERED_HOSTS,
        5.0,
        50,
        list(range(1, 21))
    )


def api51():
    check_mocked_post(
        ADVANCED_DISCOVERY_URL,
        ADVANCED_DISCOVERY_TARGET,
        {"tcp_ports": []},
        ADVANCED_DISCOVERED_HOSTS[:2],
        1.0,
        20,
        []
    )


# ==================== TCP SCANNING ENDPOINT ====================

def api52():
    check_mocked_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {
            "host": IP,
            "ports": [22, 443]
        },
        TCP_RESULTS,
        IP,
        [22, 443],
        2.0
    )


def api53():
    check_mocked_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {
            "host": IP,
            "ports": [22, 443],
            "timeout": 4.0
        },
        TCP_RESULTS,
        IP,
        [22, 443],
        4.0
    )


def api54():
    check_invalid_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {"ports": [80]},
        "host"
    )


def api55():
    for host in ("", None, 123, "a" * 254):
        check_invalid_post(
            TCP_SCAN_URL,
            TCP_TARGET,
            {
                "host": host,
                "ports": [80]
            },
            "host"
        )


def api56():
    check_invalid_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {"host": IP},
        "ports"
    )


def api57():
    check_invalid_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {
            "host": IP,
            "ports": []
        },
        "ports"
    )


def api58():
    for port in (0, -1, 65536, 1.5, "hello"):
        check_invalid_post(
            TCP_SCAN_URL,
            TCP_TARGET,
            {
                "host": IP,
                "ports": [port]
            },
            "ports"
        )


def api59():
    check_invalid_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {
            "host": IP,
            "ports": list(range(1, 102))
        },
        "ports"
    )


def api60():
    for timeout in (0, -1, 5.1, "hello"):
        check_invalid_post(
            TCP_SCAN_URL,
            TCP_TARGET,
            {
                "host": IP,
                "ports": [80],
                "timeout": timeout
            },
            "timeout"
        )


def api61():
    ports = list(range(1, 101))

    expected = {
        "host": IP,
        "ports": [
            {
                "port": port,
                "status": "closed",
                "service": None,
                "banner": None
            }
            for port in ports
        ]
    }

    check_mocked_post(
        TCP_SCAN_URL,
        TCP_TARGET,
        {
            "host": IP,
            "ports": ports,
            "timeout": 5.0
        },
        expected,
        IP,
        ports,
        5.0
    )


def api62():
    check_missing_body(
        TCP_SCAN_URL,
        TCP_TARGET
    )


# ==================== NETWORK HISTORY ENDPOINT ====================

def api63():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(NETWORK_HISTORY_URL),
                []
            )


def api64():
    with temporary_database() as db_path:
        scan_id = insert_network_scan(db_path)

        expected = [
            {
                "id": scan_id,
                "timestamp": STAMP,
                "subnet": SUBNET,
                "max_workers": 20,
                "timeout": 1.0
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(NETWORK_HISTORY_URL),
                expected
            )


def api65():
    with temporary_database() as db_path:
        first_id = insert_network_scan(
            db_path,
            timestamp=STAMP
        )

        second_id = insert_network_scan(
            db_path,
            timestamp=LATER_STAMP
        )

        third_id = insert_network_scan(
            db_path,
            timestamp=STAMP
        )

        with api_client(db_path) as client:
            response = client.get(NETWORK_HISTORY_URL)

            assert response.status_code == 200

            ids = [row["id"] for row in response.json()]

            assert ids == [
                second_id,
                third_id,
                first_id
            ]


def api66():
    check_history_limit(
        NETWORK_HISTORY_URL,
        insert_network_scan,
        amount=101,
        expected_count=100
    )


def api67():
    check_history_limit(
        NETWORK_HISTORY_URL,
        insert_network_scan,
        amount=3,
        expected_count=1,
        limit=1
    )


def api68():
    check_history_limit(
        NETWORK_HISTORY_URL,
        insert_network_scan,
        amount=501,
        expected_count=500,
        limit=500
    )


def api69():
    for limit in (0, -1, 501):
        check_invalid_query(
            NETWORK_HISTORY_URL,
            {"limit": limit},
            "limit"
        )


def api70():
    for limit in ("hello", 1.5):
        check_invalid_query(
            NETWORK_HISTORY_URL,
            {"limit": limit},
            "limit"
        )


# ==================== NETWORK SCAN DETAILS ====================

def api71():
    with temporary_database() as db_path:
        scan_id = insert_network_scan(db_path)

        host_id = insert_host(db_path)

        insert_network_scan_host(
            db_path,
            scan_id,
            host_id
        )

        expected = [
            {
                "host_id": host_id,
                "ip_address": IP,
                "hostname": HOST,
                "rtt": 10.0,
                "mac": None,
                "discovery_method": "ICMP"
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{NETWORK_HISTORY_URL}/{scan_id}"
                ),
                expected
            )


def api72():
    with temporary_database() as db_path:
        scan_id = insert_network_scan(db_path)

        first_id = insert_host(db_path, IP, None)

        second_id = insert_host(
            db_path,
            SECOND_IP,
            SECOND_HOST
        )

        insert_network_scan_host(
            db_path,
            scan_id,
            second_id,
            rtt=None,
            mac="00:11:22:33:44:55",
            discovery_method="ARP"
        )

        insert_network_scan_host(
            db_path,
            scan_id,
            first_id,
            rtt=10.0,
            discovery_method="ICMP"
        )

        expected = [
            {
                "host_id": first_id,
                "ip_address": IP,
                "hostname": None,
                "rtt": 10.0,
                "mac": None,
                "discovery_method": "ICMP"
            },
            {
                "host_id": second_id,
                "ip_address": SECOND_IP,
                "hostname": SECOND_HOST,
                "rtt": None,
                "mac": "00:11:22:33:44:55",
                "discovery_method": "ARP"
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{NETWORK_HISTORY_URL}/{scan_id}"
                ),
                expected
            )


def api73():
    with temporary_database() as db_path:
        scan_id = insert_network_scan(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{NETWORK_HISTORY_URL}/{scan_id}"
                ),
                []
            )


def api74():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{NETWORK_HISTORY_URL}/999999"
                ),
                []
            )


def api75():
    for scan_id in (0, -1):
        check_invalid_path(
            f"{NETWORK_HISTORY_URL}/{scan_id}",
            "scan_id"
        )


def api76():
    for scan_id in ("hello", "1.5"):
        check_invalid_path(
            f"{NETWORK_HISTORY_URL}/{scan_id}",
            "scan_id"
        )


# ==================== TCP HISTORY ENDPOINT ====================

def api77():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get(
                    TCP_HISTORY_URL,
                    params={"host_id": host_id}
                ),
                []
            )


def api78():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        scan_id = insert_tcp_scan(db_path, host_id)

        expected = [
            {
                "id": scan_id,
                "host_id": host_id,
                "timestamp": STAMP,
                "timeout": 2.0
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    TCP_HISTORY_URL,
                    params={"host_id": host_id}
                ),
                expected
            )


def api79():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        first_id = insert_tcp_scan(
            db_path,
            host_id,
            timestamp=STAMP
        )

        second_id = insert_tcp_scan(
            db_path,
            host_id,
            timestamp=LATER_STAMP
        )

        third_id = insert_tcp_scan(
            db_path,
            host_id,
            timestamp=STAMP
        )

        with api_client(db_path) as client:
            response = client.get(
                TCP_HISTORY_URL,
                params={"host_id": host_id}
            )

            assert response.status_code == 200

            ids = [row["id"] for row in response.json()]

            assert ids == [
                second_id,
                third_id,
                first_id
            ]


def api80():
    check_history_limit(
        TCP_HISTORY_URL,
        insert_tcp_scan,
        amount=101,
        expected_count=100,
        requires_host=True
    )


def api81():
    check_history_limit(
        TCP_HISTORY_URL,
        insert_tcp_scan,
        amount=3,
        expected_count=1,
        limit=1,
        requires_host=True
    )


def api82():
    check_history_limit(
        TCP_HISTORY_URL,
        insert_tcp_scan,
        amount=501,
        expected_count=500,
        limit=500,
        requires_host=True
    )


def api83():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(
                    TCP_HISTORY_URL,
                    params={"host_id": 999999}
                ),
                []
            )


def api84():
    check_invalid_query(
        TCP_HISTORY_URL,
        {},
        "host_id"
    )


def api85():
    for host_id in (0, -1, "hello", 1.5):
        check_invalid_query(
            TCP_HISTORY_URL,
            {"host_id": host_id},
            "host_id"
        )


def api86():
    for limit in (0, -1, 501, "hello", 1.5):
        check_invalid_query(
            TCP_HISTORY_URL,
            {
                "host_id": 1,
                "limit": limit
            },
            "limit"
        )


# ==================== TCP SCAN DETAILS ====================

def api87():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        scan_id = insert_tcp_scan(db_path, host_id)

        result_id = insert_tcp_result(
            db_path,
            scan_id,
            port=22,
            status="open",
            banner="SSH-2.0-OpenSSH"
        )

        expected = [
            {
                "id": result_id,
                "tcp_scan_id": scan_id,
                "port": 22,
                "status": "open",
                "banner": "SSH-2.0-OpenSSH",
                "service": "ssh"
            }
        ]
        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{TCP_HISTORY_URL}/{scan_id}"
                ),
                expected
            )


def api88():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        scan_id = insert_tcp_scan(db_path, host_id)

        first_id = insert_tcp_result(
            db_path,
            scan_id,
            port=443,
            status="closed",
            banner=None
        )

        second_id = insert_tcp_result(
            db_path,
            scan_id,
            port=22,
            status="open",
            banner="SSH-2.0-OpenSSH"
        )

        expected = [
            {
                "id": first_id,
                "tcp_scan_id": scan_id,
                "port": 443,
                "status": "closed",
                "banner": None,
                "service": None
            },
            {
                "id": second_id,
                "tcp_scan_id": scan_id,
                "port": 22,
                "status": "open",
                "banner": "SSH-2.0-OpenSSH",
                "service": "ssh"
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{TCP_HISTORY_URL}/{scan_id}"
                ),
                expected
            )


def api89():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        scan_id = insert_tcp_scan(db_path, host_id)

        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{TCP_HISTORY_URL}/{scan_id}"
                ),
                []
            )


def api90():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(
                    f"{TCP_HISTORY_URL}/999999"
                ),
                []
            )


def api91():
    for scan_id in (0, -1):
        check_invalid_path(
            f"{TCP_HISTORY_URL}/{scan_id}",
            "scan_id"
        )


def api92():
    for scan_id in ("hello", "1.5"):
        check_invalid_path(
            f"{TCP_HISTORY_URL}/{scan_id}",
            "scan_id"
        )


# ==================== ACTIVE ALERTS ENDPOINT ====================

def api93():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get("/alerts/active"),
                []
            )


def api94():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        alert_id = insert_alert(
            db_path,
            host_id
        )

        expected = [
            {
                "id": alert_id,
                "host_id": host_id,
                "alert_type": "HOST_UNREACHABLE",
                "severity": "CRITICAL",
                "triggered_at": STAMP,
                "acknowledged_at": None
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get("/alerts/active"),
                expected
            )


def api95():
    with temporary_database() as db_path:
        first_host = insert_host(db_path)

        second_host = insert_host(
            db_path,
            SECOND_IP,
            SECOND_HOST
        )

        insert_alert(
            db_path,
            first_host,
            resolved_at=LATER_STAMP
        )

        first_active = insert_alert(
            db_path,
            first_host
        )

        second_active = insert_alert(
            db_path,
            second_host,
            triggered_at=LATER_STAMP
        )

        with api_client(db_path) as client:
            response = client.get("/alerts/active")

            assert response.status_code == 200

            alerts = response.json()

            assert len(alerts) == 2

            assert [
                alert["id"] for alert in alerts
            ] == [
                second_active,
                first_active
            ]

            for alert in alerts:
                assert "resolved_at" not in alert


# ==================== ALERT HISTORY ENDPOINT ====================

def api96():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            check_response(
                client.get(
                    ALERT_HISTORY_URL,
                    params={"host_id": host_id}
                ),
                []
            )


def api97():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        alert_id = insert_alert(db_path, host_id)

        expected = [
            {
                "id": alert_id,
                "host_id": host_id,
                "alert_type": "HOST_UNREACHABLE",
                "severity": "CRITICAL",
                "triggered_at": STAMP,
                "resolved_at": None,
                "acknowledged_at": None
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    ALERT_HISTORY_URL,
                    params={"host_id": host_id}
                ),
                expected
            )


def api98():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        alert_id = insert_alert(
            db_path,
            host_id,
            resolved_at=LATER_STAMP
        )

        expected = [
            {
                "id": alert_id,
                "host_id": host_id,
                "alert_type": "HOST_UNREACHABLE",
                "severity": "CRITICAL",
                "triggered_at": STAMP,
                "resolved_at": LATER_STAMP,
                "acknowledged_at": None
            }
        ]

        with api_client(db_path) as client:
            check_response(
                client.get(
                    ALERT_HISTORY_URL,
                    params={"host_id": host_id}
                ),
                expected
            )


def api99():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        second_host_id = insert_host(
            db_path,
            SECOND_IP,
            SECOND_HOST
        )

        first_id = insert_alert(
            db_path,
            host_id,
            triggered_at=STAMP,
            resolved_at=LATER_STAMP
        )

        second_id = insert_alert(
            db_path,
            host_id,
            triggered_at=LATER_STAMP
        )

        insert_alert(
            db_path,
            second_host_id
        )

        with api_client(db_path) as client:
            response = client.get(
                ALERT_HISTORY_URL,
                params={"host_id": host_id}
            )

            assert response.status_code == 200

            alerts = response.json()

            assert len(alerts) == 2

            assert [
                alert["id"] for alert in alerts
            ] == [
                second_id,
                first_id
            ]

            assert all(
                alert["host_id"] == host_id
                for alert in alerts
            )


def api100():
    def insert_resolved_alert(db_path, host_id):
        return insert_alert(
            db_path,
            host_id,
            resolved_at=LATER_STAMP
        )

    check_history_limit(
        ALERT_HISTORY_URL,
        insert_resolved_alert,
        amount=101,
        expected_count=100,
        requires_host=True
    )


def api101():
    def insert_resolved_alert(db_path, host_id):
        return insert_alert(
            db_path,
            host_id,
            resolved_at=LATER_STAMP
        )

    check_history_limit(
        ALERT_HISTORY_URL,
        insert_resolved_alert,
        amount=3,
        expected_count=1,
        limit=1,
        requires_host=True
    )


def api102():
    def insert_resolved_alert(db_path, host_id):
        return insert_alert(
            db_path,
            host_id,
            resolved_at=LATER_STAMP
        )

    check_history_limit(
        ALERT_HISTORY_URL,
        insert_resolved_alert,
        amount=501,
        expected_count=500,
        limit=500,
        requires_host=True
    )


def api103():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            check_response(
                client.get(
                    ALERT_HISTORY_URL,
                    params={"host_id": 999999}
                ),
                []
            )


def api104():
    check_invalid_query(
        ALERT_HISTORY_URL,
        {},
        "host_id"
    )

    for host_id in (0, -1, "hello", 1.5):
        check_invalid_query(
            ALERT_HISTORY_URL,
            {"host_id": host_id},
            "host_id"
        )


def api105():
    for limit in (0, -1, 501, "hello", 1.5):
        check_invalid_query(
            ALERT_HISTORY_URL,
            {
                "host_id": 1,
                "limit": limit
            },
            "limit"
        )


# ==================== HOST STATUS REGRESSION (14.23) ====================

def api106():
    with temporary_database() as db_path:
        insert_host(db_path)
        with api_client(db_path) as client:
            response = client.get("/hosts")
            assert response.status_code == 200
            assert response.json()[0]["reachability"] == "UNKNOWN"
            assert response.json()[0]["severity"] is None


def api107():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_measurements(db_path, host_id, 1)
        with api_client(db_path) as client:
            response = client.get("/hosts")
            assert response.status_code == 200
            assert response.json()[0]["reachability"] == "ONLINE"


def api108():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        with closing(get_connection(db_path)) as connection:
            save_icmp_statistics(connection, host_id, STAMP, UNREACHABLE_STATS.copy())
            connection.commit()
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["reachability"] == "OFFLINE"


def api109():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        with closing(get_connection(db_path)) as connection:
            save_icmp_statistics(connection, host_id, STAMP, UNREACHABLE_STATS.copy())
            save_icmp_statistics(connection, host_id, LATER_STAMP, STATS.copy())
            connection.commit()
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["reachability"] == "ONLINE"


def api110():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        with closing(get_connection(db_path)) as connection:
            save_icmp_statistics(connection, host_id, STAMP, STATS.copy())
            save_icmp_statistics(connection, host_id, STAMP, UNREACHABLE_STATS.copy())
            connection.commit()
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["reachability"] == "OFFLINE"


def api111():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_alert(db_path, host_id, alert_type="HIGH_LATENCY", severity="WARNING")
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["severity"] == "WARNING"


def api112():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_alert(db_path, host_id)
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["severity"] == "CRITICAL"


def api113():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_alert(db_path, host_id)
        insert_alert(db_path, host_id, alert_type="HIGH_LATENCY", severity="WARNING")
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["severity"] == "CRITICAL"


def api114():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_alert(db_path, host_id, resolved_at=LATER_STAMP)
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            assert response.json()["severity"] is None


def api115():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_host(db_path, SECOND_IP, SECOND_HOST)
        insert_measurements(db_path, host_id, 1)
        insert_alert(db_path, host_id, alert_type="HIGH_LATENCY", severity="WARNING")
        with api_client(db_path) as client:
            response = client.get("/hosts")
            assert response.status_code == 200
            hosts = {host["ip_address"]: host for host in response.json()}
            assert len(hosts) == 2
            assert hosts[IP]["reachability"] == "ONLINE"
            assert hosts[IP]["severity"] == "WARNING"
            assert hosts[SECOND_IP]["reachability"] == "UNKNOWN"
            assert hosts[SECOND_IP]["severity"] is None


# ==================== HOST MANAGEMENT (14.24) ====================

def api116():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.post(
                "/hosts",
                json={
                    "ip_address": IP,
                    "hostname": HOST
                }
            )

            assert response.status_code == 201

            host = response.json()

            assert host["id"] > 0
            assert host["ip_address"] == IP
            assert host["hostname"] == HOST
            assert host["reachability"] == "UNKNOWN"
            assert host["severity"] is None

            assert client.get(
                f"/hosts/{IP}"
            ).json() == host


def api117():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.post(
                "/hosts",
                json={"ip_address": IP}
            )

            assert response.status_code == 201
            assert response.json()["hostname"] is None


def api118():
    with temporary_database() as db_path:
        insert_host(db_path)

        with api_client(db_path) as client:
            response = client.post(
                "/hosts",
                json={
                    "ip_address": IP,
                    "hostname": "Duplicate"
                }
            )

            assert response.status_code == 409
            assert response.json()["detail"] == (
                "Host already exists"
            )

            hosts = client.get("/hosts").json()

            assert len(hosts) == 1
            assert hosts[0]["hostname"] == HOST


def api119():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.post(
                "/hosts",
                json={"ip_address": "999.999.999.999"}
            )

            assert response.status_code == 422
            assert client.get("/hosts").json() == []


def api120():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.post(
                "/hosts",
                json={
                    "ip_address": IP,
                    "hostname": IP
                }
            )

            assert response.status_code == 201
            assert response.json()["hostname"] is None
            assert client.get(
                f"/hosts/{IP}"
            ).json()["hostname"] is None

def api121():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        with api_client(db_path) as client:
            response = client.patch(
                f"/hosts/{IP}",
                json={"hostname": "Updated-Host"}
            )

            assert response.status_code == 200
            assert response.json()["id"] == host_id
            assert response.json()["hostname"] == "Updated-Host"

            assert client.get(
                f"/hosts/{IP}"
            ).json()["hostname"] == "Updated-Host"


def api122():
    with temporary_database() as db_path:
        insert_host(db_path)

        with api_client(db_path) as client:
            response = client.patch(
                f"/hosts/{IP}",
                json={"hostname": None}
            )

            assert response.status_code == 200
            assert response.json()["hostname"] is None

            assert client.get(
                f"/hosts/{IP}"
            ).json()["hostname"] is None


def api123():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.patch(
                f"/hosts/{UNKNOWN_IP}",
                json={"hostname": "Updated-Host"}
            )

            assert response.status_code == 404
            assert response.json()["detail"] == "Host not found"


def api124():
    with temporary_database() as db_path:
        insert_host(db_path)

        with api_client(db_path) as client:
            response = client.patch(
                f"/hosts/{IP}",
                json={}
            )

            assert response.status_code == 422

            assert client.get(
                f"/hosts/{IP}"
            ).json()["hostname"] == HOST


def api125():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id)

        insert_alert(
            db_path,
            host_id,
            alert_type="HIGH_LATENCY",
            severity="WARNING"
        )

        with api_client(db_path) as client:
            response = client.patch(
                f"/hosts/{IP}",
                json={"hostname": "Updated-Host"}
            )

            assert response.status_code == 200

            host = response.json()

            assert host["id"] == host_id
            assert host["hostname"] == "Updated-Host"
            assert host["reachability"] == "ONLINE"
            assert host["severity"] == "WARNING"

def api126():
    with temporary_database() as db_path:
        insert_host(db_path)

        with api_client(db_path) as client:
            response = client.delete(f"/hosts/{IP}")

            assert response.status_code == 204
            assert response.content == b""

            assert client.get(
                f"/hosts/{IP}"
            ).status_code == 404

            assert client.get("/hosts").json() == []

        with closing(get_connection(db_path)) as connection:
            assert connection.execute(
                "SELECT COUNT(*) FROM hosts;"
            ).fetchone()[0] == 0


def api127():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            response = client.delete(
                f"/hosts/{UNKNOWN_IP}"
            )

            assert response.status_code == 404
            assert response.json()["detail"] == "Host not found"


def api128():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)

        insert_measurements(db_path, host_id)

        with api_client(db_path) as client:
            response = client.delete(f"/hosts/{IP}")

            assert response.status_code == 409
            assert response.json()["detail"] == (
                "Host has dependent records"
            )

            assert client.get(
                f"/hosts/{IP}"
            ).status_code == 200

        with closing(get_connection(db_path)) as connection:
            assert len(
                get_icmp_history(connection, host_id)
            ) == 3


def api129():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        with api_client(db_path) as client:
            for hostname in (None, HOST):
                jobs = [{
                    "id": f"monitoring_{IP}",
                    "host_id": host_id,
                    "ip_address": IP,
                    "hostname": hostname,
                    "interval": 60,
                    "paused": False,
                    "last_run_time": None,
                    "next_run_time": None
                }]
                with patch("api.routers.hosts.get_monitoring_jobs", return_value=jobs):
                    response = client.delete(f"/hosts/{IP}")
                assert response.status_code == 409
                assert response.json()["detail"] == "Host has associated monitoring jobs"
                assert client.get(f"/hosts/{IP}").status_code == 200


def api130():
    with temporary_database() as db_path:
        insert_host(db_path)
        second_id = insert_host(db_path, SECOND_IP, SECOND_HOST)
        jobs = [{
            "id": f"monitoring_{SECOND_IP}",
            "host_id": second_id,
            "ip_address": SECOND_IP,
            "hostname": SECOND_HOST,
            "interval": 60,
            "paused": False,
            "last_run_time": None,
            "next_run_time": None
        }]
        with api_client(db_path) as client:
            with patch("api.routers.hosts.get_monitoring_jobs", return_value=jobs):
                response = client.delete(f"/hosts/{IP}")
            assert response.status_code == 204
            assert client.get(f"/hosts/{IP}").status_code == 404
            assert client.get(f"/hosts/{SECOND_IP}").status_code == 200
            assert len(client.get("/hosts").json()) == 1

# ==================== SCHEDULER INTEGRATION (14.25) ====================


def create_scheduler_job(client, ip=IP, interval=60):
    response = client.post("/scheduler/jobs", json={
        "hostname": ip,
        "interval": interval
    })
    assert response.status_code == 200, response.text
    return response.json()


def api131():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            create_scheduler_job(client)
            response = client.post(f"/scheduler/jobs/{IP}/pause")
            assert response.status_code == 200
            assert response.json()["paused"] is True
            response = client.delete(f"/hosts/{IP}")
            assert response.status_code == 409
            assert response.json()["detail"] == "Host has associated monitoring jobs"
            assert client.get(f"/hosts/{IP}").status_code == 200


def api132():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            create_scheduler_job(client)
            assert client.delete(f"/scheduler/jobs/{IP}").status_code == 200
            assert client.delete(f"/hosts/{IP}").status_code == 204
            assert client.get(f"/hosts/{IP}").status_code == 404
            check_response(client.get("/scheduler/jobs"), [])


def api133():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            job = create_scheduler_job(client)
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            host = response.json()
            assert host["id"] == job["host_id"]
            assert host["ip_address"] == job["ip_address"] == IP
            assert host["hostname"] is None
            assert host["reachability"] == "UNKNOWN"
            assert host["severity"] is None


def api134():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        with api_client(db_path) as client:
            job = create_scheduler_job(client)
            assert job["host_id"] == host_id
            assert job["hostname"] == HOST
            response = client.get("/hosts")
            assert response.status_code == 200
            hosts = response.json()
            assert len(hosts) == 1
            assert hosts[0]["id"] == host_id
            assert hosts[0]["hostname"] == HOST


def api135():
    with temporary_database() as db_path:
        insert_host(db_path)
        with api_client(db_path) as client:
            original = create_scheduler_job(client)
            response = client.patch(f"/hosts/{IP}", json={"hostname": "Renamed-Host"})
            assert response.status_code == 200
            response = client.get("/scheduler/jobs")
            assert response.status_code == 200
            jobs = response.json()
            assert len(jobs) == 1
            job = jobs[0]
            assert job["id"] == original["id"]
            assert job["host_id"] == original["host_id"]
            assert job["ip_address"] == IP
            assert job["hostname"] == "Renamed-Host"
            assert client.delete(f"/hosts/{IP}").status_code == 409


def api136():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            original = create_scheduler_job(client, interval=120)
            response = client.post(f"/scheduler/jobs/{IP}/pause")
            assert response.status_code == 200
        with api_client(db_path) as client:
            response = client.get("/scheduler/jobs")
            assert response.status_code == 200
            jobs = response.json()
            assert len(jobs) == 1
            job = jobs[0]
            assert job["id"] == original["id"]
            assert job["host_id"] == original["host_id"]
            assert job["interval"] == 120
            assert job["paused"] is True
            assert job["next_run_time"] is None
            assert client.delete(f"/hosts/{IP}").status_code == 409


def api137():
    with temporary_database() as db_path:
        insert_host(db_path)
        second_id = insert_host(db_path, SECOND_IP, SECOND_HOST)
        with api_client(db_path) as client:
            create_scheduler_job(client, SECOND_IP)
            assert client.delete(f"/hosts/{IP}").status_code == 204
            response = client.get("/scheduler/jobs")
            assert response.status_code == 200
            jobs = response.json()
            assert len(jobs) == 1
            assert jobs[0]["host_id"] == second_id
            assert jobs[0]["ip_address"] == SECOND_IP
            assert client.get(f"/hosts/{SECOND_IP}").status_code == 200


def api138():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_measurements(db_path, host_id, amount=3)
        with api_client(db_path) as client:
            create_scheduler_job(client)
            assert client.delete(f"/scheduler/jobs/{IP}").status_code == 200
            response = client.delete(f"/hosts/{IP}")
            assert response.status_code == 409
            assert response.json()["detail"] == "Host has dependent records"
        with closing(get_connection(db_path)) as connection:
            assert len(get_icmp_history(connection, host_id)) == 3


def api139():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with patch("netwatch.scheduler.resolve_hostname", return_value=[]):
                response = client.post("/scheduler/jobs", json={
                    "hostname": "invalid.local",
                    "interval": 60
                })
            assert response.status_code == 400
            check_response(client.get("/scheduler/jobs"), [])
            check_response(client.get("/hosts"), [])


def api140():
    with temporary_database() as db_path:
        host_id = insert_host(db_path)
        insert_measurements(db_path, host_id, amount=3)
        with closing(get_connection(db_path)) as connection:
            original_history = get_icmp_history(connection, host_id)
        with api_client(db_path) as client:
            response = client.get(f"/hosts/{IP}")
            assert response.status_code == 200
            original_host = response.json()
            create_scheduler_job(client)
            assert client.patch(f"/scheduler/jobs/{IP}", json={"interval": 120}).status_code == 200
            assert client.post(f"/scheduler/jobs/{IP}/pause").status_code == 200
            assert client.post(f"/scheduler/jobs/{IP}/resume").status_code == 200
            assert client.delete(f"/scheduler/jobs/{IP}").status_code == 200
            check_response(client.get(f"/hosts/{IP}"), original_host)
        with closing(get_connection(db_path)) as connection:
            assert get_icmp_history(connection, host_id) == original_history


# ==================== TEST RUNNER ====================

TESTS = [
    (api01, "Health Endpoint"),

    (api02, "Empty Hosts List"),
    (api03, "Single Host List"),
    (api04, "Multiple Hosts Ordered List"),
    (api05, "Nullable Hostname List"),

    (api06, "Single Host Retrieval"),
    (api07, "Single Host Without Hostname"),
    (api08, "Host Not Found"),
    (api09, "Invalid IPv4 String"),
    (api10, "Invalid IPv4 Address"),
    (api11, "Unsupported IPv6 Address"),

    (api12, "Empty ICMP History"),
    (api13, "ICMP History Response Model"),
    (api14, "ICMP History Ordering"),
    (api15, "ICMP History Default Limit"),
    (api16, "ICMP History Custom Limit"),
    (api17, "ICMP History Maximum Limit"),
    (api18, "Unknown Host ICMP History"),
    (api19, "Missing Host ID"),
    (api20, "Invalid Host ID"),
    (api21, "ICMP History Invalid Minimum Limit"),
    (api22, "ICMP History Invalid Maximum Limit"),
    (api23, "ICMP History Invalid Limit Type"),

    (api24, "Successful ICMP Monitoring"),
    (api25, "ICMP Monitoring DNS Failure"),
    (api26, "ICMP Monitoring Total Packet Loss"),
    (api27, "ICMP Monitoring Missing Hostname"),
    (api28, "ICMP Monitoring Empty Hostname"),
    (api29, "ICMP Monitoring Null Hostname"),
    (api30, "ICMP Monitoring Invalid Hostname Type"),
    (api31, "ICMP Monitoring Hostname Too Long"),
    (api32, "ICMP Monitoring Maximum Hostname Length"),
    (api33, "ICMP Monitoring Missing Request Body"),
    (api34, "ICMP Monitoring Persistence Integration"),
    (api35, "ICMP Monitoring DNS Failure Isolation"),

    (api36, "Local Discovery Default Parameters"),
    (api37, "Local Discovery Custom Parameters"),
    (api38, "Local Discovery Empty Results"),
    (api39, "Local Discovery Invalid Timeout"),
    (api40, "Local Discovery Invalid Workers"),
    (api41, "Local Discovery Maximum Parameters"),
    (api42, "Local Discovery Missing Body"),

    (api43, "Advanced Discovery Default Parameters"),
    (api44, "Advanced Discovery Custom Parameters"),
    (api45, "Advanced Discovery Empty Results"),
    (api46, "Advanced Discovery Invalid Timeout"),
    (api47, "Advanced Discovery Invalid Workers"),
    (api48, "Advanced Discovery Invalid Ports"),
    (api49, "Advanced Discovery Too Many Ports"),
    (api50, "Advanced Discovery Maximum Parameters"),
    (api51, "Advanced Discovery Empty TCP Ports"),

    (api52, "Successful TCP Scan"),
    (api53, "TCP Scan Custom Timeout"),
    (api54, "TCP Scan Missing Host"),
    (api55, "TCP Scan Invalid Host"),
    (api56, "TCP Scan Missing Ports"),
    (api57, "TCP Scan Empty Ports"),
    (api58, "TCP Scan Invalid Ports"),
    (api59, "TCP Scan Too Many Ports"),
    (api60, "TCP Scan Invalid Timeout"),
    (api61, "TCP Scan Maximum Parameters"),
    (api62, "TCP Scan Missing Body"),

    (api63, "Empty Network History"),
    (api64, "Network History Response Model"),
    (api65, "Network History Ordering"),
    (api66, "Network History Default Limit"),
    (api67, "Network History Custom Limit"),
    (api68, "Network History Maximum Limit"),
    (api69, "Network History Invalid Limit Range"),
    (api70, "Network History Invalid Limit Type"),

    (api71, "Network Scan Host Response"),
    (api72, "Network Scan Multiple Hosts"),
    (api73, "Network Scan Without Hosts"),
    (api74, "Unknown Network Scan"),
    (api75, "Network Scan Invalid ID Range"),
    (api76, "Network Scan Invalid ID Type"),

    (api77, "Empty TCP History"),
    (api78, "TCP History Response Model"),
    (api79, "TCP History Ordering"),
    (api80, "TCP History Default Limit"),
    (api81, "TCP History Custom Limit"),
    (api82, "TCP History Maximum Limit"),
    (api83, "Unknown Host TCP History"),
    (api84, "TCP History Missing Host ID"),
    (api85, "TCP History Invalid Host ID"),
    (api86, "TCP History Invalid Limit"),

    (api87, "TCP Scan Result Response"),
    (api88, "TCP Scan Multiple Results"),
    (api89, "TCP Scan Without Results"),
    (api90, "Unknown TCP Scan"),
    (api91, "TCP Scan Invalid ID Range"),
    (api92, "TCP Scan Invalid ID Type"),

    (api93, "Empty Active Alerts"),
    (api94, "Active Alert Response Model"),
    (api95, "Active Alerts Filtering and Ordering"),

    (api96, "Empty Alert History"),
    (api97, "Active Alert History Response"),
    (api98, "Resolved Alert History Response"),
    (api99, "Alert History Filtering and Ordering"),
    (api100, "Alert History Default Limit"),
    (api101, "Alert History Custom Limit"),
    (api102, "Alert History Maximum Limit"),
    (api103, "Unknown Host Alert History"),
    (api104, "Alert History Invalid Host ID"),
    (api105, "Alert History Invalid Limit"),

    (api106, "Unknown Host Status"),
    (api107, "Online Host Status"),
    (api108, "Offline Host Status"),
    (api109, "Latest Measurement Status"),
    (api110, "Measurement Timestamp Tie Break"),
    (api111, "Warning Host Severity"),
    (api112, "Critical Host Severity"),
    (api113, "Critical Severity Priority"),
    (api114, "Resolved Alert Exclusion"),
    (api115, "Host Status Isolation"),

    (api116, "Manual Host Creation"),
    (api117, "Manual Host Without Hostname"),
    (api118, "Duplicate Host Rejection"),
    (api119, "Invalid Host IPv4 Address"),
    (api120, "Host Creation Hostname Normalization"),

    (api121, "Host Name Update"),
    (api122, "Host Name Removal"),
    (api123, "Unknown Host Update"),
    (api124, "Missing Hostname Update Field"),
    (api125, "Host Update Status Preservation"),

    (api126, "Host Deletion and Persistence"),
    (api127, "Unknown Host Deletion"),
    (api128, "Host Deletion History Protection"),
    (api129, "Host Deletion Monitoring Job Protection"),
    (api130, "Host Deletion With Unrelated Monitoring Job"),

    (api131, "Paused Monitoring Job Host Protection"),
    (api132, "Host Removal After Monitoring Job Removal"),
    (api133, "Automatic Host Registration"),
    (api134, "Existing Host Preservation"),
    (api135, "Monitoring Job Hostname Synchronization"),
    (api136, "Host Protection After Backend Restart"),
    (api137, "Unrelated Monitoring Job Isolation"),
    (api138, "Historical Data Deletion Protection"),
    (api139, "Scheduler DNS Failure Isolation"),
    (api140, "Scheduler Host Status and History Preservation"),
    ]


def main():
    if not __debug__:
        raise RuntimeError("Run tests without Python optimization (-O)")

    for number, (test, name) in enumerate(
        TESTS,
        start=1
    ):
        test()

        print(
            f"Test API-{number:02d} "
            f"{name} - PASSED"
        )

    print()
    print("=" * 60)
    print(f"ALL {len(TESTS)} API TESTS PASSED")
    print("=" * 60)


if __name__ == "__main__":
    main()
