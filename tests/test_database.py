import sqlite3
from contextlib import contextmanager, closing
from pathlib import Path
from tempfile import TemporaryDirectory

from netwatch.database import (
    get_connection, 
    initialize_database, 
    upsert_host,
    save_icmp_statistics, 
    save_network_scan,
    save_tcp_scan, 
    get_utc_timestamp,
    get_hosts,
    get_icmp_history,
    get_network_scans,
    get_network_scan_hosts,
    get_tcp_scans,
    get_tcp_scan_results,
    get_alert_state,
    upsert_alert_state,
    create_alert,
    resolve_alert,
    get_active_alerts,
    get_alert_history,
    get_host_by_ip,
    create_host,
    update_host_hostname,
    delete_host,
    save_monitoring_job,
    get_saved_monitoring_jobs,
    update_monitoring_job_interval,
    update_monitoring_job_paused,
    update_monitoring_job_last_run,
    delete_saved_monitoring_job
)

SCHEMA = str(Path(__file__).resolve().parent.parent / "data" / "schema.sql")
TABLES = {
    "hosts",
    "icmp_statistics",
    "network_scans",
    "network_scan_hosts",
    "tcp_scans",
    "tcp_results",
    "alert_states",
    "alerts",
    "alert_config",
    "notifications",
    "monitoring_jobs",
}
IP, HOST = "192.168.1.10", "Test-Host"
STAMP = "2026-12-09T16:30:00.000Z"
SUBNET, WORKERS, TIMEOUT = "192.168.1.0/24", 20, 1.0
HOSTS = [{"ip": ip, "rtt": rtt} for ip, rtt in [
    ("192.168.1.1", 10.5), ("192.168.1.5", 15.2), ("192.168.1.8", 12.8)]]


@contextmanager
def temporary_path():
    with TemporaryDirectory() as directory:
        yield str(Path(directory) / "test.db")


@contextmanager
def test_db():
    with temporary_path() as path:
        initialize_database(path, SCHEMA)
        with closing(get_connection(path)) as connection:
            yield connection


def one(connection, sql, params=()):
    with closing(connection.execute(sql, params)) as cursor:
        return cursor.fetchone()


def rows(connection, sql, params=()):
    with closing(connection.execute(sql, params)) as cursor:
        return cursor.fetchall()


