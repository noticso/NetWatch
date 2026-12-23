import logging
from collections.abc import Callable

from netwatch.advanced_discovery import discover_advanced
from netwatch.alerts import process_alerts
from netwatch.arp import validate_arp_subnet, validate_local_network

from .database import (
    database_transaction,
    get_alert_config,
    get_utc_timestamp,
    save_icmp_statistics,
    save_network_scan,
    save_tcp_scan,
    upsert_host,
)
from .discovery import (
    discover_hosts,
    enrich_discovered_hosts,
    get_subnet_hosts,
    scan_host,
)
from .dns import resolve_allowed_ipv4_addresses
from .icmp import measure_statistics
from .interfaces import get_primary_network

logger = logging.getLogger(__name__)


def _dispatch_event(
    event_callback: Callable[[dict], None] | None, message: dict, error_message: str
) -> None:
    if event_callback is None:
        return
    try:
        event_callback(message)
    except Exception:
        logger.exception(error_message)


def monitor_and_save(
    db_path: str, hostname: str, event_callback: Callable[[dict], None] | None = None
) -> dict | None:
    ip_addresses = resolve_allowed_ipv4_addresses(hostname)
    if not ip_addresses:
        return None
    ip_address = ip_addresses[0]
    stats = measure_statistics(ip_address)
    timestamp = get_utc_timestamp()
    with database_transaction(db_path) as connection:
        host_id = upsert_host(connection, ip_address, hostname)
        save_icmp_statistics(connection, host_id, timestamp, stats)
        config = get_alert_config(connection)
        alerts_events = process_alerts(connection, host_id, stats, timestamp, **config)
    _dispatch_event(
        event_callback,
        {
            "event": "ICMP_UPDATE",
            "data": {
                "host_id": host_id,
                "hostname": hostname,
                "ip_address": ip_address,
                "timestamp": timestamp,
                "statistics": stats,
            },
        },
        "Failed to dispatch ICMP update",
    )
    if alerts_events:
        _dispatch_event(
            event_callback,
            {
                "event": "ALERT_UPDATE",
                "data": {
                    "host_id": host_id,
                    "hostname": hostname,
                    "ip_address": ip_address,
                    "timestamp": timestamp,
                    "alerts": alerts_events,
                },
            },
            "Failed to dispatch alert update",
        )
        _dispatch_event(
            event_callback,
            {
                "event": "NOTIFICATION_UPDATE",
                "data": {
                    "host_id": host_id,
                    "timestamp": timestamp,
                    "new_notifications": len(alerts_events),
                },
            },
            "Failed to dispatch notification update",
        )
    return stats


def discover_and_save(
    db_path: str, subnet: str, timeout: float = 1.0, max_workers: int = 20
) -> list[dict]:
    if not get_subnet_hosts(subnet):
        raise ValueError("Invalid or unsupported subnet")
    hosts = discover_hosts(subnet, timeout, max_workers)
    hosts = enrich_discovered_hosts(hosts, max_workers)
    timestamp = get_utc_timestamp()
    with database_transaction(db_path) as connection:
        save_network_scan(connection, timestamp, subnet, max_workers, timeout, hosts)

    return hosts


def scan_and_save(
    db_path: str, host: str, ports: list[int], timeout: float = 2.0
) -> dict | None:
    hosts = resolve_allowed_ipv4_addresses(host)
    if not hosts:
        return None
    ip_address = hosts[0]
    scan_results = scan_host(ip_address, ports, timeout)
    timestamp = get_utc_timestamp()
    with database_transaction(db_path) as connection:
        save_tcp_scan(connection, timestamp, timeout, scan_results)
    return {**scan_results, "host": host, "ip_address": ip_address}


def discover_local_and_save(
    db_path: str, timeout: float = 1.0, max_workers: int = 20
) -> list[dict]:
    network = get_primary_network()
    if network is None:
        raise RuntimeError("Unable to detect primary network")
    subnet = network["subnet"]
    hosts = discover_and_save(db_path, subnet, timeout, max_workers)
    return hosts


def discover_advanced_and_save(
    db_path: str,
    subnet: str,
    local_subnet: str,
    source_ip: str,
    timeout: float = 1.0,
    max_workers: int = 20,
    tcp_ports: list[int] | None = None,
) -> list[dict]:
    if not validate_local_network(source_ip, local_subnet) or not validate_arp_subnet(
        subnet, local_subnet
    ):
        raise ValueError("Invalid subnet or local network configuration")
    hosts = discover_advanced(
        subnet, local_subnet, source_ip, timeout, max_workers, tcp_ports
    )
    hosts = enrich_discovered_hosts(hosts, max_workers)
    timestamp = get_utc_timestamp()
    with database_transaction(db_path) as connection:
        save_network_scan(connection, timestamp, subnet, max_workers, timeout, hosts)
    return hosts


def discover_advanced_local_and_save(
    db_path: str,
    timeout: float = 1.0,
    max_workers: int = 20,
    tcp_ports: list[int] | None = None,
) -> list[dict]:
    network = get_primary_network()
    if network is None:
        raise RuntimeError("Unable to detect primary network")
    subnet = network["subnet"]
    ip_address = network["ip_address"]
    return discover_advanced_and_save(
        db_path, subnet, subnet, ip_address, timeout, max_workers, tcp_ports
    )
