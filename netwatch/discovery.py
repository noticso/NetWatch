import ipaddress
from concurrent.futures import ThreadPoolExecutor, as_completed

from .dns import resolve_ip
from .icmp import measure_rtt
from .interfaces import get_primary_network
from .oui import identify_vendor
from .services import identify_service
from .tcp import check_tcp_port, discover_tcp_host


def get_subnet_hosts(subnet: str) -> list[str]:
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        if network.version != 4:
            raise ValueError("The subnet must be IPv4")
        if network.num_addresses > 4096:
            raise ValueError("The subnet is too large; maximum 4096 addresses")
        return [str(address) for address in network.hosts()]
    except ValueError:
        return []


def discover_hosts(
    subnet: str,
    timeout: float = 1.0,
    max_workers: int = 20,
    target_hosts: list[str] | None = None,
) -> list[dict]:
    hosts = get_subnet_hosts(subnet)
    futures = {}
    if target_hosts is not None:
        target_set = set(target_hosts)
        hosts = [host for host in hosts if host in target_set]
    if not hosts:
        return []
    results: list[dict | None] = [None] * len(hosts)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for index, host in enumerate(hosts):
            future = executor.submit(measure_rtt, host, timeout=timeout)
            futures[future] = (index, host)
        for future in as_completed(futures):
            rtt = future.result()
            if rtt is not None:
                index, host = futures[future]
                results[index] = {"ip": host, "rtt": rtt}
        return [result for result in results if result is not None]


def scan_ports(
    host: str, ports: list[int], timeout: float = 2.0, max_workers: int = 20
) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {}
        results: list[dict | None] = [None] * len(ports)
        for index, port in enumerate(ports):
            future = executor.submit(check_tcp_port, host, port, timeout)
            futures[future] = (index, port)
        for future in as_completed(futures):
            index, port = futures[future]
            status = future.result()
            results[index] = {"port": port, "status": status}
        if any(result is None for result in results):
            raise RuntimeError("Incomplete TCP scan results")

        return [result for result in results if result is not None]


def scan_host(host: str, ports: list[int], timeout: float = 2.0) -> dict:
    port_results: list[dict] = []
    res = {"host": host, "ports": port_results}
    scan_results = scan_ports(host, ports, timeout)
    for port in scan_results:
        if port["status"] == "open":
            service = identify_service(host, port["port"], timeout)
        else:
            service = {"service": None, "banner": None}
        port_results.append(
            {
                "port": port["port"],
                "status": port["status"],
                "service": service["service"],
                "banner": service["banner"],
            }
        )

    return res


def discover_local_network(timeout: float = 1.0, max_workers: int = 20) -> list[dict]:
    network = get_primary_network()
    if network is None:
        raise RuntimeError("Unable to detect primary network")
    subnet = network["subnet"]
    if not get_subnet_hosts(subnet):
        raise RuntimeError("Invalid or unsupported subnet")
    return discover_hosts(subnet, timeout, max_workers)


def discover_tcp_hosts(
    hosts: list[str], ports: list[int], timeout: float = 1.0, max_workers: int = 20
) -> list[dict]:
    futures = {}
    results: list[dict | None] = [None] * len(hosts)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for index, host in enumerate(hosts):
            future = executor.submit(discover_tcp_host, host, ports, timeout)
            futures[future] = (index, host)
        for future in as_completed(futures):
            index, host = futures[future]
            is_reachable = future.result()
            if is_reachable:
                results[index] = {"ip": host}
        return [result for result in results if result is not None]


def get_remaining_hosts(hosts: list[str], discovered_hosts: list[dict]) -> list[str]:
    seen_ips = set()
    remaining_hosts = []
    for discovered_host in discovered_hosts:
        seen_ips.add(discovered_host["ip"])
    for host in hosts:
        if host not in seen_ips:
            remaining_hosts.append(host)
    return remaining_hosts


def enrich_discovered_hosts(hosts: list[dict], max_workers: int = 20) -> list[dict]:
    if hosts == []:
        return []
    futures = {}
    results: list[dict | None] = [None] * len(hosts)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for index, host in enumerate(hosts):
            future = executor.submit(resolve_ip, host["ip"])
            futures[future] = (index, host)
        for future in as_completed(futures):
            hostname = future.result()
            index, host = futures[future]
            results[index] = {
                **host,
                "hostname": hostname,
                "vendor": identify_vendor(host.get("mac")),
            }
    return [result for result in results if result is not None]
