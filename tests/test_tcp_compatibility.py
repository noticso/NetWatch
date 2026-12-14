import errno

from unittest.mock import patch

from netwatch.tcp import (
    check_tcp_port,
    discover_tcp_host
)


HOST = "192.168.1.10"
PORT = 80
TIMEOUT = 2.0


# ============================================================
# HELPERS
# ============================================================

def check_connection_code(code, expected):
    with patch("netwatch.tcp.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value
        sock.connect_ex.return_value = code

        result = check_tcp_port(HOST, PORT, TIMEOUT)

        assert result == expected, (
            f"Code {code}: expected {expected}, got {result}"
        )


def check_connection_exception(exception, expected):
    with patch("netwatch.tcp.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value
        sock.connect_ex.side_effect = exception

        assert check_tcp_port(HOST, PORT, TIMEOUT) == expected


# ============================================================
# ERROR CODE NORMALIZATION
# ============================================================

def compatibility01():
    check_connection_code(0, "open")


def compatibility02():
    check_connection_code(errno.ECONNREFUSED, "closed")


def compatibility03():
    check_connection_code(errno.ETIMEDOUT, "timeout")


def compatibility04():
    check_connection_code(10061, "closed")


def compatibility05():
    check_connection_code(10060, "timeout")


def compatibility06():
    check_connection_code(errno.ENETUNREACH, "unknown")
    check_connection_code(10051, "unknown")


def compatibility07():
    check_connection_code(errno.EHOSTUNREACH, "unknown")
    check_connection_code(10065, "unknown")


def compatibility08():
    check_connection_code(99999, "unknown")


# ============================================================
# EXCEPTION HANDLING
# ============================================================

def compatibility09():
    check_connection_exception(
        TimeoutError(),
        "timeout"
    )


def compatibility10():
    check_connection_exception(
        OSError(),
        "unknown"
    )


def compatibility11():
    check_connection_exception(
        ValueError(),
        "unknown"
    )


def compatibility12():
    check_connection_exception(
        OverflowError(),
        "unknown"
    )


# ============================================================
# TCP DISCOVERY INTEGRATION
# ============================================================

def compatibility13():
    with patch("netwatch.tcp.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value

        sock.connect_ex.side_effect = [
            10060,
            10061
        ]

        result = discover_tcp_host(
            HOST,
            [80, 443]
        )

        assert result is True
        assert sock.connect_ex.call_count == 2


def compatibility14():
    with patch("netwatch.tcp.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value

        sock.connect_ex.return_value = 10060

        result = discover_tcp_host(
            HOST,
            [80, 443, 8080]
        )

        assert result is False
        assert sock.connect_ex.call_count == 3


# ============================================================
# SOCKET CONFIGURATION
# ============================================================

def compatibility15():
    import socket

    with patch("netwatch.tcp.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value
        sock.connect_ex.return_value = 0

        assert check_tcp_port(HOST, PORT, TIMEOUT) == "open"

        socket_mock.assert_called_once_with(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        sock.settimeout.assert_called_once_with(TIMEOUT)

        sock.connect_ex.assert_called_once_with(
            (HOST, PORT)
        )

        socket_mock.return_value.__exit__.assert_called_once()


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (compatibility01, "Successful Connection"),
    (compatibility02, "POSIX Connection Refused"),
    (compatibility03, "POSIX Timeout"),
    (compatibility04, "Winsock Connection Refused"),
    (compatibility05, "Winsock Timeout"),
    (compatibility06, "Network Unreachable"),
    (compatibility07, "Host Unreachable"),
    (compatibility08, "Unrecognized Error Code"),
    (compatibility09, "Timeout Exception"),
    (compatibility10, "OS Error Exception"),
    (compatibility11, "Value Error Exception"),
    (compatibility12, "Overflow Error Exception"),
    (compatibility13, "Windows Host Discovery"),
    (compatibility14, "Windows Discovery Timeout"),
    (compatibility15, "Socket Configuration")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — TCP COMPATIBILITY TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test TCP-C{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test TCP-C{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} TCP COMPATIBILITY TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()