from netwatch.advanced_discovery import discover_advanced
from netwatch.alerts import process_alerts
from netwatch.arp import validate_arp_subnet, validate_local_network
from .dns import resolve_hostname
from .icmp import measure_statistics
from .discovery import discover_hosts, enrich_discovered_hosts, get_subnet_hosts, scan_host
from .database import (
    get_connection,
    get_utc_timestamp,
    upsert_host,
    save_icmp_statistics,
    save_network_scan,
    save_tcp_scan,
    get_alert_config
)
from .interfaces import get_primary_network
from collections.abc import Callable
import logging

logger = logging.getLogger(__name__)

def monitor_and_save(db_path: str, hostname:str, event_callback: Callable[[dict], None] | None = None) -> dict | None:
    ip_addresses = resolve_hostname(hostname)
    if not ip_addresses:
        return None
    ip_address = ip_addresses[0]
    stats = measure_statistics(ip_address)
    timestamp = get_utc_timestamp()
    connection = get_connection(db_path)
    try: 
        host_id = upsert_host(connection, ip_address, hostname)
        save_icmp_statistics(connection, host_id, timestamp, stats)
        config = get_alert_config(connection)
        alerts_events = process_alerts(connection, host_id, stats, timestamp, **config)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    try:
        if event_callback is not None:
            event_callback({
                "event": "ICMP_UPDATE",
                "data": {
                    "host_id": host_id,
                    "hostname": hostname,
                    "ip_address": ip_address,
                    "timestamp": timestamp,
                    "statistics" : stats
                    }
            })
    except Exception:
        logger.exception("Failed to dispatch ICMP update")
    try:
        if event_callback is not None and alerts_events:
            event_callback({
                "event": "ALERT_UPDATE",
                "data": {
                    "host_id": host_id,
                    "hostname": hostname,
                    "ip_address": ip_address,
                    "timestamp": timestamp,
                    "alerts" : alerts_events
                    }
            })
    except Exception:
        logger.exception("Failed to dispatch alert update")
    try:
        if event_callback is not None and alerts_events:
            event_callback({
                "event": "NOTIFICATION_UPDATE",
                "data": {
                    "host_id": host_id,
                    "timestamp": timestamp,
                    "new_notifications" : len(alerts_events)
                    }
            })
    except Exception:
        logger.exception("Failed to dispatch notification update")
    return stats

def discover_and_save(db_path: str, subnet: str, timeout: float = 1.0, max_workers: int = 20) -> list[dict]:
    if not get_subnet_hosts(subnet):
        raise ValueError("Invalid or unsupported subnet")
    hosts = discover_hosts(subnet, timeout, max_workers)
    hosts = enrich_discovered_hosts(hosts, max_workers)
    timestamp = get_utc_timestamp()
    connection = get_connection(db_path)
    try:
        save_network_scan(connection, timestamp, subnet, max_workers, timeout, hosts)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return hosts

def scan_and_save(db_path: str, host:str, ports: list[int], timeout: float=2.0)-> dict:
    scan_results = scan_host(host, ports, timeout)
    timestamp = get_utc_timestamp()
    connection = get_connection(db_path)
    try:
        save_tcp_scan(connection, timestamp, timeout, scan_results)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return scan_results

def discover_local_and_save(db_path: str, timeout: float = 1.0, max_workers: int = 20) -> list[dict]: 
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
    tcp_ports: list[int] | None = None
) -> list[dict]:
    if not validate_local_network(source_ip, local_subnet) or not validate_arp_subnet(subnet, local_subnet):
        raise ValueError("Invalid subnet or local network configuration")
    hosts = discover_advanced(
        subnet,
        local_subnet,
        source_ip,
        timeout,
        max_workers,
        tcp_ports
    )
    hosts = enrich_discovered_hosts(hosts, max_workers)
    timestamp = get_utc_timestamp()
    connection = get_connection(db_path)
    try:
        save_network_scan(connection, timestamp, subnet, max_workers, timeout, hosts)
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
    return hosts

def discover_advanced_local_and_save(
    db_path: str,
    timeout: float = 1.0,
    max_workers: int = 20,
    tcp_ports: list[int] | None = None
) -> list[dict]:
    network = get_primary_network()
    if network is None:
        raise RuntimeError("Unable to detect primary network")
    subnet = network["subnet"]
    ip_address = network["ip_address"]
    return discover_advanced_and_save(db_path, subnet, subnet, ip_address, timeout, max_workers, tcp_ports)