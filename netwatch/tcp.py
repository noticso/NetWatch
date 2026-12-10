from concurrent import futures
from concurrent.futures import ThreadPoolExecutor, as_completed
import errno
import socket


def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)

            connection_result = sock.connect_ex((host, port))
            match connection_result:
                case 0:
                    return "open"
                case errno.ECONNREFUSED:
                    return "closed"
                case errno.ETIMEDOUT:
                    return "timeout"
                case _:
                    return "unknown"
    except TimeoutError:
        return "timeout"
    except (OSError, ValueError, OverflowError):
        return "unknown"

def discover_tcp_host(
        host: str,
        ports: list[int],
        timeout: float = 1.0

) -> bool:
    for port in ports:
        if check_tcp_port(host, port, timeout) in ("open", "closed"):
            return True
    return False

