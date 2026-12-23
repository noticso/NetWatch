import secrets
import socket
import struct
import time


def calculate_checksum(data):
    if len(data) % 2 != 0:
        data += b"\x00"
    total = 0
    for i in range(0, len(data), 2):
        total += data[i] * 256 + data[i + 1]
    while total > 65535:
        low_word = total % 65536
        carry = total // 65536
        total = low_word + carry
    return 65535 - total


def measure_rtt(
    server_ip: str, payload: bytes = b"NetWatch", timeout: float = 1.0
) -> float | None:
    identifier = secrets.randbelow(2**16)
    sequence_number = secrets.randbelow(2**16)
    header = struct.pack(
        "!BBHHH",
        8,  # type: ECHO_REQUEST
        0,  # CODE
        0,  # temporary checksum
        identifier,
        sequence_number,
    )
    message = header + payload
    checksum = calculate_checksum(message)
    header = struct.pack(
        "!BBHHH",
        8,  # type: ECHO_REQUEST
        0,  # CODE
        checksum,
        identifier,
        sequence_number,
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
            if len(packet) < 20:  # The IP header is at least 20 bytes.
                continue
            ihl = (
                packet[0] & 15
            )  # Mask the low four bits to read the IP header length (IHL).
            ip_header_length = ihl * 4
            if ihl < 5:  # The IP header is at least 20 bytes, so IHL is at least 5.
                continue
            if len(packet) < ip_header_length + 8:
                continue
            icmp_message = packet[ip_header_length:]  # Slice out the ICMP message.
            (
                message_type,
                code,
                received_checksum,
                received_identifier,
                received_sequence,
            ) = struct.unpack("!BBHHH", icmp_message[:8])  # Inverse of struct.pack.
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


def measure_statistics(
    server_ip: str,
    payload: bytes = b"NetWatch",
    timeout: float = 1.0,
    attempts: int = 4,
) -> dict[str, int | float | None]:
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
        "rtt_avg": rtt_avg,
    }
