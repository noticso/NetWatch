import psutil
import socket
import ipaddress


def get_active_interfaces() -> list[dict]:
    stats = psutil.net_if_stats()
    addresses = psutil.net_if_addrs()
    interfaces = []
    for iface, info in stats.items():
        if not info.isup:
            continue
        iface_addresses = addresses.get(iface, [])
        mac_address = None
        for address in iface_addresses:
            if address.family == psutil.AF_LINK:
                mac_address = address.address
                break

        for address in iface_addresses:
            if address.family == socket.AF_INET:
                if address.netmask is not None:
                    ip = ipaddress.IPv4Address(address.address)
                    if(ip.is_loopback or ip.is_link_local or ip.is_unspecified):
                        continue
                    interfaces.append({
                        "name": iface,
                        "ip_address" : str(ip),
                        "netmask": address.netmask,
                        "mac_address": mac_address,
                        "speed": info.speed,
                        "mtu": info.mtu
                    })
    return interfaces

def get_local_networks() -> list[dict]:
    interfaces = get_active_interfaces()
    networks = []
    for interface in interfaces:
        network = ipaddress.IPv4Network(
            f"{interface['ip_address']}/{interface['netmask']}",
            strict=False
        )
        networks.append(
            {
                **interface,
                "subnet": str(network)
            }
        )
    return networks

def get_primary_ip()-> str | None:
    try: 
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return None
        
def get_primary_network() -> dict | None:
    ip = get_primary_ip()
    if not ip:
        return None
    networks = get_local_networks()
    for network in networks:
        if network["ip_address"] == ip:
            return network
    return None 