def table_names(connection):
    return {row[0] for row in rows(connection, "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}


def count(connection, table):
    if table not in TABLES:
        raise ValueError(f"Unknown table: {table}")
    return one(connection, f'SELECT COUNT(*) FROM "{table}"')[0]


def check_counts(connection, expected):
    for table, value in expected.items():
        assert count(connection, table) == value, f"Unexpected record count in {table}"


def host_row(connection, ip):
    return one(connection, "SELECT id, ip_address, hostname FROM hosts WHERE ip_address = ?", (ip,))


def positive_id(value, message):
    assert type(value) is int and value > 0, message


@contextmanager
def integrity_error(expected, case):
    try:
        yield
    except sqlite3.IntegrityError as error:
        assert error.sqlite_errorname == expected, f"Unexpected constraint violation: {case} ({error})"
    else:
        raise AssertionError(f"Invalid data must be rejected: {case}")


def statistics(received=3, minimum=10.0, maximum=20.0, average=15.0):
    return dict(packets_sent=4, packets_received=received, packets_lost=4-received,
                packet_loss=(4-received)*25.0, rtt_min=minimum, rtt_max=maximum, rtt_avg=average)


def icmp_row(connection, measurement_id):
    return one(connection, "SELECT id, host_id, timestamp, packets_sent, packets_received, "
               "rtt_min, rtt_max, rtt_avg FROM icmp_statistics WHERE id = ?", (measurement_id,))


def scan(connection, hosts, workers=WORKERS, timeout=TIMEOUT, timestamp=STAMP):
    return save_network_scan(connection, timestamp, SUBNET, workers, timeout, hosts)

def tcp_scan(connection, ports, timeout=TIMEOUT, timestamp=STAMP):
    return save_tcp_scan(
        connection,
        timestamp,
        timeout,
        {"host": IP, "ports": ports}
    )


def tcp_results(connection, scan_id):
    return rows(
        connection,
        "SELECT port, status, banner FROM tcp_results "
        "WHERE tcp_scan_id = ? ORDER BY id",
        (scan_id,)
    )
@contextmanager
def monitoring_test_db():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "monitoring.db")

        schema = str(
            Path(__file__).resolve().parent.parent
            / "data" / "schema.sql"
        )

        initialize_database(db_path, schema)

        with closing(get_connection(db_path)) as connection:
            yield connection

TCP_PORTS = [
    {"port": 22, "status": "open", "service": "SSH", "banner": "SSH-2.0-OpenSSH"},
    {"port": 80, "status": "closed", "service": None, "banner": None},
    {"port": 443, "status": "timeout", "service": None, "banner": None}
]

def db01():
    with closing(get_connection(":memory:")) as connection:
        assert isinstance(connection, sqlite3.Connection), "Expected an instance of sqlite3.Connection"


def db02():
    with closing(get_connection(":memory:")) as connection:
        assert one(connection, "PRAGMA foreign_keys") == (1,), "Foreign key enforcement must be enabled"


def db03():
    with test_db() as connection:
        assert table_names(connection) == TABLES, ("Database initialization must create all expected tables")


def db04():
    with temporary_path() as path:
        initialize_database(path, SCHEMA)
        with closing(get_connection(path)) as connection:
            with closing(connection.execute("INSERT INTO hosts (ip_address, hostname) VALUES (?, ?)",
                                            ("192.168.1.1", "Test Host"))):
                connection.commit()
        initialize_database(path, SCHEMA)
        with closing(get_connection(path)) as connection:
            assert table_names(connection) == TABLES, "Repeated initialization must preserve the database schema"
            assert one(connection, "SELECT ip_address, hostname FROM hosts WHERE ip_address = ?",
                       ("192.168.1.1",)) == ("192.168.1.1", "Test Host"), "Repeated initialization must preserve existing data"


def db05():
    with test_db() as connection:
        actual = dict(rows(connection, "SELECT name, strict FROM pragma_table_list WHERE schema = 'main' "
                           "AND type = 'table' AND name NOT LIKE 'sqlite_%'"))
        assert actual == dict.fromkeys(TABLES, 1), "All six database tables must use STRICT mode"


def db06():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        positive_id(host_id, "Host ID must be a positive integer")
        assert host_row(connection, IP) == (host_id, IP, HOST), "Inserted host must match the expected data"


def db07():
    with test_db() as connection:
        original = upsert_host(connection, IP, HOST)
        updated = upsert_host(connection, IP, "Updated-Host")
        assert original == updated, "Host ID must remain unchanged after update"
        assert host_row(connection, IP) == (original, IP, "Updated-Host"), "Host data must match the updated values"
        assert count(connection, "hosts") == 1, "Host update must not create duplicate records"


def db08():
    with test_db() as connection:
        original = upsert_host(connection, IP, HOST)
        updated = upsert_host(connection, IP, None)
        assert original == updated, "Host ID must remain unchanged when hostname is None"
        assert host_row(connection, IP) == (original, IP, HOST), "Existing hostname must be preserved when the new hostname is None"
        assert count(connection, "hosts") == 1, "Hostname preservation must not create duplicate records"


def db09():
    with test_db() as connection:
        ip = "192.168.1.20"
        host_id = upsert_host(connection, ip)
        positive_id(host_id, "Host ID must be a positive integer")
        assert host_row(connection, ip) == (host_id, ip, None), "Host must be inserted with a NULL hostname"


def db10():
    with test_db() as connection:
        upsert_host(connection, "192.168.1.30", "Rollback-Host")
        assert connection.in_transaction, "Host insertion must leave the transaction open"
        connection.rollback()
        assert count(connection, "hosts") == 0, "Rollback must undo the host insertion"


def db11():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        measurement = save_icmp_statistics(connection, host_id, STAMP, statistics(3, 12.5, 18.2, 15.3))
        positive_id(measurement, "ICMP statistics ID must be a positive integer")
        assert icmp_row(connection, measurement) == (measurement, host_id, STAMP, 4, 3, 12.5, 18.2, 15.3), "Inserted ICMP statistics must match the expected data"


def db12():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        timestamp = get_utc_timestamp()
        measurement = save_icmp_statistics(connection, host_id, timestamp, statistics(0, None, None, None))
        assert icmp_row(connection, measurement) == (measurement, host_id, timestamp, 4, 0, None, None, None), "ICMP statistics with total packet loss must preserve NULL RTT values"


def db13():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)
        first = save_icmp_statistics(connection, host_id, STAMP, statistics(4))
        second = save_icmp_statistics(connection, host_id, "2026-12-09T16:35:00.000Z", statistics(4))
        assert first != second, "Each ICMP measurement must have a unique ID"
        actual = {row[0] for row in rows(connection, "SELECT id FROM icmp_statistics WHERE host_id = ?", (host_id,))}
        assert actual == {first, second}, "Both ICMP measurements must be preserved"


def db14():
    with test_db() as connection:
        with integrity_error("SQLITE_CONSTRAINT_FOREIGNKEY", "Invalid host ID"):
            save_icmp_statistics(connection, 999, get_utc_timestamp(), statistics(4))


def db15():
    cases = [
        ("Zero packets sent", {"packets_sent": 0}),
        ("Negative packets received", {"packets_received": -1}),
        ("Received exceeds sent", {"packets_received": 5}),
        ("Negative RTT", {"rtt_min": -1.0}),
        ("Invalid RTT ordering", {"rtt_avg": 30.0}),
        ("RTT with total packet loss", {"packets_received": 0}),
        ("Missing RTT with received packets", {"rtt_min": None}),
    ]
    with test_db() as connection:
        host_id = upsert_host(connection, IP)
        for name, changes in cases:
            with integrity_error("SQLITE_CONSTRAINT_CHECK", name):
                save_icmp_statistics(connection, host_id, get_utc_timestamp(), {**statistics(), **changes})
        assert count(connection, "icmp_statistics") == 0, "Invalid measurements must not be stored"


def db16():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)
        connection.commit()
        save_icmp_statistics(connection, host_id, get_utc_timestamp(), statistics(4))
        assert connection.in_transaction, "ICMP insertion must leave the transaction open"
        connection.rollback()
        assert count(connection, "icmp_statistics") == 0, "Rollback must undo the ICMP statistics insertion"
        assert one(connection, "SELECT id FROM hosts WHERE id = ?", (host_id,)) == (host_id,), "Rollback must preserve previously committed hosts"


def db17():
    with test_db() as connection:
        scan_id = scan(connection, HOSTS)
        positive_id(scan_id, "Network scan ID must be a positive integer")
        actual = one(connection, "SELECT id, timestamp, subnet, max_workers, timeout FROM network_scans WHERE id = ?", (scan_id,))
        assert actual == (scan_id, STAMP, SUBNET, WORKERS, TIMEOUT), "Network scan must match the expected data"
        actual_hosts = set(rows(connection, "SELECT hosts.ip_address, network_scan_hosts.rtt FROM network_scan_hosts "
                                "JOIN hosts ON hosts.id = network_scan_hosts.host_id WHERE network_scan_id = ?", (scan_id,)))
        assert actual_hosts == {(host["ip"], host["rtt"]) for host in HOSTS}, "All discovered hosts must be associated with the network scan"


