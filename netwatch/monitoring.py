import time

from .dns import resolve_hostname
from .icmp import measure_statistics


def monitor_host(hostname: str) -> dict | None:
    addresses = resolve_hostname(hostname)
    if not addresses:
        return None
    ip = addresses[0]
    results = measure_statistics(ip)
    return results


def monitor_continuous(
    hostname: str, interval: float = 5.0, cycles: int = 3
) -> list[dict | None]:
    results = []
    for i in range(cycles):
        result = monitor_host(hostname)
        results.append(result)
        if i < cycles - 1:
            time.sleep(interval)
    return results
