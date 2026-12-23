from scapy.all import Ether, ARP, srp, conf, get_if_hwaddr
import ipaddress

from .discovery import get_subnet_hosts
from .interfaces import get_local_networks

def build_arp_request(    
        target_ip: str | list[str],
        source_ip: str | None = None,
        source_mac: str | None = None):
    ethernet = Ether(dst="ff:ff:ff:ff:ff:ff")
    arp_request = ARP(pdst=target_ip)
    if source_ip is not None:
        arp_request.psrc = source_ip
    if source_mac is not None:
        ethernet.src = source_mac
        arp_request.hwsrc = source_mac
    return ethernet / arp_request

def validate_arp_response(received, target_ip: str) -> bool:
    return received.haslayer(ARP) and received[ARP].op == 2 and received[ARP].psrc == target_ip

def get_scapy_interface(ip_address: str) -> str | None:
    count = 0
    for iface in conf.ifaces.values():
        if ip_address in iface.ips.get(4, []):
                res = iface.network_name
                count += 1
    if count != 1:
        return None
    else:
        return res

def get_interface_mac(interface: str) -> str | None:
    try:
        return get_if_hwaddr(interface)
    except ValueError:
        return None

def discover_arp_host(
    target_ip: str,
    timeout: float = 1.0,
    interface: str | None = None,
    source_ip: str | None = None
) -> dict | None:
    source_mac = None
    if interface is not None:
        source_mac = get_interface_mac(interface)
        if source_mac is None:
            return None
    arp_req = build_arp_request(target_ip, source_ip, source_mac)
    answered, unanswered = srp(arp_req, timeout=timeout, verbose=False, iface=interface)
    if not answered:
        return None
    for sent, received in answered:
        if validate_arp_response(received, target_ip):
            return {
                "ip": received.psrc,
                "mac" : received.hwsrc
            }
    return None

def build_arp_scan_request(
    subnet: str,
    source_ip: str | None = None,
    source_mac: str | None = None,
    target_hosts: list[str] | None = None
):
    hosts = get_subnet_hosts(subnet)

    if target_hosts is not None:
        target_set = set(target_hosts)
        hosts = [host for host in hosts if host in target_set]

    if source_ip in hosts:
        hosts.remove(source_ip)

    if not hosts:
        return None

    return build_arp_request(hosts, source_ip, source_mac)

def validate_arp_subnet(subnet: str, local_subnet: str) -> bool:
    try:
        net_s = ipaddress.IPv4Network(subnet)
        net_l = ipaddress.IPv4Network(local_subnet)
        if not net_s.subnet_of(net_l):
            return False
        if net_s.num_addresses > 4096:
            return False
        return True
    except ValueError:
        return False

def discover_arp_subnet(
    subnet: str,
    local_subnet: str,
    source_ip: str,
    timeout: float = 1.0,
    target_hosts: list[str] | None = None
) -> list[dict]:
    if not validate_arp_subnet(subnet, local_subnet):
        return []
    if not validate_local_network(source_ip, local_subnet):
        return []
    try:
        if not (ipaddress.ip_address(source_ip) in ipaddress.ip_network(local_subnet)):
            return []
    except ValueError:
        return []
    iface = get_scapy_interface(source_ip)
    if iface is None:
        return []
    mac = get_interface_mac(iface)
    if mac is None:
        return []
    requests = build_arp_scan_request(subnet, source_ip, mac, target_hosts)
    if requests is None:
        return []
    answered, unanswered = srp(requests, timeout=timeout, verbose=False, iface=iface)
    hosts = []
    seen_ips = set()
    for sent, received in answered:
        if validate_arp_response(received, sent[ARP].pdst):
            if received.psrc not in seen_ips:
                seen_ips.add(received.psrc)
                hosts.append({
                    "ip": received.psrc,
                    "mac": received.hwsrc
                })
    return hosts

def validate_local_network(
    source_ip: str,
    local_subnet: str
) -> bool:
    networks = get_local_networks()
    for network in networks:
        if network["ip_address"] == source_ip and network["subnet"] == local_subnet:
            return True
    return False