def db18():
    with test_db() as connection:
        scan_id = scan(connection, [], timestamp=get_utc_timestamp())
        positive_id(scan_id, "Empty network scan must return a valid ID")
        assert one(connection, "SELECT id FROM network_scans WHERE id = ?", (scan_id,)) == (scan_id,), "Empty network scan must be stored"
        check_counts(connection, {"hosts": 0, "network_scan_hosts": 0})


def db19():
    first_hosts = [{"ip": "192.168.1.1", "rtt": 10.0}, {"ip": "192.168.1.5", "rtt": 15.0}]
    second_hosts = [{"ip": "192.168.1.1", "rtt": 12.0}, {"ip": "192.168.1.8", "rtt": 20.0}]
    with test_db() as connection:
        first = scan(connection, first_hosts, timestamp=get_utc_timestamp())
        second = scan(connection, second_hosts, timestamp=get_utc_timestamp())
        assert first != second, "Each network scan must have a unique ID"
        check_counts(connection, {"network_scans": 2, "hosts": 3, "network_scan_hosts": 4})
        actual = set(rows(connection, "SELECT network_scan_id, hosts.ip_address, rtt FROM network_scan_hosts "
                          "JOIN hosts ON hosts.id = network_scan_hosts.host_id"))
        expected = {(first, "192.168.1.1", 10.0), (first, "192.168.1.5", 15.0),
                    (second, "192.168.1.1", 12.0), (second, "192.168.1.8", 20.0)}
        assert actual == expected, "Each scan must preserve its own host measurements"


def db20():
    cases = [
        ("Invalid max workers", 0, 1.0, [], "SQLITE_CONSTRAINT_CHECK"),
        ("Invalid timeout", 20, 0.0, [], "SQLITE_CONSTRAINT_CHECK"),
        ("Negative RTT", 20, 1.0, [{"ip": "192.168.1.1", "rtt": -5.0}], "SQLITE_CONSTRAINT_CHECK"),
        ("Duplicate host association", 20, 1.0, [{"ip": "192.168.1.1", "rtt": 10.0},
                                                {"ip": "192.168.1.1", "rtt": 15.0}], "SQLITE_CONSTRAINT_PRIMARYKEY"),
    ]
    with test_db() as connection:
        for name, workers, timeout, hosts, error in cases:
            try:
                with integrity_error(error, name):
                    scan(connection, hosts, workers, timeout, get_utc_timestamp())
            finally:
                connection.rollback()
            check_counts(connection, {"network_scans": 0, "hosts": 0, "network_scan_hosts": 0})


def db21():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1", "Router")
        connection.commit()
        scan(connection, HOSTS, timestamp=get_utc_timestamp())
        assert connection.in_transaction, "Network scan insertion must leave the transaction open"
        connection.rollback()
        check_counts(connection, {"network_scans": 0, "network_scan_hosts": 0, "hosts": 1})
        assert one(connection, "SELECT id, ip_address, hostname FROM hosts") == (host_id, "192.168.1.1", "Router"), "Rollback must preserve previously committed hosts"
def db22():
    with test_db() as connection:
        scan_id = tcp_scan(connection, TCP_PORTS)
        positive_id(scan_id, "TCP scan ID must be a positive integer")

        host = host_row(connection, IP)
        assert host is not None, "TCP scan must create its host"

        actual = one(
            connection,
            "SELECT id, host_id, timestamp, timeout "
            "FROM tcp_scans WHERE id = ?",
            (scan_id,)
        )

        assert actual == (scan_id, host[0], STAMP, TIMEOUT), \
            "TCP scan must match the expected data"

        expected = [
            (p["port"], p["status"], p["banner"]) for p in TCP_PORTS
        ]

        assert tcp_results(connection, scan_id) == expected, \
            "TCP results must match the expected data"

        check_counts(connection, {
            "hosts": 1, "tcp_scans": 1, "tcp_results": 3
        })


def db23():
    with test_db() as connection:
        scan_id = tcp_scan(connection, [])
        positive_id(scan_id, "Empty TCP scan must return a valid ID")

        assert tcp_results(connection, scan_id) == [], \
            "Empty TCP scan must not create port results"

        check_counts(connection, {
            "hosts": 1, "tcp_scans": 1, "tcp_results": 0
        })


def db24():
    with test_db() as connection:
        first_id = tcp_scan(connection, TCP_PORTS)
        second_id = tcp_scan(connection, [
            {"port": 22, "status": "closed", "service": None, "banner": None}
        ], timestamp="2026-12-09T16:35:00.000Z")

        assert first_id != second_id, \
            "Each TCP scan must have a unique ID"

        check_counts(connection, {
            "hosts": 1, "tcp_scans": 2, "tcp_results": 4
        })

        assert tcp_results(connection, first_id) == [
            (p["port"], p["status"], p["banner"]) for p in TCP_PORTS
        ], "Previous TCP scan results must be preserved"

        assert tcp_results(connection, second_id) == [
            (22, "closed", None)
        ], "New TCP scan results must be stored separately"


