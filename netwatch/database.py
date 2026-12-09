import sqlite3
from datetime import datetime, timezone

def get_connection(db_path: str) -> sqlite3.Connection:
    connection = sqlite3.connect(db_path)
    connection.execute("PRAGMA foreign_keys = ON")
    return connection

def initialize_database(db_path: str, schema_path: str) -> None:
    connection = get_connection(db_path)
    try: 
        with open(schema_path, "r", encoding="utf-8") as file:
            schema = file.read()
            connection.executescript(schema)
    finally:
        connection.close()

def upsert_host(connection: sqlite3.Connection, ip_address: str, hostname: str | None = None) -> int:
    upsert_query = connection.execute("INSERT INTO hosts (ip_address, hostname) VALUES (?, ?) ON CONFLICT(ip_address) DO UPDATE SET hostname = excluded.hostname WHERE excluded.hostname IS NOT NULL;", (ip_address, hostname))
    upsert_query.close()
    select_query = connection.execute("SELECT id FROM hosts WHERE ip_address = ?;", (ip_address,))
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

def save_icmp_statistics(connection: sqlite3.Connection, host_id: int, timestamp: str, statistics: dict) -> int:
    insert_query = connection.execute("INSERT INTO icmp_statistics (host_id,timestamp,packets_sent,packets_received,rtt_min,rtt_max,rtt_avg) VALUES (?, ?, ?, ?, ?, ?, ?);", 
                                      (host_id, timestamp, statistics["packets_sent"], statistics["packets_received"], statistics["rtt_min"], statistics["rtt_max"], statistics["rtt_avg"]))
    try:
        res = insert_query.lastrowid
    finally:
        insert_query.close()
    if res is None:
        raise RuntimeError("Failed to retrieve ICMP statistics ID after insertion")
    return res

def save_network_scan(connection: sqlite3.Connection, timestamp: str, subnet: str, max_workers: int, timeout: float, hosts: list[dict]) -> int:
    insert_query = connection.execute("INSERT INTO network_scans (timestamp,subnet,max_workers,timeout) VALUES (?, ?, ?, ?);",
                                      (timestamp, subnet, max_workers, timeout))
    try:
        network_scan_id = insert_query.lastrowid
    finally:
        insert_query.close()    
    if network_scan_id is None: 
        raise RuntimeError("Failed to retrieve network scan ID after insertion")
    parameters = []
    for host in hosts:
        host_id = upsert_host(connection, host["ip"])
        parameters.append((network_scan_id, host_id, host["rtt"]))
    insert_hosts_query = connection.executemany("INSERT INTO network_scan_hosts (network_scan_id,host_id,rtt)VALUES (?, ?, ?);", parameters)
    insert_hosts_query.close()
    return network_scan_id
    
def save_tcp_scan(connection: sqlite3.Connection, timestamp: str, timeout: float, scan_results: dict) -> int:
    host_id = upsert_host(connection, scan_results["host"])
    insert_query = connection.execute("INSERT INTO tcp_scans (host_id, timestamp, timeout) VALUES (?, ?, ?);", (host_id, timestamp, timeout))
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
        parameters.append((tcp_scan_id, port,status,banner))
    insert_results_query = connection.executemany("INSERT INTO tcp_results (tcp_scan_id, port, status, banner) VALUES (?, ?, ?, ?);", parameters)
    insert_results_query.close()
    return tcp_scan_id

def get_hosts(connection: sqlite3.Connection) -> list[dict]:
    select_query = connection.execute("SELECT id, ip_address, hostname FROM hosts ORDER BY id;")
    try:
        fetch_results = select_query.fetchall()
        hosts = [
            {
                "id": row[0],
                "ip_address": row[1],
                "hostname": row[2]
            }
            for row in fetch_results
        ]    
    finally:
        select_query.close()
    return hosts

def get_icmp_history(connection: sqlite3.Connection, host_id: int, limit: int = 100) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute("SELECT id, host_id, timestamp, packets_sent, packets_received, rtt_min, rtt_max, rtt_avg FROM icmp_statistics WHERE host_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?;", (host_id, limit))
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
                "packet_loss": ((row[3]-row[4])/row[3]) * 100,
                "rtt_min": row[5],
                "rtt_max": row[6],
                "rtt_avg": row[7]
            }
            for row in fetch_results
        ]  
    finally:
        select_query.close()
    return icmps

def get_network_scans(connection: sqlite3.Connection, limit: int = 100) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute("SELECT id, timestamp, subnet, max_workers, timeout FROM network_scans ORDER BY timestamp DESC, id DESC LIMIT ?;", (limit,))
    try:
        fetch_results = select_query.fetchall()
        scans = [
            {
                "id": row[0],
                "timestamp" : row[1],
                "subnet": row[2],
                "max_workers": row[3],
                "timeout": row[4]
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return scans

def get_network_scan_hosts(connection: sqlite3.Connection, scan_id: int) -> list[dict]:
    select_query = connection.execute("SELECT hosts.id, hosts.ip_address, hosts.hostname, network_scan_hosts.rtt FROM network_scan_hosts JOIN hosts ON hosts.id = network_scan_hosts.host_id WHERE network_scan_hosts.network_scan_id = ? ORDER BY hosts.id;", (scan_id, ))
    try:
        fetch_results = select_query.fetchall()
        hosts = [
            {
                "host_id" : row[0],
                "ip_address": row[1],
                "hostname": row[2],
                "rtt": row[3]
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return hosts

def get_tcp_scans(connection: sqlite3.Connection, host_id: int, limit: int = 100) -> list[dict]:
    if limit <= 0:
        raise ValueError("Limit must be greater than zero")
    select_query = connection.execute("SELECT id, host_id, timestamp, timeout FROM tcp_scans WHERE host_id = ? ORDER BY timestamp DESC, id DESC LIMIT ?;", (host_id, limit))
    try:
        fetch_results = select_query.fetchall()
        scans = [
            {
                "id" : row[0],
                "host_id": row[1],
                "timestamp": row[2],
                "timeout": row[3]
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return scans

def get_tcp_scan_results(connection: sqlite3.Connection, scan_id: int) -> list[dict]:
    select_query = connection.execute("SELECT id, tcp_scan_id, port, status, banner FROM tcp_results WHERE tcp_scan_id = ? ORDER BY id;", (scan_id, ))
    try:
        fetch_results = select_query.fetchall()
        results = [
            {
                "id" : row[0],
                "tcp_scan_id": row[1],
                "port": row[2],
                "status": row[3],
                "banner": row[4]
            }
            for row in fetch_results
        ]
    finally:
        select_query.close()
    return results  