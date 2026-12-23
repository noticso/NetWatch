import socket

from .validation import is_allowed_ipv4_target, is_valid_target


def resolve_hostname(hostname: str) -> list[str]:
    try:
        results = socket.getaddrinfo(
            hostname, None, family=socket.AF_INET, type=socket.SOCK_STREAM
        )

        addresses: dict[str, None] = {}

        for result in results:
            ip_address = result[4][0]

            if isinstance(ip_address, str):
                addresses[ip_address] = None

        return list(addresses)

    except socket.gaierror:
        return []


def resolve_ip(ip_address: str) -> str | None:
    try:
        result = socket.gethostbyaddr(ip_address)
        hostname = result[0]
        if hostname == ip_address or not hostname:
            return None
        return hostname
    except OSError:
        return None


def resolve_allowed_ipv4_addresses(hostname: str) -> list[str]:
    if not is_valid_target(hostname):
        return []

    hosts = resolve_hostname(hostname)

    return [host for host in hosts if is_allowed_ipv4_target(host)]