def db25():
    cases = [
        ("Invalid timeout", 0.0, {}),
        ("Port below minimum", TIMEOUT, {"port": 0}),
        ("Port above maximum", TIMEOUT, {"port": 65536}),
        ("Invalid status", TIMEOUT, {"status": "invalid"}),
        ("Banner on closed port", TIMEOUT, {"status": "closed"}),
        ("Banner on timeout port", TIMEOUT, {"status": "timeout"}),
    ]

    with test_db() as connection:
        for name, timeout, changes in cases:
            ports = [{**TCP_PORTS[0], **changes}]

            try:
                with integrity_error("SQLITE_CONSTRAINT_CHECK", name):
                    tcp_scan(connection, ports, timeout)
            finally:
                connection.rollback()

            check_counts(connection, {
                "hosts": 0, "tcp_scans": 0, "tcp_results": 0
            })


def db26():
    ports = [
        {"port": 22, "status": "open", "service": "SSH", "banner": None},
        {"port": 22, "status": "closed", "service": None, "banner": None}
    ]

    with test_db() as connection:
        scan_id = tcp_scan(connection, ports)

        assert tcp_results(connection, scan_id) == [
            (22, "open", None),
            (22, "closed", None)
        ], "Duplicate port measurements must be preserved"

        assert count(connection, "tcp_results") == 2, \
            "Repeated ports must produce separate records"


def db27():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        connection.commit()

        tcp_scan(connection, TCP_PORTS)

        assert connection.in_transaction, \
            "TCP scan insertion must leave the transaction open"

        connection.rollback()

        check_counts(connection, {
            "hosts": 1, "tcp_scans": 0, "tcp_results": 0
        })

        assert host_row(connection, IP) == (host_id, IP, HOST), \
            "Rollback must preserve previously committed hosts"
def db28():
    with test_db() as connection:
        assert get_hosts(connection) == [], \
            "Empty database must return an empty host list"

        first_id = upsert_host(connection, "192.168.1.1", "Router")
        second_id = upsert_host(connection, "192.168.1.5")

        expected = [
            {"id": first_id, "ip_address": "192.168.1.1", "hostname": "Router"},
            {"id": second_id, "ip_address": "192.168.1.5", "hostname": None}
        ]

        assert get_hosts(connection) == expected, \
            "Retrieved hosts must match the expected data"
def db29():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        other_id = upsert_host(connection, "192.168.1.50")

        data = {
            "packets_sent": 4,
            "packets_received": 3,
            "packets_lost": 1,
            "packet_loss": 25.0,
            "rtt_min": 10.0,
            "rtt_max": 20.0,
            "rtt_avg": 15.0
        }

        assert get_icmp_history(connection, host_id) == [], \
            "Host without measurements must return an empty history"

        first_id = save_icmp_statistics(
            connection, host_id, STAMP, data
        )

        second_id = save_icmp_statistics(
            connection, host_id, STAMP, data
        )

        save_icmp_statistics(
            connection, other_id, STAMP, data
        )

        expected = [
            {
                "id": measurement_id,
                "host_id": host_id,
                "timestamp": STAMP,
                **data
            }
            for measurement_id in (second_id, first_id)
        ]

        assert get_icmp_history(connection, host_id) == expected, \
            "ICMP history must preserve ordering and calculate derived values"

        assert get_icmp_history(connection, host_id, 1) == expected[:1], \
            "ICMP history must respect the requested limit"
def db30():
    with test_db() as connection:
        subnet = "192.168.1.0/24"

        assert get_network_scans(connection) == [], \
            "Empty database must return an empty network scan history"

        first_id = save_network_scan(
            connection, STAMP, subnet, 20, TIMEOUT, []
        )

        second_id = save_network_scan(
            connection, STAMP, subnet, 50, TIMEOUT, []
        )

        expected = [
            {
                "id": scan_id,
                "timestamp": STAMP,
                "subnet": subnet,
                "max_workers": workers,
                "timeout": TIMEOUT
            }
            for scan_id, workers in [(second_id, 50), (first_id, 20)]
        ]

        assert get_network_scans(connection) == expected, \
            "Network scan history must match the expected data"

        assert get_network_scans(connection, 1) == expected[:1], \
            "Network scan history must respect the requested limit"

def db31():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        scan_id = save_network_scan(
            connection, STAMP, "192.168.1.0/24", 20, TIMEOUT,
            [{"ip": IP, "rtt": 12.5}]
        )

        other_scan_id = save_network_scan(
            connection, STAMP, "192.168.1.0/24", 20, TIMEOUT,
            [{"ip": "192.168.1.50", "rtt": 20.0}]
        )

        expected = [{
            "host_id": host_id,
            "ip_address": IP,
            "hostname": HOST,
            "rtt": 12.5,
            "mac": None,
            "discovery_method": "ICMP"
        }]

        assert get_network_scan_hosts(connection, scan_id) == expected, \
            "Retrieved hosts must belong to the requested network scan"

        assert get_network_scan_hosts(connection, other_scan_id + 1) == [], \
            "Unknown network scan must return an empty host list"

def db32():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        assert get_tcp_scans(connection, host_id) == [], \
            "Host without TCP scans must return an empty history"

        first_id = tcp_scan(connection, TCP_PORTS)
        second_id = tcp_scan(connection, [])

        save_tcp_scan(
            connection, STAMP, TIMEOUT,
            {"host": "192.168.1.50", "ports": []}
        )

        expected = [
            {
                "id": scan_id,
                "host_id": host_id,
                "timestamp": STAMP,
                "timeout": TIMEOUT
            }
            for scan_id in (second_id, first_id)
        ]

        assert get_tcp_scans(connection, host_id) == expected, \
            "TCP scan history must match the expected data"

        assert get_tcp_scans(connection, host_id, 1) == expected[:1], \
            "TCP scan history must respect the requested limit"

