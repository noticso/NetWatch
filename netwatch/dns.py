import socket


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
