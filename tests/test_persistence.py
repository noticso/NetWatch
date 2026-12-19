from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from netwatch.database import (
    initialize_database,
    get_connection,
    get_hosts,
    get_icmp_history,
    get_network_scans,
    get_network_scan_hosts,
    get_tcp_scans,
    get_tcp_scan_results,
    get_alert_state,
    get_active_alerts,
    get_alert_history,
)

from netwatch.persistence import (
    monitor_and_save,
    discover_and_save,
    scan_and_save
)
from netwatch.alerts import process_alerts

# ============================================================
# CONSTANTS
# ============================================================

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "data" / "schema.sql"

IP = "192.168.1.1"
HOST = "router.local"
SUBNET = "192.168.1.0/24"
MODULE = "netwatch.persistence"

STATISTICS = {
    "packets_sent": 4,
    "packets_received": 3,
    "packets_lost": 1,
    "packet_loss": 25.0,
    "rtt_min": 10.0,
    "rtt_max": 20.0,
    "rtt_avg": 15.0
}

HOSTS = [
    {"ip": IP, "rtt": 12.5},
    {"ip": "192.168.1.5", "rtt": 20.0}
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
            "port": 80,
            "status": "closed",
            "service": None,
            "banner": None
        }
    ]
}


# ============================================================
# HELPERS
# ============================================================

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, str(SCHEMA_PATH))
        yield db_path


@contextmanager
def read_database(db_path):
    connection = get_connection(db_path)
    try:
        yield connection
    finally:
        connection.close()

def alert_statistics(rtt_avg=150.0):
    return {
        "packets_sent": 4,
        "packets_received": 4,
        "packets_lost": 0,
        "packet_loss": 0.0,
        "rtt_min": rtt_avg - 5,
        "rtt_max": rtt_avg + 5,
        "rtt_avg": rtt_avg
    }


def simulate_monitoring(db_path, rtt_avg=150.0, cycles=1):
    stats = alert_statistics(rtt_avg)

    with patch(
        "netwatch.persistence.resolve_hostname",
        return_value=["8.8.8.8"]
    ), patch(
        "netwatch.persistence.measure_statistics",
        return_value=stats
    ):
        for _ in range(cycles):
            assert monitor_and_save(
                db_path, "google.com"
            ) == stats


def get_test_host_id(connection):
    hosts = get_hosts(connection)
    assert len(hosts) == 1
    return hosts[0]["id"]
# ============================================================
# INT-01 — ICMP Persistence
# ============================================================

def int01():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.resolve_hostname", return_value=[IP]), \
             patch(f"{MODULE}.measure_statistics", return_value=STATISTICS) as measure:

            result = monitor_and_save(db_path, HOST)

            measure.assert_called_once_with(IP)

        assert result == STATISTICS, \
            "Returned statistics must match measured statistics"

        with read_database(db_path) as connection:
            hosts = get_hosts(connection)

            assert len(hosts) == 1, \
                "Exactly one host must be saved"

            assert hosts[0]["ip_address"] == IP, \
                "Incorrect saved IP address"

            assert hosts[0]["hostname"] == HOST, \
                "Incorrect saved hostname"

            history = get_icmp_history(connection, hosts[0]["id"])

            assert len(history) == 1, \
                "Exactly one ICMP measurement must be saved"

            for key, value in STATISTICS.items():
                assert history[0][key] == value, \
                    f"Incorrect saved value for {key}"


# ============================================================
# INT-02 — Invalid Hostname
# ============================================================

def int02():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.resolve_hostname", return_value=[]), \
             patch(f"{MODULE}.measure_statistics") as measure, \
             patch(f"{MODULE}.database_transaction") as connect:

            result = monitor_and_save(db_path, "invalid.local")

            assert result is None, \
                "Unresolved hostname must return None"

            measure.assert_not_called()
            connect.assert_not_called()

        with read_database(db_path) as connection:
            assert get_hosts(connection) == [], \
                "No host must be saved after failed DNS resolution"


# ============================================================
# INT-03 — Network Scan Persistence
# ============================================================

def int03():
    with temporary_database() as db_path:

        with (
            patch(
                f"{MODULE}.discover_hosts",
                return_value=HOSTS
            ) as discover,
            patch(
                "netwatch.discovery.resolve_ip",
                return_value=None
            ),
            patch(
                "netwatch.discovery.identify_vendor",
                return_value=None
            )
        ):
            result = discover_and_save(
                db_path,
                SUBNET
            )

            discover.assert_called_once_with(
                SUBNET,
                1.0,
                20
            )

        expected = [
            {
                **host,
                "hostname": None,
                "vendor": None
            }
            for host in HOSTS
        ]

        assert result == expected, \
            "Returned hosts must match enriched hosts"

        with read_database(db_path) as connection:
            scans = get_network_scans(connection)

            assert len(scans) == 1, \
                "Exactly one network scan must be saved"

            assert scans[0]["subnet"] == SUBNET, \
                "Incorrect saved subnet"

            assert scans[0]["timeout"] == 1.0, \
                "Incorrect saved timeout"

            assert scans[0]["max_workers"] == 20, \
                "Incorrect saved worker count"

            hosts = get_network_scan_hosts(
                connection,
                scans[0]["id"]
            )

            actual = [
                {
                    "ip": host["ip_address"],
                    "rtt": host["rtt"]
                }
                for host in hosts
            ]

            assert actual == HOSTS, \
                "Saved hosts must match discovered hosts"