def db33():
    with test_db() as connection:
        scan_id = tcp_scan(connection, TCP_PORTS)
        empty_scan_id = tcp_scan(connection, [])

        actual = get_tcp_scan_results(connection, scan_id)

        assert len(actual) == len(TCP_PORTS), \
            "All TCP port results must be retrieved"

        result_ids = [result["id"] for result in actual]

        assert result_ids == sorted(set(result_ids)), \
            "TCP result IDs must be unique and ordered"

        expected = [
            {
                "id": result_id,
                "tcp_scan_id": scan_id,
                "port": port["port"],
                "status": port["status"],
                "banner": port["banner"],
                "service": port["service"].lower() if port["service"] is not None else None
            }
            for result_id, port in zip(result_ids, TCP_PORTS)
        ]

        assert actual == expected, \
            "Retrieved TCP results must match the expected data"

        assert get_tcp_scan_results(connection, empty_scan_id) == [], \
            "Empty TCP scan must return an empty result list"

def db34():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        cases = [
            (get_icmp_history, (connection, host_id)),
            (get_network_scans, (connection,)),
            (get_tcp_scans, (connection, host_id))
        ]

        for function, args in cases:
            for limit in (0, -1):
                try:
                    function(*args, limit=limit)

                except ValueError as error:
                    assert str(error) == "Limit must be greater than zero", \
                        "Unexpected limit validation message"

                else:
                    raise AssertionError(
                        f"{function.__name__} must reject invalid limits"
                    )
from contextlib import contextmanager

ALERT_TYPE = "HIGH_LATENCY"
SEVERITY = "WARNING"
TRIGGERED = "2026-12-09T20:00:00.000Z"
RESOLVED = "2026-12-09T20:05:00.000Z"


@contextmanager
def expect_alert_integrity_error():
    try:
        yield
    except sqlite3.IntegrityError:
        pass
    else:
        raise AssertionError("Expected IntegrityError")


def db35():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")
        assert get_alert_state(connection, host_id, ALERT_TYPE) is None


def db36():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        upsert_alert_state(
            connection, host_id, ALERT_TYPE, "PENDING", 2, 0
        )

        assert get_alert_state(connection, host_id, ALERT_TYPE) == {
            "host_id": host_id,
            "alert_type": ALERT_TYPE,
            "state": "PENDING",
            "failure_count": 2,
            "recovery_count": 0
        }


def db37():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        upsert_alert_state(
            connection, host_id, ALERT_TYPE, "PENDING", 1, 0
        )
        upsert_alert_state(
            connection, host_id, ALERT_TYPE, "FIRING", 0, 0
        )

        state = get_alert_state(connection, host_id, ALERT_TYPE)

        assert state["state"] == "FIRING"
        assert state["failure_count"] == 0
        assert state["recovery_count"] == 0
        assert count(connection, "alert_states") == 1


def db38():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        invalid_states = [
            ("INVALID", 0, 0),
            ("NORMAL", 1, 0),
            ("NORMAL", 0, 1),
            ("PENDING", 0, 0),
            ("PENDING", 1, 1),
            ("FIRING", 1, 0),
            ("FIRING", 0, -1),
            ("PENDING", -1, 0)
        ]

        for state, failures, recoveries in invalid_states:
            with expect_alert_integrity_error():
                upsert_alert_state(
                    connection, host_id, ALERT_TYPE,
                    state, failures, recoveries
                )

        assert count(connection, "alert_states") == 0


def db39():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        alert_id = create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        assert isinstance(alert_id, int)
        assert alert_id > 0

        alerts = get_alert_history(connection, host_id)

        assert alerts == [{
            "id": alert_id,
            "host_id": host_id,
            "alert_type": ALERT_TYPE,
            "severity": SEVERITY,
            "triggered_at": TRIGGERED,
            "resolved_at": None,
            "acknowledged_at": None
        }]


def db40():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        with expect_alert_integrity_error():
            create_alert(
                connection, host_id, ALERT_TYPE,
                SEVERITY, TRIGGERED
            )

        assert count(connection, "alerts") == 1


def db41():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        assert resolve_alert(
            connection, host_id, ALERT_TYPE, RESOLVED
        ) is True

        assert get_active_alerts(connection) == []

        history = get_alert_history(connection, host_id)
        assert history[0]["resolved_at"] == RESOLVED


def db42():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        assert resolve_alert(
            connection, host_id, ALERT_TYPE, RESOLVED
        ) is False

        create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        resolve_alert(
            connection, host_id, ALERT_TYPE, RESOLVED
        )

        assert resolve_alert(
            connection, host_id, ALERT_TYPE,
            "2026-12-09T20:10:00.000Z"
        ) is False

        history = get_alert_history(connection, host_id)
        assert history[0]["resolved_at"] == RESOLVED


def db43():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        first_id = create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        resolve_alert(
            connection, host_id, ALERT_TYPE, RESOLVED
        )

        second_id = create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, "2026-12-09T20:10:00.000Z"
        )

        assert first_id != second_id
        assert count(connection, "alerts") == 2

        active = get_active_alerts(connection)

        assert len(active) == 1
        assert active[0]["id"] == second_id


