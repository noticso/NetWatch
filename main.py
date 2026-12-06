import socket
import struct
import time
import ipaddress
import errno
import secrets
from concurrent.futures import ThreadPoolExecutor, as_completed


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
    8080: "http-alt"
}
def calculate_checksum(data):
    if len(data) % 2 != 0:
        data += b'\x00'
    total = 0
    for i in range(0, len(data), 2):
        total += data[i] * 256 + data[i+1]
    while total > 65535:
        low_word = total % 65536
        carry = total // 65536
        total = low_word + carry
    return 65535 - total

def measure_rtt(server_ip: str, payload: bytes = b"NetWatch", timeout: float = 1.0) -> float | None:
    identifier = secrets.randbelow(2**16)
    sequence_number = secrets.randbelow(2**16)
    header = struct.pack(
        "!BBHHH",
        8, # type: ECHO_REQUEST
        0, # CODE
        0, # temporary checksum
        identifier,
        sequence_number
    )
    message = header + payload
    checksum = calculate_checksum(message)
    header = struct.pack(
        "!BBHHH",
        8, # type: ECHO_REQUEST
        0, # CODE
        checksum,
        identifier,
        sequence_number
    )
    message = header + payload
    with socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP) as sock:
        sock.settimeout(timeout)
        sent_at = time.monotonic()
        deadline = sent_at + timeout
        sock.sendto(message, (server_ip, 0))
        while True:
            remaining_time = deadline - time.monotonic()
            if remaining_time <= 0:
                return None
            sock.settimeout(remaining_time)
            try:
                packet, sender = sock.recvfrom(65535)
                received_at = time.monotonic()
            except socket.timeout:
                return None
            if len(packet) < 20: # The IP header is at least 20 bytes.
                continue
            ihl = packet[0] & 15 # Mask the low four bits to read the IP header length (IHL).
            ip_header_length = ihl * 4
            if ihl < 5: # The IP header is at least 20 bytes, so IHL is at least 5.
                continue
            if len(packet) < ip_header_length + 8:
                continue
            icmp_message = packet[ip_header_length:] # Slice out the ICMP message.
            message_type,code, received_checksum, received_identifier, received_sequence = (
                 struct.unpack("!BBHHH", icmp_message[:8]) # Inverse of struct.pack.
            )
            matching_reply = (
                message_type == 0
                and code == 0
                and received_identifier == identifier
                and received_sequence == sequence_number
                and sender[0] == server_ip
                )
            valid_checksum = calculate_checksum(icmp_message) == 0
            # Ignore packets that are not valid replies to this request.
            if not matching_reply or not valid_checksum:
                continue
            # Measure the RTT and stop waiting once a valid reply arrives.
            rtt_ms = (received_at - sent_at) * 1000
            return rtt_ms

def measure_statistics(server_ip: str, payload: bytes = b"NetWatch", timeout: float = 1.0, attempts: int=4) -> dict[str, int|float | None]:
    if attempts <= 0:
        raise ValueError("The number of attempts must be greater than zero.")
    rtt_list = []
    for _ in range(attempts):
        rtt = measure_rtt(server_ip, payload, timeout)
        rtt_list.append(rtt)
    valid_rtts = [rtt for rtt in rtt_list if rtt is not None]
    packets_sent = len(rtt_list)
    packets_lost = rtt_list.count(None)
    packets_received = packets_sent - packets_lost
    packet_loss = (packets_lost / packets_sent) * 100
    rtt_min = min(valid_rtts) if valid_rtts else None
    rtt_max = max(valid_rtts) if valid_rtts else None
    rtt_avg = sum(valid_rtts) / len(valid_rtts) if valid_rtts else None
    return {
        "packets_sent": packets_sent,
        "packets_received": packets_received,
        "packets_lost": packets_lost,
        "packet_loss": packet_loss,
        "rtt_min": rtt_min,
        "rtt_max": rtt_max,
        "rtt_avg": rtt_avg
    }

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

def resolve_hostname(hostname: str) -> list[str]:
    try:
        results = socket.getaddrinfo(hostname, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
        addresses = set()
        for result in results:
            addresses.add(result[4][0])
        return list(addresses)
    except socket.gaierror:
        return []

def monitor_host(hostname: str) -> dict | None:
    addresses = resolve_hostname(hostname)
    if not addresses:
        return None
    ip = addresses[0]
    results = measure_statistics(ip)
    return results

def monitor_continuous(hostname: str, interval: float = 5.0, cycles: int = 3 ) -> list[dict | None]:
    results = []
    for i in range(cycles):
        result = monitor_host(hostname)
        results.append(result)
        if i < cycles - 1:
            time.sleep(interval)
    return results

def get_subnet_hosts(subnet: str) -> list[str]:
    try:
        network = ipaddress.ip_network(subnet, strict=False)
        if(network.version != 4):
            raise ValueError("The subnet must be IPv4")
        if(network.num_addresses > 4096):
            raise ValueError("The subnet is too large; maximum 4096 addresses")
        return [str(address) for address in network.hosts()]
    except ValueError:
        return []

def discover_hosts(subnet: str, timeout: float = 1.0, max_workers : int = 20) -> list[dict]:
    hosts = get_subnet_hosts(subnet)
    futures = {}
    results = [None] * len(hosts)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for index, host in enumerate(hosts):
            future = executor.submit(measure_rtt, host, timeout=timeout)
            futures[future] = (index, host)
        for future in as_completed(futures):
            rtt = future.result()
            if rtt is not None:
                index, host = futures[future]
                results[index] = {
                      "ip" : host,
                      "rtt" : rtt
                }
        return [result for result in results if result is not None]


def scan_ports(host:str, ports: list[int], timeout: float = 2.0, max_workers: int = 20) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {}
        results = [None] * len(ports)
        for index, port in enumerate(ports):
            future = executor.submit(check_tcp_port, host, port, timeout)
            futures[future] = (index, port)
        for future in as_completed(futures):
            index, port = futures[future]
            status = future.result()
            results[index]= {
                  "port" : port,
                  "status" : status
            }
        return results

def get_service_name(port: int)-> str:
    return COMMON_PORTS.get(port, "unknown")

def grab_banner(host: str, port: int, timeout: float = 2.0) -> str | None:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect((host,port))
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
          "banner": grab_banner(host, port, timeout)
    }

def scan_host(host: str, ports: list[int], timeout: float = 2.0) -> dict:
    res = {
          "host": host,
          "ports" : []
    }
    scan_results = scan_ports(host, ports, timeout)
    for port in scan_results:
        if port["status"] == "open":
            service = identify_service(host, port["port"], timeout)
        else:
            service = {
                  "service": None,
                  "banner" : None
            }
        res["ports"].append({
                    "port": port["port"],
                    "status": port["status"],
                    "service": service["service"],
                    "banner": service["banner"]
               })
    return res