# ============================================================
# INT-04 — Empty Network Scan
# ============================================================

def int04():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.discover_hosts", return_value=[]):
            result = discover_and_save(db_path, SUBNET)

        assert result == [], \
            "Empty network scan must return an empty list"

        with read_database(db_path) as connection:
            scans = get_network_scans(connection)

            assert len(scans) == 1, \
                "Empty network scan must still be saved"

            assert get_network_scan_hosts(connection, scans[0]["id"]) == [], \
                "Empty network scan must not contain hosts"


# ============================================================
# INT-05 — Invalid Subnet
# ============================================================

def int05():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.discover_hosts") as discover, \
             patch(f"{MODULE}.database_transaction") as connect:

            for subnet in ("invalid", "192.168.999.0/24", "10.0.0.0/8"):
                try:
                    discover_and_save(db_path, subnet)

                except ValueError as error:
                    assert str(error) == "Invalid or unsupported subnet", \
                        "Unexpected subnet validation message"

                else:
                    raise AssertionError(
                        f"Invalid or unsupported subnet accepted: {subnet}"
                    )

            discover.assert_not_called()
            connect.assert_not_called()

        with read_database(db_path) as connection:
            assert get_network_scans(connection) == [], \
                "Invalid network scans must not be saved"


# ============================================================
# INT-06 — TCP Scan Persistence
# ============================================================

def int06():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.scan_host", return_value=TCP_RESULTS) as scan:
            result = scan_and_save(db_path, IP, [22, 80])

            scan.assert_called_once_with(IP, [22, 80], 2.0)

        assert result == TCP_RESULTS, \
            "Returned TCP results must match scan results"

        with read_database(db_path) as connection:
            hosts = get_hosts(connection)

            assert len(hosts) == 1, \
                "Exactly one host must be saved"

            assert hosts[0]["ip_address"] == IP, \
                "Incorrect saved TCP host"

            scans = get_tcp_scans(connection, hosts[0]["id"])

            assert len(scans) == 1, \
                "Exactly one TCP scan must be saved"

            assert scans[0]["timeout"] == 2.0, \
                "Incorrect saved TCP timeout"

            results = get_tcp_scan_results(connection, scans[0]["id"])

            actual = [
                (result["port"], result["status"], result["banner"])
                for result in results
            ]

            expected = [
                (result["port"], result["status"], result["banner"])
                for result in TCP_RESULTS["ports"]
            ]

            assert actual == expected, \
                "Saved TCP results must match scanned ports"


# ============================================================
# INT-07 — Transaction Rollback
# ============================================================

def int07():
    with temporary_database() as db_path:
        with patch(f"{MODULE}.resolve_hostname", return_value=[IP]), \
             patch(f"{MODULE}.measure_statistics", return_value=STATISTICS), \
             patch(
                 f"{MODULE}.save_icmp_statistics",
                 side_effect=RuntimeError("Simulated database error")
             ):

            try:
                monitor_and_save(db_path, HOST)

            except RuntimeError as error:
                assert str(error) == "Simulated database error", \
                    "Original exception must be propagated"

            else:
                raise AssertionError(
                    "Persistence failure must propagate an exception"
                )

        with read_database(db_path) as connection:
            assert get_hosts(connection) == [], \
                "Failed transaction must remove the inserted host"

# INT-08 — Alert State Persistence

def int08():
    with temporary_database() as db_path:
        for expected_count in (1, 2):
            simulate_monitoring(db_path)

            with read_database(db_path) as connection:
                host_id = get_test_host_id(connection)

                state = get_alert_state(
                    connection, host_id, "HIGH_LATENCY"
                )

                assert state["state"] == "PENDING"
                assert state["failure_count"] == expected_count
                assert state["recovery_count"] == 0
                assert get_active_alerts(connection) == []


# INT-09 — Automatic Alert Trigger

def int09():
    with temporary_database() as db_path:
        simulate_monitoring(db_path, cycles=3)

        with read_database(db_path) as connection:
            host_id = get_test_host_id(connection)

            state = get_alert_state(
                connection, host_id, "HIGH_LATENCY"
            )

            assert state["state"] == "FIRING"
            assert state["failure_count"] == 0
            assert state["recovery_count"] == 0

            alerts = get_active_alerts(connection)

            assert len(alerts) == 1
            assert alerts[0]["host_id"] == host_id
            assert alerts[0]["alert_type"] == "HIGH_LATENCY"
            assert alerts[0]["severity"] == "WARNING"

            history = get_icmp_history(connection, host_id)

            assert len(history) == 3
            assert alerts[0]["triggered_at"] == history[0]["timestamp"]


# INT-10 — Alert Deduplication