def db44():
    with test_db() as connection:
        host1 = upsert_host(connection, "192.168.1.1")
        host2 = upsert_host(connection, "192.168.1.2")

        assert get_active_alerts(connection) == []

        create_alert(
            connection, host1, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        resolve_alert(
            connection, host1, ALERT_TYPE, RESOLVED
        )

        first_active = create_alert(
            connection, host1, "HIGH_PACKET_LOSS",
            "WARNING", TRIGGERED
        )

        second_active = create_alert(
            connection, host2, "HOST_UNREACHABLE",
            "CRITICAL", TRIGGERED
        )

        alerts = get_active_alerts(connection)

        assert len(alerts) == 2
        assert [alert["id"] for alert in alerts] == [
            second_active, first_active
        ]


def db45():
    with test_db() as connection:
        host1 = upsert_host(connection, "192.168.1.1")
        host2 = upsert_host(connection, "192.168.1.2")

        assert get_alert_history(connection, host1) == []

        first_id = create_alert(
            connection, host1, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        resolve_alert(
            connection, host1, ALERT_TYPE, RESOLVED
        )

        second_id = create_alert(
            connection, host1, "HIGH_PACKET_LOSS",
            "WARNING", RESOLVED
        )

        create_alert(
            connection, host2, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        history = get_alert_history(connection, host1)

        assert len(history) == 2
        assert [alert["id"] for alert in history] == [
            second_id, first_id
        ]

        assert history[0]["resolved_at"] is None
        assert history[1]["resolved_at"] == RESOLVED

        limited = get_alert_history(connection, host1, 1)

        assert len(limited) == 1
        assert limited[0]["id"] == second_id


def db46():
    with test_db() as connection:
        for limit in (0, -1, -100):
            try:
                get_alert_history(connection, 1, limit)
            except ValueError as error:
                assert str(error) == "Limit must be greater than zero"
            else:
                raise AssertionError("Expected ValueError")


def db47():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")

        invalid_alerts = [
            (host_id, "INVALID", "WARNING"),
            (host_id, ALERT_TYPE, "INVALID"),
            (99999, ALERT_TYPE, SEVERITY)
        ]

        for invalid_host, alert_type, severity in invalid_alerts:
            with expect_alert_integrity_error():
                create_alert(
                    connection, invalid_host,
                    alert_type, severity, TRIGGERED
                )

        with expect_alert_integrity_error():
            upsert_alert_state(
                connection, host_id, "INVALID", "NORMAL", 0, 0
            )

        with expect_alert_integrity_error():
            upsert_alert_state(
                connection, 99999, ALERT_TYPE, "NORMAL", 0, 0
            )

        create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        with expect_alert_integrity_error():
            resolve_alert(
                connection, host_id, ALERT_TYPE,
                "2026-12-09T19:00:00.000Z"
            )

        assert count(connection, "alerts") == 1
        assert len(get_active_alerts(connection)) == 1


def db48():
    with test_db() as connection:
        host_id = upsert_host(connection, "192.168.1.1")
        connection.commit()

        upsert_alert_state(
            connection, host_id, ALERT_TYPE, "FIRING", 0, 0
        )

        create_alert(
            connection, host_id, ALERT_TYPE,
            SEVERITY, TRIGGERED
        )

        connection.rollback()

        assert get_alert_state(
            connection, host_id, ALERT_TYPE
        ) is None

        assert get_active_alerts(connection) == []
        assert count(connection, "alerts") == 0
        assert count(connection, "alert_states") == 0
        assert count(connection, "hosts") == 1

def db49():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)
        result = get_host_by_ip(connection, IP)
        assert result == {
            "id": host_id,
            "ip_address": IP,
            "hostname": HOST
        }, "Retrieved host must match the expected data"


def db50():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        result = get_host_by_ip(connection, IP)

        assert result == {
            "id": host_id,
            "ip_address": IP,
            "hostname": None
        }, "Retrieved host without hostname must contain None"


def db51():
    with test_db() as connection:
        upsert_host(connection, IP, HOST)

        result = get_host_by_ip(connection, "192.168.1.99")

        assert result is None, "Non-existent host must return None"


def db52():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        positive_id(host_id, "Invalid host ID")
        assert host_row(connection, IP) == (host_id, IP, HOST)


def db53():
    with test_db() as connection:
        host_id = create_host(connection, IP)

        assert host_row(connection, IP) == (host_id, IP, None)


def db54():
    with test_db() as connection:
        host_id = create_host(connection, IP, IP)

        assert host_row(connection, IP) == (host_id, IP, None)

        assert upsert_host(connection, IP, HOST) == host_id
        assert upsert_host(connection, IP, IP) == host_id

        assert host_row(connection, IP) == (host_id, IP, HOST)


def db55():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        with integrity_error(
            "SQLITE_CONSTRAINT_UNIQUE",
            "Duplicate host"
        ):
            create_host(connection, IP, "Another-Host")

        assert count(connection, "hosts") == 1
        assert host_row(connection, IP) == (host_id, IP, HOST)


def db56():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        assert update_host_hostname(
            connection, IP, "Updated-Host"
        ) is True

        assert host_row(connection, IP) == (
            host_id, IP, "Updated-Host"
        )


def db57():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        assert update_host_hostname(
            connection, IP, None
        ) is True

        assert host_row(connection, IP) == (host_id, IP, None)

        update_host_hostname(connection, IP, HOST)
        update_host_hostname(connection, IP, IP)

        assert host_row(connection, IP) == (host_id, IP, None)


def db58():
    with test_db() as connection:
        assert update_host_hostname(
            connection, IP, HOST
        ) is False


def db59():
    with test_db() as connection:
        create_host(connection, IP, HOST)

        assert delete_host(connection, IP) is True
        assert get_host_by_ip(connection, IP) is None
        assert count(connection, "hosts") == 0


def db60():
    with test_db() as connection:
        assert delete_host(connection, IP) is False


def db61():
    with test_db() as connection:
        host_id = create_host(connection, IP, HOST)

        save_icmp_statistics(
            connection,
            host_id,
            STAMP,
            statistics()
        )

        connection.commit()

        with integrity_error(
            "SQLITE_CONSTRAINT_FOREIGNKEY",
            "Host with ICMP history"
        ):
            delete_host(connection, IP)

        assert host_row(connection, IP) == (host_id, IP, HOST)
        assert count(connection, "icmp_statistics") == 1

def db62():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        assert get_saved_monitoring_jobs(connection) == [
            {
                "host_id": host_id,
                "ip_address": IP,
                "hostname": HOST,
                "interval": 60,
                "paused": False,
                "last_run_time": None
            }
        ]


def db63():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)
        save_monitoring_job(connection, host_id, 120)

        jobs = get_saved_monitoring_jobs(connection)

        assert len(jobs) == 1
        assert jobs[0]["interval"] == 120


def db64():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        update_monitoring_job_paused(
            connection, host_id, True
        )

        update_monitoring_job_last_run(
            connection, host_id, STAMP
        )

        save_monitoring_job(connection, host_id, 120)

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["interval"] == 120
        assert job["paused"] is True
        assert job["last_run_time"] == STAMP


def db65():
    with test_db() as connection:
        assert get_saved_monitoring_jobs(connection) == []


def db66():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        assert update_monitoring_job_interval(
            connection, host_id, 180
        ) is True

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["interval"] == 180


def db67():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        assert update_monitoring_job_paused(
            connection, host_id, True
        ) is True

        assert get_saved_monitoring_jobs(
            connection
        )[0]["paused"] is True

        assert update_monitoring_job_paused(
            connection, host_id, False
        ) is True

        assert get_saved_monitoring_jobs(
            connection
        )[0]["paused"] is False


def db68():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        assert update_monitoring_job_last_run(
            connection, host_id, STAMP
        ) is True

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["last_run_time"] == STAMP


def db69():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        assert delete_saved_monitoring_job(
            connection, host_id
        ) is True

        assert get_saved_monitoring_jobs(connection) == []

        assert get_host_by_ip(connection, IP) is not None


def db70():
    with test_db() as connection:
        assert update_monitoring_job_interval(
            connection, 999, 120
        ) is False

        assert update_monitoring_job_paused(
            connection, 999, True
        ) is False

        assert update_monitoring_job_last_run(
            connection, 999, STAMP
        ) is False

        assert delete_saved_monitoring_job(
            connection, 999
        ) is False


def db71():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        connection.commit()

        for interval in (0, -1, 9, 86401):
            with integrity_error(
                "SQLITE_CONSTRAINT_CHECK",
                f"Invalid monitoring interval: {interval}"
            ):
                save_monitoring_job(
                    connection, host_id, interval
                )

            connection.rollback()

        assert get_saved_monitoring_jobs(connection) == []


def db72():
    with test_db() as connection:
        with integrity_error(
            "SQLITE_CONSTRAINT_FOREIGNKEY",
            "Monitoring job with unknown host"
        ):
            save_monitoring_job(connection, 999, 60)

        assert get_saved_monitoring_jobs(connection) == []


def db73():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        connection.commit()

        with integrity_error(
            "SQLITE_CONSTRAINT_FOREIGNKEY",
            "Host with associated monitoring job"
        ):
            delete_host(connection, IP)

        assert get_host_by_ip(connection, IP) is not None
        assert len(get_saved_monitoring_jobs(connection)) == 1


def db74():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        connection.commit()

        save_monitoring_job(connection, host_id, 60)

        connection.rollback()

        assert get_saved_monitoring_jobs(connection) == []

        assert get_host_by_ip(connection, IP) is not None


def db75():
    with temporary_path() as db_path:
        initialize_database(db_path, SCHEMA)

        with closing(get_connection(db_path)) as connection:
            host_id = upsert_host(connection, IP, HOST)

            save_monitoring_job(connection, host_id, 60)

            update_monitoring_job_paused(
                connection, host_id, True
            )

            update_monitoring_job_last_run(
                connection, host_id, STAMP
            )

            connection.commit()

        with closing(get_connection(db_path)) as connection:
            jobs = get_saved_monitoring_jobs(connection)

            assert len(jobs) == 1

            job = jobs[0]

            assert job["host_id"] == host_id
            assert job["ip_address"] == IP
            assert job["hostname"] == HOST
            assert job["interval"] == 60
            assert job["paused"] is True
            assert job["last_run_time"] == STAMP


def db76():
    with test_db() as connection:
        first_id = upsert_host(connection, IP, HOST)

        second_id = upsert_host(
            connection,
            "192.168.1.20",
            "Second-Host"
        )

        save_monitoring_job(connection, first_id, 60)
        save_monitoring_job(connection, second_id, 120)

        update_monitoring_job_interval(
            connection, first_id, 180
        )

        update_monitoring_job_paused(
            connection, first_id, True
        )

        jobs = {
            job["host_id"]: job
            for job in get_saved_monitoring_jobs(connection)
        }

        assert len(jobs) == 2

        assert jobs[first_id]["interval"] == 180
        assert jobs[first_id]["paused"] is True

        assert jobs[second_id]["interval"] == 120
        assert jobs[second_id]["paused"] is False


def db77():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 10)

        assert get_saved_monitoring_jobs(
            connection
        )[0]["interval"] == 10

        save_monitoring_job(connection, host_id, 86400)

        assert get_saved_monitoring_jobs(
            connection
        )[0]["interval"] == 86400


