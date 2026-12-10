from netwatch.arp import discover_arp_subnet, validate_arp_subnet, validate_local_network
from netwatch.discovery import discover_hosts, discover_tcp_hosts, get_remaining_hosts, get_subnet_hosts


def discover_advanced(
    subnet: str,
    local_subnet: str,
    source_ip: str,
    timeout: float = 1.0,
    max_workers: int = 20,
    tcp_ports: list[int] | None = None
) -> list[dict]:
    if not validate_arp_subnet(subnet, local_subnet):
        return []
    if not validate_local_network(source_ip, local_subnet):
        return []
    if tcp_ports is None:
        tcp_ports = [80, 443, 22]
    subnet_hosts = get_subnet_hosts(subnet)
    if source_ip in subnet_hosts:
        subnet_hosts.remove(source_ip)
    if not subnet_hosts:
        return []
    icmp_hosts = discover_hosts(subnet, timeout, max_workers, subnet_hosts)
    remaining_hosts = get_remaining_hosts(subnet_hosts, icmp_hosts)
    arp_hosts = discover_arp_subnet(subnet, local_subnet, source_ip, timeout, remaining_hosts)
    remaining_hosts = get_remaining_hosts(remaining_hosts, arp_hosts)
    tcp_hosts = discover_tcp_hosts(remaining_hosts, tcp_ports, timeout, max_workers)
    return aggregate_discovery_results(icmp_hosts, arp_hosts, tcp_hosts)

def aggregate_discovery_results(
    icmp_hosts: list[dict],
    arp_hosts: list[dict],
    tcp_hosts: list[dict]
) -> list[dict]:
    res = [
        {
            "ip": row["ip"],
            "mac": None,
            "rtt": row["rtt"],
            "discovery_method": "ICMP"
        }
        for row in icmp_hosts
    ]
    res.extend(
        {
            "ip": row["ip"],
            "mac": row["mac"],
            "rtt": None,
            "discovery_method": "ARP"
        }
        for row in arp_hosts
    )
    res.extend(
        {
            "ip": row["ip"],
            "mac": None,
            "rtt": None,
            "discovery_method": "TCP"
        }
        for row in tcp_hosts
    )
    return res