import socket

COMMON_PORTS = {
    21: "ftp",
    22: "ssh",
    23: "telnet",
    25: "smtp",
    53: "dns",
    80: "http",
    110: "pop3",
    143: "imap",
    443: "https",
    445: "smb",
    3306: "mysql",
    3389: "rdp",
    5432: "postgresql",
    8080: "http-alt",
}


def get_service_name(port: int) -> str:
    return COMMON_PORTS.get(port, "unknown")


def grab_banner(host: str, port: int, timeout: float = 2.0) -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host, port))
            res_byte = sock.recv(1024)
            banner = res_byte.decode("utf-8", errors="replace").strip()
            if not banner:
                return None
            return banner
    except (OSError, ValueError, OverflowError):
        return None


def identify_service(host: str, port: int, timeout: float = 2.0) -> dict:
    return {
        "service": get_service_name(port),
        "banner": grab_banner(host, port, timeout),
    }