def db78():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        connection.commit()

        for paused in (-1, 2, 10):
            with integrity_error(
                "SQLITE_CONSTRAINT_CHECK",
                f"Invalid paused value: {paused}"
            ):
                connection.execute(
                    """
                    UPDATE monitoring_jobs
                    SET paused = ?
                    WHERE host_id = ?
                    """,
                    (paused, host_id)
                ).close()

            connection.rollback()

        assert get_saved_monitoring_jobs(
            connection
        )[0]["paused"] is False


def db79():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        update_host_hostname(
            connection,
            IP,
            "Renamed-Host"
        )

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["host_id"] == host_id
        assert job["ip_address"] == IP
        assert job["hostname"] == "Renamed-Host"


def db80():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        connection.commit()

        update_monitoring_job_interval(
            connection, host_id, 180
        )

        update_monitoring_job_paused(
            connection, host_id, True
        )

        update_monitoring_job_last_run(
            connection, host_id, STAMP
        )

        connection.rollback()

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["interval"] == 60
        assert job["paused"] is False
        assert job["last_run_time"] is None


def db81():
    with test_db() as connection:
        host_id = upsert_host(connection, IP, HOST)

        save_monitoring_job(connection, host_id, 60)

        connection.commit()

        assert delete_saved_monitoring_job(
            connection, host_id
        ) is True

        assert get_saved_monitoring_jobs(connection) == []

        connection.rollback()

        jobs = get_saved_monitoring_jobs(connection)

        assert len(jobs) == 1
        assert jobs[0]["host_id"] == host_id
        assert jobs[0]["interval"] == 60


