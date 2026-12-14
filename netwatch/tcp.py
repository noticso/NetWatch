import errno
import socket
WSAECONNREFUSED = 10061
WSAETIMEDOUT = 10060

TCP_ERROR_MAP = {
    0: "open",
    errno.ECONNREFUSED: "closed",
    errno.ETIMEDOUT: "timeout",
    WSAECONNREFUSED: "closed",
    WSAETIMEDOUT: "timeout"
}

def check_tcp_port(host: str, port: int, timeout: float = 2.0) -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)

            connection_result = sock.connect_ex((host, port))
            return TCP_ERROR_MAP.get(connection_result, "unknown")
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

