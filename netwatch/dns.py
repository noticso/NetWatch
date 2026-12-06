import socket


def resolve_hostname(hostname: str) -> list[str]:
    try:
        results = socket.getaddrinfo(hostname, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
        addresses = set()
        for result in results:
            addresses.add(result[4][0])
        return list(addresses)
    except socket.gaierror:
        return []