def db82():
    with test_db() as connection:
        host_id = upsert_host(connection, IP)

        save_monitoring_job(connection, host_id, 60)

        job = get_saved_monitoring_jobs(connection)[0]

        assert job["host_id"] == host_id
        assert job["ip_address"] == IP
        assert job["hostname"] is None

TESTS = [
    (db01, "Connection Creation"), (db02, "Foreign Key Enforcement"),
    (db03, "Database Initialization"), (db04, "Database Initialization Idempotency"),
    (db05, "STRICT Table Enforcement"), (db06, "Host Insertion"),
    (db07, "Host Update"), (db08, "Hostname Preservation"),
    (db09, "Host Insertion Without Hostname"), (db10, "Transaction Rollback"),
    (db11, "ICMP Statistics Insertion"), (db12, "ICMP Total Packet Loss"),
    (db13, "Multiple ICMP Measurements"), (db14, "Invalid Host Foreign Key"),
    (db15, "Invalid ICMP Statistics"), (db16, "ICMP Transaction Rollback"),
    (db17, "Network Scan Insertion"), (db18, "Empty Network Scan"),
    (db19, "Multiple Network Scans"), (db20, "Invalid Network Scan"),
    (db21, "Network Scan Rollback"), (db22, "TCP Scan Insertion"),
    (db23, "Empty TCP Scan"), (db24, "Multiple TCP Scans"),
    (db25, "Invalid TCP Scan"), (db26, "Duplicate Port Preservation"),
    (db27, "TCP Scan Rollback"), (db28, "Host Retrieval"),
    (db29, "ICMP History Retrieval"), (db30, "Network Scan History Retrieval"),
    (db31, "Network Scan Hosts Retrieval"), (db32, "TCP Scan History Retrieval"),
    (db33, "TCP Scan Results Retrieval"), (db34, "Invalid Retrieval Limits"),
    (db35, "Missing Alert State"), (db36, "Alert State Insertion"),
    (db37, "Alert State Update"), (db38, "Alert State Constraints"),
    (db39, "Alert Creation"), (db40, "Duplicate Active Alert"),
    (db41, "Alert Resolution"), (db42, "Missing Active Alert"),
    (db43, "Alert Reactivation"), (db44, "Active Alerts Retrieval"),
    (db45, "Alert History Retrieval"), (db46, "Invalid Alert History Limit"),
    (db47, "Alert Constraints"), (db48, "Alert Transaction Rollback"),
    (db49, "Single Host Retrieval"), (db50, "Single Host Retrieval Without Hostname"),
    (db51, "Single Host Not Found"), (db52, "Manual Host Creation"),
    (db53, "Manual Host Without Hostname"), (db54, "Hostname Normalization"),
    (db55, "Duplicate Host Rejection"), (db56, "Hostname Update"),
    (db57, "Hostname Removal and Normalization"),(db58, "Unknown Host Update"),
    (db59, "Host Deletion"),(db60, "Unknown Host Deletion"),
    (db61, "Host Deletion Foreign Key Protection"), (db62, "Monitoring Job Creation"),
    (db63, "Monitoring Job Upsert"), (db64, "Monitoring Job State Preservation"),
    (db65, "Empty Monitoring Job List"), (db66, "Monitoring Job Interval Update"),
    (db67, "Monitoring Job Pause and Resume"), (db68, "Monitoring Job Last Execution"),
    (db69, "Monitoring Job Deletion"), (db70, "Unknown Monitoring Job Operations"),
    (db71, "Monitoring Job Interval Constraints"), (db72, "Monitoring Job Foreign Key"),
    (db73, "Monitored Host Deletion Protection"), (db74, "Monitoring Job Rollback"),
    (db75, "Monitoring Job Persistence"),    (db76, "Monitoring Job Isolation"),
    (db77, "Monitoring Job Interval Boundaries"), (db78, "Monitoring Job Paused Constraints"),
    (db79, "Monitoring Job Hostname Synchronization"), (db80, "Monitoring Job Update Rollback"),
    (db81, "Monitoring Job Deletion Rollback"), (db82, "Monitoring Job Without Hostname"),
]


def main():
    if not __debug__:
        raise RuntimeError("Run tests without Python optimization (-O)")
    for number, (test, name) in enumerate(TESTS, 1):
        test()
        print(f"Test DB-{number:02d} {name} - PASSED")


if __name__ == "__main__":
    main()
