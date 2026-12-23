import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone

from .services import get_service_name


def get_connection(db_path: str, check_same_thread: bool = True) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path, check_same_thread=check_same_thread)

    try:
        connection.execute("PRAGMA foreign_keys = ON").close()
    except Exception:
        connection.close()
        raise

    return connection


@contextmanager
def database_transaction(db_path: str) -> Iterator[sqlite3.Connection]:
    connection = get_connection(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def _normalize_hostname(ip_address: str, hostname: str | None) -> str | None:
    if hostname == ip_address:
        return None
    return hostname


def initialize_database(db_path: str, schema_path: str) -> None:
    connection = get_connection(db_path)
    try:
        with open(schema_path, "r", encoding="utf-8") as file:
            schema = file.read()
            connection.executescript(schema)
    finally:
        connection.close()


def upsert_host(
    connection: sqlite3.Connection, ip_address: str, hostname: str | None = None
) -> int:
    hostname = _normalize_hostname(ip_address, hostname)
    upsert_query = connection.execute(
        "INSERT INTO hosts (ip_address, hostname) VALUES (?, ?) ON CONFLICT(ip_address) DO UPDATE SET hostname = excluded.hostname WHERE excluded.hostname IS NOT NULL;",
        (ip_address, hostname),
    )
    upsert_query.close()
    select_query = connection.execute(
        "SELECT id FROM hosts WHERE ip_address = ?;", (ip_address,)
    )
    try:
        res = select_query.fetchone()
    finally:
        select_query.close()
    if res is None:
        raise RuntimeError("Failed to retrieve host ID after UPSERT")
    return res[0]


def get_utc_timestamp() -> str:
    current_time = datetime.now(timezone.utc)
    timestamp = current_time.isoformat(timespec="milliseconds")
    timestamp = timestamp.replace("+00:00", "Z")
    return timestamp


def save_icmp_statistics(
    connection: sqlite3.Connection, host_id: int, timestamp: str, statistics: dict
) -> int:
    insert_query = connection.execute(
        "INSERT INTO icmp_statistics (host_id,timestamp,packets_sent,packets_received,rtt_min,rtt_max,rtt_avg) VALUES (?, ?, ?, ?, ?, ?, ?);",
        (
            host_id,
            timestamp,
            statistics["packets_sent"],
            statistics["packets_received"],
            statistics["rtt_min"],
            statistics["rtt_max"],
            statistics["rtt_avg"],
        ),
    )
    try:
        res = insert_query.lastrowid
    finally:
        insert_query.close()
    if res is None:
        raise RuntimeError("Failed to retrieve ICMP statistics ID after insertion")
    return res


def save_network_scan(
    connection: sqlite3.Connection,
    timestamp: str,
    subnet: str,
    max_workers: int,
    timeout: float,
    hosts: list[dict],
) -> int:
    insert_query = connection.execute(
        "INSERT INTO network_scans (timestamp,subnet,max_workers,timeout) VALUES (?, ?, ?, ?);",
        (timestamp, subnet, max_workers, timeout),
    )
    try:
        network_scan_id = insert_query.lastrowid
    finally:
        insert_query.close()
    if network_scan_id is None:
        raise RuntimeError("Failed to retrieve network scan ID after insertion")
    parameters = []
    for host in hosts:
        host_id = upsert_host(connection, host["ip"], host.get("hostname"))
        parameters.append(
            (
                network_scan_id,
                host_id,
                host["rtt"],
                host.get("mac"),
                host.get("discovery_method", "ICMP"),
            )
        )
    insert_hosts_query = connection.executemany(
        "INSERT INTO network_scan_hosts (network_scan_id,host_id,rtt,mac_address,discovery_method)VALUES (?, ?, ?, ?,?);",
        parameters,
    )
    insert_hosts_query.close()
    return network_scan_id


def save_tcp_scan(
    connection: sqlite3.Connection, timestamp: str, timeout: float, scan_results: dict
) -> int:
    host_id = upsert_host(connection, scan_results["host"])
    insert_query = connection.execute(
        "INSERT INTO tcp_scans (host_id, timestamp, timeout) VALUES (?, ?, ?);",
        (host_id, timestamp, timeout),
    )
    try:
        tcp_scan_id = insert_query.lastrowid
    finally:
        insert_query.close()
    if tcp_scan_id is None:
        raise RuntimeError("Failed to retrieve TCP scan ID after insertion")
    parameters = []
    for result in scan_results["ports"]:
        port = result["port"]
        status = result["status"]
        banner = result["banner"]
        parameters.append((tcp_scan_id, port, status, banner))
    insert_results_query = connection.executemany(
        "INSERT INTO tcp_results (tcp_scan_id, port, status, banner) VALUES (?, ?, ?, ?);",
        parameters,
    )
    insert_results_query.close()
    return tcp_scan_id


def get_hosts(connection: sqlite3.Connection) -> list[dict]:
    select_query = connection.execute(
        "SELECT id, ip_address, hostname FROM hosts ORDER BY id;"
    )
    try:
        fetch_results = select_query.fetchall()
        hosts = [
            {"id": row[0], "ip_address": row[1], "hostname": row[2]}
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return hosts


def get_icmp_history(
    connection: sqlite3.Connection, host_id: int, limit: int = 100
) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute(
        "SELECT id, host_id, timestamp, packets_sent, packets_received, rtt_min, rtt_max, rtt_avg FROM icmp_statistics WHERE host_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?;",
        (host_id, limit),
    )
    try:
        fetch_results = select_query.fetchall()
        icmps = [
            {
                "id": row[0],
                "host_id": row[1],
                "timestamp": row[2],
                "packets_sent": row[3],
                "packets_received": row[4],
                "packets_lost": row[3] - row[4],
                "packet_loss": ((row[3] - row[4]) / row[3]) * 100,
                "rtt_min": row[5],
                "rtt_max": row[6],
                "rtt_avg": row[7],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return icmps


def get_network_scans(connection: sqlite3.Connection, limit: int = 100) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute(
        "SELECT id, timestamp, subnet, max_workers, timeout FROM network_scans ORDER BY timestamp DESC, id DESC LIMIT ?;",
        (limit,),
    )
    try:
        fetch_results = select_query.fetchall()
        scans = [
            {
                "id": row[0],
                "timestamp": row[1],
                "subnet": row[2],
                "max_workers": row[3],
                "timeout": row[4],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return scans


def get_network_scan_hosts(connection: sqlite3.Connection, scan_id: int) -> list[dict]:
    select_query = connection.execute(
        "SELECT hosts.id, hosts.ip_address, hosts.hostname, network_scan_hosts.rtt, network_scan_hosts.mac_address, network_scan_hosts.discovery_method  FROM network_scan_hosts JOIN hosts ON hosts.id = network_scan_hosts.host_id WHERE network_scan_hosts.network_scan_id = ? ORDER BY hosts.id;",
        (scan_id,),
    )
    try:
        fetch_results = select_query.fetchall()
        hosts = [
            {
                "host_id": row[0],
                "ip_address": row[1],
                "hostname": row[2],
                "rtt": row[3],
                "mac": row[4],
                "discovery_method": row[5],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return hosts


def get_tcp_scans(
    connection: sqlite3.Connection, host_id: int, limit: int = 100
) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute(
        "SELECT id, host_id, timestamp, timeout FROM tcp_scans WHERE host_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?;",
        (host_id, limit),
    )
    try:
        fetch_results = select_query.fetchall()
        scans = [
            {"id": row[0], "host_id": row[1], "timestamp": row[2], "timeout": row[3]}
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return scans


def get_tcp_scan_results(connection: sqlite3.Connection, scan_id: int) -> list[dict]:
    select_query = connection.execute(
        "SELECT id, tcp_scan_id, port, status, banner FROM tcp_results WHERE tcp_scan_id = ? ORDER BY id;",
        (scan_id,),
    )
    try:
        fetch_results = select_query.fetchall()
        results = [
            {
                "id": row[0],
                "tcp_scan_id": row[1],
                "port": row[2],
                "status": row[3],
                "banner": row[4],
                "service": get_service_name(row[2]) if row[3] == "open" else None,
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return results


def get_alert_state(
    connection: sqlite3.Connection, host_id: int, alert_type: str
) -> dict | None:
    select_query = connection.execute(
        "SELECT host_id, alert_type, state, failure_count, recovery_count FROM alert_states WHERE host_id = ? AND alert_type = ?;",
        (host_id, alert_type),
    )
    try:
        row = select_query.fetchone()
        if row is None:
            return None
        state = {
            "host_id": row[0],
            "alert_type": row[1],
            "state": row[2],
            "failure_count": row[3],
            "recovery_count": row[4],
        }

    finally:
        select_query.close()
    return state


def upsert_alert_state(
    connection: sqlite3.Connection,
    host_id: int,
    alert_type: str,
    state: str,
    failure_count: int,
    recovery_count: int,
) -> None:
    upsert_query = connection.execute(
        "INSERT INTO alert_states (host_id,alert_type,state,failure_count,recovery_count) VALUES (?, ?, ?, ?, ?) ON CONFLICT(host_id, alert_type) DO UPDATE SET state = excluded.state, failure_count = excluded.failure_count, recovery_count = excluded.recovery_count;",
        (host_id, alert_type, state, failure_count, recovery_count),
    )
    upsert_query.close()
    return None


def create_alert(
    connection: sqlite3.Connection,
    host_id: int,
    alert_type: str,
    severity: str,
    triggered_at: str,
) -> int:
    insert_query = connection.execute(
        "INSERT INTO alerts (host_id,alert_type,severity,triggered_at) VALUES (?, ?, ?, ?);",
        (host_id, alert_type, severity, triggered_at),
    )
    try:
        res = insert_query.lastrowid
        if res is None:
            raise RuntimeError("Failed to retrieve alert ID after insertion")
    finally:
        insert_query.close()
    return res


def resolve_alert(
    connection: sqlite3.Connection, host_id: int, alert_type: str, resolved_at: str
) -> bool:
    update_query = connection.execute(
        "UPDATE alerts SET resolved_at = ? WHERE host_id = ? AND alert_type = ? AND resolved_at IS NULL;",
        (resolved_at, host_id, alert_type),
    )
    try:
        res = update_query.rowcount
        return res == 1
    finally:
        update_query.close()


def get_active_alerts(connection: sqlite3.Connection) -> list[dict]:
    select_query = connection.execute(
        "SELECT id, host_id, alert_type, severity, triggered_at, acknowledged_at FROM alerts WHERE resolved_at IS NULL ORDER BY triggered_at DESC, id DESC;"
    )
    try:
        fetch_results = select_query.fetchall()
        alerts = [
            {
                "id": row[0],
                "host_id": row[1],
                "alert_type": row[2],
                "severity": row[3],
                "triggered_at": row[4],
                "acknowledged_at": row[5],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return alerts


def get_active_alert_id(
    connection: sqlite3.Connection, host_id: int, alert_type: str
) -> int | None:
    select_query = connection.execute(
        "SELECT id FROM alerts WHERE host_id = ? AND alert_type = ? AND resolved_at IS NULL;",
        (host_id, alert_type),
    )
    try:
        res = select_query.fetchone()
    finally:
        select_query.close()

    if res is None:
        return None

    return res[0]


def get_alert_history(
    connection: sqlite3.Connection, host_id: int, limit: int = 100
) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute(
        "SELECT id, host_id, alert_type, severity, triggered_at, resolved_at, acknowledged_at FROM alerts WHERE host_id = ? ORDER BY triggered_at DESC, id DESC LIMIT ?;",
        (host_id, limit),
    )
    try:
        fetch_results = select_query.fetchall()
        alerts = [
            {
                "id": row[0],
                "host_id": row[1],
                "alert_type": row[2],
                "severity": row[3],
                "triggered_at": row[4],
                "resolved_at": row[5],
                "acknowledged_at": row[6],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return alerts


def get_host_by_ip(connection: sqlite3.Connection, ip_address: str) -> dict | None:
    select_query = connection.execute(
        "SELECT id, ip_address, hostname FROM hosts WHERE ip_address = ?;",
        (ip_address,),
    )
    try:
        res = select_query.fetchone()
    finally:
        select_query.close()
    if res is None:
        return None
    return {"id": res[0], "ip_address": res[1], "hostname": res[2]}


def get_alert_config(connection: sqlite3.Connection) -> dict:
    select_query = connection.execute(
        "SELECT latency_threshold,packet_loss_threshold,failure_threshold,recovery_threshold FROM alert_config WHERE id = 1;"
    )
    try:
        res = select_query.fetchone()
    finally:
        select_query.close()
    if res is None:
        raise RuntimeError("Alert configuration not found")
    return {
        "latency_threshold": res[0],
        "packet_loss_threshold": res[1],
        "failure_threshold": res[2],
        "recovery_threshold": res[3],
    }


def update_alert_config(
    connection: sqlite3.Connection,
    latency_threshold: float,
    packet_loss_threshold: float,
    failure_threshold: int,
    recovery_threshold: int,
) -> None:
    if latency_threshold <= 0:
        raise ValueError("Latency threshold must be greater than zero")
    if packet_loss_threshold <= 0 or packet_loss_threshold > 100:
        raise ValueError("Packet Loss Threshold must be between 0 and 100")
    if failure_threshold <= 0:
        raise ValueError("Failure threshold must be greater than zero")
    if recovery_threshold <= 0:
        raise ValueError("Recovery threshold must be greater than zero")
    update_query = connection.execute(
        "UPDATE alert_config SET latency_threshold = ?, packet_loss_threshold = ?, failure_threshold = ?, recovery_threshold = ? WHERE id = 1;",
        (
            latency_threshold,
            packet_loss_threshold,
            failure_threshold,
            recovery_threshold,
        ),
    )
    try:
        if update_query.rowcount != 1:
            raise RuntimeError("Alert configuration not found")
    finally:
        update_query.close()


def acknowledge_alert(
    connection: sqlite3.Connection, alert_id: int, timestamp: str
) -> bool:
    if alert_id <= 0:
        raise ValueError("Alert ID must be greater than zero")
    update_query = connection.execute(
        "UPDATE alerts SET acknowledged_at = ? WHERE id = ? AND resolved_at IS NULL AND acknowledged_at IS NULL;",
        (timestamp, alert_id),
    )
    try:
        return update_query.rowcount == 1
    finally:
        update_query.close()


def create_notification(
    connection: sqlite3.Connection,
    alert_id: int,
    event_type: str,
    message: str,
    timestamp: str,
) -> int:
    if alert_id <= 0:
        raise ValueError("Alert ID must be greater than zero")
    if event_type not in ("TRIGGER", "RESOLVE"):
        raise ValueError("Invalid notification event type")
    if not message.strip():
        raise ValueError("Message must not be empty")
    insert_query = connection.execute(
        "INSERT INTO notifications ( alert_id, event_type,message,created_at) VALUES (?, ?, ?, ?);",
        (alert_id, event_type, message, timestamp),
    )
    try:
        notification_id = insert_query.lastrowid
    finally:
        insert_query.close()
    if notification_id is None:
        raise RuntimeError("Notification ID must be an integer")
    return notification_id


def get_notifications(
    connection: sqlite3.Connection, unread_only: bool = False, limit: int = 100
) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    query = """
        SELECT
            n.id,
            n.alert_id,
            n.event_type,
            n.message,
            n.created_at,
            n.read_at,
            a.host_id,
            h.ip_address
        FROM notifications AS n
        INNER JOIN alerts AS a ON n.alert_id = a.id
        INNER JOIN hosts AS h ON a.host_id = h.id
    """

    if unread_only:
        query += " WHERE n.read_at IS NULL"

    query += " ORDER BY n.created_at DESC, n.id DESC LIMIT ?;"
    select_query = connection.execute(query, (limit,))
    try:
        fetch_results = select_query.fetchall()
        res = [
            {
                "id": row[0],
                "alert_id": row[1],
                "event_type": row[2],
                "message": row[3],
                "created_at": row[4],
                "read_at": row[5],
                "host_id": row[6],
                "ip_address": row[7],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return res


def count_unread_notifications(connection: sqlite3.Connection) -> int:
    select_query = connection.execute(
        "SELECT COUNT(*) FROM notifications WHERE read_at IS NULL;"
    )
    try:
        res = select_query.fetchone()[0]
    finally:
        select_query.close()
    return res


def mark_notification_as_read(
    connection: sqlite3.Connection, notification_id: int, timestamp: str
) -> bool:
    if notification_id <= 0:
        raise ValueError("Notification ID must be greater than zero")
    update_query = connection.execute(
        "UPDATE notifications SET read_at = ? WHERE id = ? AND read_at IS NULL;",
        (timestamp, notification_id),
    )
    try:
        res = update_query.rowcount
        return res == 1
    finally:
        update_query.close()


def mark_all_notifications_as_read(
    connection: sqlite3.Connection, timestamp: str
) -> int:
    update_query = connection.execute(
        "UPDATE notifications SET read_at = ? WHERE read_at IS NULL;", (timestamp,)
    )
    try:
        return update_query.rowcount
    finally:
        update_query.close()


def get_host_by_id(connection: sqlite3.Connection, host_id: int) -> dict | None:
    if host_id <= 0:
        raise ValueError("Host ID must be greater than zero")
    select_query = connection.execute(
        "SELECT id, ip_address, hostname FROM hosts WHERE id = ?;", (host_id,)
    )
    try:
        fetch_result = select_query.fetchone()
        if fetch_result is None:
            return None
        return {
            "id": fetch_result[0],
            "ip_address": fetch_result[1],
            "hostname": fetch_result[2],
        }
    finally:
        select_query.close()


def get_latest_icmp_measurements(connection: sqlite3.Connection) -> dict[int, dict]:
    query = connection.execute("""
    SELECT host_id, packets_received
    FROM (
        SELECT host_id,
               packets_received,
               ROW_NUMBER() OVER (
                   PARTITION BY host_id
                   ORDER BY timestamp DESC, id DESC
               ) AS row_num
        FROM icmp_statistics
    )
    WHERE row_num = 1;
    """)
    try:
        rows = query.fetchall()
        res = {row[0]: {"packets_received": row[1]} for row in rows}
    finally:
        query.close()
    return res


def get_hosts_with_status(connection: sqlite3.Connection) -> list[dict]:
    hosts = get_hosts(connection)
    measurements = get_latest_icmp_measurements(connection)
    alerts = get_active_alerts(connection)
    severities = {}

    for alert in alerts:
        host_id = alert["host_id"]
        severity = alert["severity"]
        if host_id not in severities or severity == "CRITICAL":
            severities[host_id] = severity

    for host in hosts:
        measurement = measurements.get(host["id"])
        if measurement is None:
            host["reachability"] = "UNKNOWN"
        elif measurement["packets_received"] > 0:
            host["reachability"] = "ONLINE"
        else:
            host["reachability"] = "OFFLINE"
        host["severity"] = severities.get(host["id"])
    return hosts


def create_host(
    connection: sqlite3.Connection, ip_address: str, hostname: str | None = None
) -> int:
    hostname = _normalize_hostname(ip_address, hostname)
    insert_query = connection.execute(
        "INSERT INTO hosts (ip_address, hostname) VALUES (?, ?);",
        (ip_address, hostname),
    )
    try:
        host_id = insert_query.lastrowid
    finally:
        insert_query.close()

    if host_id is None:
        raise RuntimeError("Failed to retrieve host ID after insertion")

    return host_id


def update_host_hostname(
    connection: sqlite3.Connection, ip_address: str, hostname: str | None
) -> bool:
    hostname = _normalize_hostname(ip_address, hostname)
    update_query = connection.execute(
        "UPDATE hosts SET hostname = ? WHERE ip_address = ?;", (hostname, ip_address)
    )
    try:
        return update_query.rowcount == 1
    finally:
        update_query.close()


def delete_host(connection: sqlite3.Connection, ip_address: str) -> bool:
    delete_query = connection.execute(
        "DELETE FROM hosts WHERE ip_address = ?;", (ip_address,)
    )
    try:
        return delete_query.rowcount == 1
    finally:
        delete_query.close()


def save_monitoring_job(
    connection: sqlite3.Connection, host_id: int, interval: int
) -> None:
    insert_query = connection.execute(
        """
        INSERT INTO monitoring_jobs (host_id, interval)
        VALUES (?, ?)
        ON CONFLICT(host_id) DO UPDATE
        SET interval = excluded.interval;
        """,
        (host_id, interval),
    )
    insert_query.close()


def get_saved_monitoring_jobs(connection: sqlite3.Connection) -> list[dict]:
    select_query = connection.execute(
        "SELECT monitoring_jobs.host_id,hosts.ip_address,hosts.hostname,monitoring_jobs.interval,monitoring_jobs.paused,monitoring_jobs.last_run_time FROM monitoring_jobs JOIN hosts ON hosts.id = monitoring_jobs.host_id ORDER BY monitoring_jobs.host_id;"
    )
    try:
        fetch_results = select_query.fetchall()
        res = [
            {
                "host_id": row[0],
                "ip_address": row[1],
                "hostname": row[2],
                "interval": row[3],
                "paused": bool(row[4]),
                "last_run_time": row[5],
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return res


def update_monitoring_job_interval(
    connection: sqlite3.Connection, host_id: int, interval: int
) -> bool:
    update_query = connection.execute(
        "UPDATE monitoring_jobs SET interval = ? WHERE host_id = ?;",
        (interval, host_id),
    )
    try:
        return update_query.rowcount == 1
    finally:
        update_query.close()


def update_monitoring_job_paused(
    connection: sqlite3.Connection, host_id: int, paused: bool
) -> bool:
    update_query = connection.execute(
        "UPDATE monitoring_jobs SET paused = ? WHERE host_id = ?;", (paused, host_id)
    )
    try:
        return update_query.rowcount == 1
    finally:
        update_query.close()


def update_monitoring_job_last_run(
    connection: sqlite3.Connection, host_id: int, timestamp: str
) -> bool:
    update_query = connection.execute(
        "UPDATE monitoring_jobs SET last_run_time = ? WHERE host_id = ?;",
        (timestamp, host_id),
    )
    try:
        return update_query.rowcount == 1
    finally:
        update_query.close()


def delete_saved_monitoring_job(connection: sqlite3.Connection, host_id: int) -> bool:
    delete_query = connection.execute(
        "DELETE FROM monitoring_jobs WHERE host_id = ?;", (host_id,)
    )
    try:
        return delete_query.rowcount == 1
    finally:
        delete_query.close()


def get_latest_icmp_summary(connection: sqlite3.Connection) -> list[dict]:
    select_query = connection.execute("""WITH ranked_measurements AS (
        SELECT *,
            ROW_NUMBER() OVER (
                PARTITION BY host_id
                ORDER BY timestamp DESC, id DESC
            ) AS rn
        FROM icmp_statistics
    )
    SELECT
        h.id AS host_id,
        h.ip_address,
        m.timestamp,
        m.rtt_min,
        m.rtt_max,
        m.rtt_avg,
        100.0 * (m.packets_sent - m.packets_received)
            / m.packets_sent AS packet_loss
    FROM hosts AS h
    LEFT JOIN ranked_measurements AS m
        ON h.id = m.host_id AND m.rn = 1
    ORDER BY h.id;""")
    try:
        fetched_results = select_query.fetchall()
        results = [
            {
                "host_id": row[0],
                "ip_address": row[1],
                "timestamp": row[2],
                "rtt_min": row[3],
                "rtt_max": row[4],
                "rtt_avg": row[5],
                "packet_loss": row[6],
            }
            for row in fetched_results
        ]
    finally:
        select_query.close()
    return results


def get_alert_by_id(connection: sqlite3.Connection, alert_id: int) -> dict | None:
    if alert_id <= 0:
        raise ValueError("Alert ID must be greater than zero")
    select_query = connection.execute(
        "SELECT id, host_id, alert_type, severity, triggered_at, "
        "resolved_at, acknowledged_at FROM alerts WHERE id = ?;",
        (alert_id,),
    )
    try:
        res = select_query.fetchone()
        if res is None:
            return None
        return {
            "id": res[0],
            "host_id": res[1],
            "alert_type": res[2],
            "severity": res[3],
            "triggered_at": res[4],
            "resolved_at": res[5],
            "acknowledged_at": res[6],
        }
    finally:
        select_query.close()