def int10():
    with temporary_database() as db_path:
        simulate_monitoring(db_path, cycles=3)

        with read_database(db_path) as connection:
            original_alert = get_active_alerts(connection)[0]

        simulate_monitoring(db_path, cycles=5)

        with read_database(db_path) as connection:
            host_id = get_test_host_id(connection)

            assert get_active_alerts(connection) == [
                original_alert
            ]

            assert len(
                get_alert_history(connection, host_id)
            ) == 1

            assert len(
                get_icmp_history(connection, host_id)
            ) == 8


# INT-11 — Automatic Alert Resolution

def int11():
    with temporary_database() as db_path:
        simulate_monitoring(db_path, cycles=3)

        for expected_count in (1, 2):
            simulate_monitoring(db_path, rtt_avg=50.0)

            with read_database(db_path) as connection:
                host_id = get_test_host_id(connection)

                state = get_alert_state(
                    connection, host_id, "HIGH_LATENCY"
                )

                assert state["state"] == "FIRING"
                assert state["recovery_count"] == expected_count
                assert len(get_active_alerts(connection)) == 1

        simulate_monitoring(db_path, rtt_avg=50.0)

        with read_database(db_path) as connection:
            host_id = get_test_host_id(connection)

            state = get_alert_state(
                connection, host_id, "HIGH_LATENCY"
            )

            assert state["state"] == "NORMAL"
            assert state["failure_count"] == 0
            assert state["recovery_count"] == 0
            assert get_active_alerts(connection) == []

            history = get_alert_history(connection, host_id)
            statistics = get_icmp_history(connection, host_id)

            assert len(history) == 1
            assert len(statistics) == 6

            assert history[0]["resolved_at"] == (
                statistics[0]["timestamp"]
            )


# INT-12 — Alert Integration Rollback

def int12():
    with temporary_database() as db_path:
        simulate_monitoring(db_path, cycles=2)

        def failing_process_alerts(*args, **kwargs):
            events = process_alerts(*args, **kwargs)

            assert {
                "alert_type": "HIGH_LATENCY",
                "event": "TRIGGER"
            } in events

            raise RuntimeError("Simulated alert processing failure")

        with patch(
            "netwatch.persistence.process_alerts",
            side_effect=failing_process_alerts
        ):
            try:
                simulate_monitoring(db_path)

            except RuntimeError as error:
                assert str(error) == (
                    "Simulated alert processing failure"
                )
            else:
                raise AssertionError("Expected RuntimeError")

        with read_database(db_path) as connection:
            host_id = get_test_host_id(connection)

            state = get_alert_state(
                connection, host_id, "HIGH_LATENCY"
            )

            assert state["state"] == "PENDING"
            assert state["failure_count"] == 2
            assert state["recovery_count"] == 0

            assert get_active_alerts(connection) == []
            assert get_alert_history(connection, host_id) == []

            assert len(
                get_icmp_history(connection, host_id)
            ) == 2


def int13():
    with temporary_database() as db_path:
        with patch(
            f"{MODULE}.resolve_hostname",
            return_value=[IP]
        ), patch(
            f"{MODULE}.measure_statistics",
            return_value=STATISTICS
        ):
            result = monitor_and_save(db_path, IP)

        assert result == STATISTICS

        with read_database(db_path) as connection:
            hosts = get_hosts(connection)

            assert len(hosts) == 1
            assert hosts[0]["ip_address"] == IP
            assert hosts[0]["hostname"] is None

            history = get_icmp_history(
                connection,
                hosts[0]["id"]
            )

            assert len(history) == 1


def int14():
    with temporary_database() as db_path:
        with patch(
            f"{MODULE}.resolve_hostname",
            return_value=[IP]
        ), patch(
            f"{MODULE}.measure_statistics",
            return_value=STATISTICS
        ):
            monitor_and_save(db_path, HOST)
            monitor_and_save(db_path, IP)

        with read_database(db_path) as connection:
            hosts = get_hosts(connection)

            assert len(hosts) == 1
            assert hosts[0]["ip_address"] == IP
            assert hosts[0]["hostname"] == HOST

            history = get_icmp_history(
                connection,
                hosts[0]["id"]
            )

            assert len(history) == 2

# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    (int01, "ICMP Persistence"),
    (int02, "Invalid Hostname"),
    (int03, "Network Scan Persistence"),
    (int04, "Empty Network Scan"),
    (int05, "Invalid Subnet"),
    (int06, "TCP Scan Persistence"),
    (int07, "Transaction Rollback"),
    (int08, "Alert State Persistence"),
    (int09, "Automatic Alert Trigger"),
    (int10, "Alert Deduplication"),
    (int11, "Automatic Alert Resolution"),
    (int12, "Alert Integration Rollback"),
    (int13, "IP Monitoring Hostname Normalization"),
    (int14, "Hostname Preservation During IP Monitoring"),
]


if __name__ == "__main__":
    for index, (test, name) in enumerate(TESTS, start=1):
        test()
        print(f"Test INT-{index:02d} {name} - PASSED")

    print(f"\nAll {len(TESTS)} integration tests passed.")