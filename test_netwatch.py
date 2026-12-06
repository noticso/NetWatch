import socket
import errno
from unittest.mock import patch, call

from netwatch.icmp import measure_statistics
from netwatch.tcp import check_tcp_port
from netwatch.dns import resolve_hostname
from netwatch.monitoring import monitor_host, monitor_continuous
from netwatch.discovery import (
    get_subnet_hosts,
    discover_hosts,
    scan_ports,
    scan_host
)
from netwatch.services import (
    get_service_name,
    grab_banner,
    identify_service
)


def passed(number, name):
    print(f"Test {number:02d} {name} - PASSED")


# ==================== ICMP STATISTICS (01-04) ====================

test_cases = [
    (1, "Partial Packet Loss", [10, None, 20, 30], 3, 1, 25.0, 10.0, 30.0, 20.0),
    (2, "Total Packet Loss", [None] * 4, 0, 4, 100.0, None, None, None),
    (3, "No Packet Loss", [12, 18, 24, 26], 4, 0, 0.0, 12.0, 26.0, 20.0)
]

for number, name, responses, received, lost, loss, minimum, maximum, average in test_cases:
    with patch("netwatch.icmp.measure_rtt") as mock_rtt:
        mock_rtt.side_effect = responses
        result = measure_statistics("8.8.8.8", b"NetWatch", attempts=4)

        assert result == {
            "packets_sent": 4,
            "packets_received": received,
            "packets_lost": lost,
            "packet_loss": loss,
            "rtt_min": minimum,
            "rtt_max": maximum,
            "rtt_avg": average
        }, f"Test {number}: incorrect statistics"

        passed(number, name)

try:
    measure_statistics("8.8.8.8", attempts=0)
except ValueError:
    passed(4, "Invalid Number of Attempts")
else:
    raise AssertionError("The number of attempts must be positive")


# ==================== TCP PORT CHECK (05-07, 26-28) ====================

test_cases = [
    (5, "TCP Port Check", 0, "open"),
    (6, "TCP Connection Refused", errno.ECONNREFUSED, "closed"),
    (7, "TCP Connection Error", OSError("Connection error"), "unknown"),
    (26, "TCP Connection Timeout", errno.ETIMEDOUT, "timeout"),
    (27, "TCP Timeout Exception", TimeoutError(), "timeout"),
    (28, "TCP Host Unreachable", errno.EHOSTUNREACH, "unknown")
]

for number, name, response, expected in test_cases:
    with patch("netwatch.tcp.socket.socket") as mock_socket:
        mock_conn = mock_socket.return_value.__enter__.return_value.connect_ex

        if isinstance(response, Exception):
            mock_conn.side_effect = response
        else:
            mock_conn.return_value = response

        assert check_tcp_port("127.0.0.1", 8080) == expected, f"Test {number}: incorrect status"
        mock_conn.assert_called_once_with(("127.0.0.1", 8080))
        passed(number, name)


# ==================== DNS RESOLUTION (08-10) ====================

test_cases = [
    (8, "Hostname Resolution", ["142.250.180.142"]),
    (9, "Duplicate IP Addresses", [
        "142.250.180.142", "142.250.180.142", "142.250.180.110"
    ])
]

for number, name, addresses in test_cases:
    with patch("netwatch.dns.socket.getaddrinfo") as mock_dns:
        mock_dns.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))
            for ip in addresses
        ]

        result = resolve_hostname("google.com")
        assert set(result) == set(addresses)
        assert len(result) == len(set(addresses))
        passed(number, name)

with patch("netwatch.dns.socket.getaddrinfo") as mock_dns:
    mock_dns.side_effect = socket.gaierror("Resolution error")
    assert resolve_hostname("invalid.hostname") == []
    passed(10, "Invalid Hostname Resolution")


# ==================== HOST MONITORING (11-12) ====================

stats_success = {
    "packets_sent": 4, "packets_received": 4,
    "packets_lost": 0, "packet_loss": 0.0,
    "rtt_min": 10.5, "rtt_max": 15.2, "rtt_avg": 12.8
}

stats_partial = {
    "packets_sent": 4, "packets_received": 3,
    "packets_lost": 1, "packet_loss": 25.0,
    "rtt_min": 11.0, "rtt_max": 16.5, "rtt_avg": 13.5
}

test_cases = [
    (11, "Successful Host Monitoring", "google.com", ["8.8.8.8"], stats_success),
    (12, "Invalid Hostname Monitoring", "test.invalid", [], None)
]

for number, name, hostname, addresses, expected in test_cases:
    with patch("netwatch.monitoring.resolve_hostname") as mock_dns, \
         patch("netwatch.monitoring.measure_statistics") as mock_stats:

        mock_dns.return_value = addresses
        mock_stats.return_value = expected

        assert monitor_host(hostname) == expected
        mock_dns.assert_called_once_with(hostname)

        if addresses:
            mock_stats.assert_called_once_with(addresses[0])
        else:
            mock_stats.assert_not_called()

        passed(number, name)


# ==================== CONTINUOUS MONITORING (13-15) ====================

test_cases = [
    (13, "Continuous Monitoring", 2.0, 3, [stats_success, stats_partial, None]),
    (14, "Continuous Monitoring Single Cycle", 1.0, 1, [stats_success]),
    (15, "Continuous Monitoring Zero Cycles", 1.0, 0, [])
]

for number, name, interval, cycles, expected in test_cases:
    with patch("netwatch.monitoring.monitor_host") as mock_monitor, \
         patch("netwatch.monitoring.time.sleep") as mock_sleep:

        mock_monitor.side_effect = expected

        assert monitor_continuous("google.com", interval, cycles) == expected
        assert mock_monitor.call_args_list == [call("google.com")] * cycles
        assert mock_sleep.call_args_list == [call(interval)] * max(0, cycles - 1)

        passed(number, name)


# ==================== SUBNET GENERATION (16-21) ====================

valid_hosts = [f"192.168.1.{i}" for i in range(1, 7)]

test_cases = [
    (16, "Valid IPv4 Subnet", "192.168.1.0/29", valid_hosts),
    (17, "Subnet Normalization", "192.168.1.5/29", valid_hosts),
    (18, "Invalid Subnet", "192.168.1.0/35", []),
    (19, "IPv6 Rejection", "2001:db8::/126", []),
    (20, "Oversized Subnet", "192.168.0.0/19", [])
]

for number, name, subnet, expected in test_cases:
    assert get_subnet_hosts(subnet) == expected, f"Test {number}: incorrect subnet"
    passed(number, name)

result = get_subnet_hosts("192.168.0.0/20")

assert len(result) == 4094
assert result[0] == "192.168.0.1"
assert result[-1] == "192.168.15.254"

passed(21, "Subnet Size Boundary")


# ==================== HOST DISCOVERY (22-25) ====================

hosts = ["192.168.1.1", "192.168.1.2", "192.168.1.3"]

test_cases = [
    (22, "Discover Hosts", "192.168.1.0/29", hosts, [2.45, None, 4.12], 1.0),
    (23, "Discover Hosts No Responses", "192.168.1.0/29", hosts, [None] * 3, 1.0),
    (24, "Discover Hosts Invalid Subnet", "192.168.1.0/35", [], [], 1.0),
    (25, "Discover Hosts with Timeout", "192.168.1.0/29", hosts[:2], [2.45, 4.12], 0.5)
]

for number, name, subnet, addresses, responses, timeout in test_cases:
    with patch("netwatch.discovery.get_subnet_hosts") as mock_hosts, \
         patch("netwatch.discovery.measure_rtt") as mock_rtt:

        mock_hosts.return_value = addresses
        # Bind responses to hosts, independently of worker execution order.
        responses_by_host = dict(zip(addresses, responses))
        mock_rtt.side_effect = lambda server_ip, timeout: responses_by_host[server_ip]

        expected = [
            {"ip": ip, "rtt": rtt}
            for ip, rtt in zip(addresses, responses)
            if rtt is not None
        ]

        assert discover_hosts(subnet, timeout=timeout) == expected
        mock_hosts.assert_called_once_with(subnet)
        mock_rtt.assert_has_calls(
            [call(ip, timeout=timeout) for ip in addresses], any_order=True
        )
        assert mock_rtt.call_count == len(addresses)

        passed(number, name)


# ==================== TCP PORT SCANNING (29-31) ====================

test_cases = [
    (29, "TCP Multiple Port Scan", [22, 80, 443, 8080],
     ["open", "closed", "timeout", "unknown"], 2.0),
    (30, "Empty Port List", [], [], 2.0),
    (31, "TCP Custom Timeout", [22, 443], ["open", "closed"], 0.5)
]

for number, name, ports, statuses, timeout in test_cases:
    with patch("netwatch.discovery.check_tcp_port") as mock_check:

        # Bind statuses to ports, independently of worker execution order.
        statuses_by_port = dict(zip(ports, statuses))
        mock_check.side_effect = lambda host, port, timeout: statuses_by_port[port]

        expected = [
            {"port": port, "status": status}
            for port, status in zip(ports, statuses)
        ]

        assert scan_ports("127.0.0.1", ports, timeout) == expected
        mock_check.assert_has_calls(
            [call("127.0.0.1", port, timeout) for port in ports], any_order=True
        )
        assert mock_check.call_count == len(ports)

        passed(number, name)

# ==================== PORT MAPPING (32-34) ====================

test_cases = [
    {
        "test": 32, "name": "Standard Port", "port": 22, "expected_result" : "ssh"
    },
    {
        "test": 33, "name": "Alternative Port", "port": 8080, "expected_result" : "http-alt"
    },
    {
        "test": 34, "name": "Unknown Port", "port": 12345, "expected_result" : "unknown"
    }

]

for test in test_cases:
    results = get_service_name(test["port"])
    assert results == test["expected_result"], "The function should return the expected results"
    passed(test["test"], test["name"])

# ==================== BANNER GRABBING (35-39) ====================

host = "127.0.0.1"
port = 22
timeout = 0.5

test_banner = [
    {
        "test": 35, "name": "Successful Banner Grabbing","response": b"SSH-2.0-OpenSSH_9.6\r\n",  "expected_result" : "SSH-2.0-OpenSSH_9.6"
    },
    {
        "test": 36, "name": "Empty Banner", "response": b"", "expected_result" : None
    },
    {
        "test": 37, "name": "Banner Timeout", "response": TimeoutError,"expected_result" : None
    },
    {
        "test": 39, "name": "Invalid UTF-8 Bytes", "response": 	b"SSH-2.0-OpenSSH\xff\r\n" , "expected_result" : "SSH-2.0-OpenSSH\uFFFD"
    }

]

for test in test_banner:
    with patch("netwatch.services.socket.socket") as mock_socket:
        mock_socket_instance = mock_socket.return_value.__enter__.return_value
        if test["response"] is TimeoutError:
            mock_socket_instance.recv.side_effect = test["response"]
        else:
            mock_socket_instance.recv.return_value = test["response"]
        result = grab_banner(host, port, timeout)
        assert result == test["expected_result"], "The function should decode and strip incoming bytes"
        mock_socket_instance.connect.assert_called_once_with((host, port))
        mock_socket_instance.recv.assert_called_once_with(1024)
        mock_socket_instance.settimeout.assert_called_once_with(0.5)
        passed(test["test"], test["name"] )


with patch("netwatch.services.socket.socket") as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect.side_effect = OSError
    result = grab_banner(host, port, timeout)
    assert result is None, "The function should return None"
    mock_socket_instance.connect.assert_called_once_with((host, port))
    mock_socket_instance.recv.assert_not_called()
    mock_socket_instance.settimeout.assert_called_once_with(0.5)
    passed(38, "Connection Error")




test_identify_service = [
    {
        "test": 40, "name": "Successful Service Identification", "port": 22, "service" : "ssh", "banner": "SSH-2.0-OpenSSH_9.6"
    },
    {
        "test": 41, "name": "Known Service Without Banner", "port": 80, "service" : "http", "banner" : None
    },
    {
        "test": 42, "name": "Unknown Service", "port": 12345, "service" : "unknown", "banner": None
    }
]
host = "127.0.0.1"
timeout = 0.5
for test in test_identify_service:
    port = test["port"]
    with patch("netwatch.services.get_service_name") as mock_get_service_name, \
        patch("netwatch.services.grab_banner") as mock_grab_banner:
        mock_get_service_name.return_value = test["service"]
        mock_grab_banner.return_value = test["banner"]
        results = identify_service(host, port, timeout)
        assert results == {
                "service": test["service"],
                "banner": test["banner"]
        }, "Results should match the expected values"
        mock_get_service_name.assert_called_once_with(port)
        mock_grab_banner.assert_called_once_with(host, port, timeout)
        passed(test["test"], test["name"])


test_scan_host = [
    {
        "test": 43,
        "name": "Mixed Port States",
        "ports": [22, 80, 443],
        "statuses": ["open", "closed", "timeout"],
        "call_identify": 1,
        "expected_result": {
            "host": "127.0.0.1",
            "ports": [
                {
                    "port": 22,
                    "status": "open",
                    "service": "ssh",
                    "banner": "SSH-2.0-OpenSSH_9.6"
                },
                {
                    "port": 80,
                    "status": "closed",
                    "service": None,
                    "banner": None
                },
                {
                    "port": 443,
                    "status": "timeout",
                    "service": None,
                    "banner": None
                }
            ]
        }
    },
    {
        "test": 44,
        "name": "No Open Ports",
        "ports": [80, 443],
        "statuses": ["closed", "timeout"],
        "call_identify": 0,
        "expected_result": {
            "host": "127.0.0.1",
            "ports": [
                {
                    "port": 80,
                    "status": "closed",
                    "service": None,
                    "banner": None
                },
                {
                    "port": 443,
                    "status": "timeout",
                    "service": None,
                    "banner": None
                }
            ]
        }
    },
    {
        "test": 45,
        "name": "Empty Port List",
        "ports": [],
        "statuses": [],
        "call_identify": 0,
        "expected_result": {
            "host": "127.0.0.1",
            "ports": []
        }
    }
]
host = "127.0.0.1"
timeout = 0.5

for test in test_scan_host:
    with patch("netwatch.discovery.scan_ports") as mock_scan_ports, \
        patch("netwatch.discovery.identify_service") as mock_identify_service:
        mock_scan_ports.return_value = [
                {"port" : port, "status" : status}
                for port, status in zip(test["ports"], test["statuses"])
        ]
        if test["call_identify"]:
            mock_identify_service.return_value = {
                    "service": "ssh",
                    "banner": "SSH-2.0-OpenSSH_9.6"
            }
        results = scan_host(host, test["ports"], timeout)
        assert results == test["expected_result"], "The result should match the expected value"
        mock_scan_ports.assert_called_once_with(host, test["ports"], timeout)
        assert mock_identify_service.call_args_list == [
                call(host, port, timeout)
                for port, status in zip(test["ports"], test["statuses"])
                if status == "open"
        ]
        passed(test["test"], test["name"])




test_concurrent_scan_ports = [
    {
        "test": 46, "name": "Concurrent Port Ordering", "port": [443, 22, 80],"worker" : 3, "expected_statuses": ["open", "closed", "timeout"]
    },
    {
        "test": 47, "name": "Duplicate Ports", "port": [22, 80, 22], "worker" : 3, "expected_statuses": ["open", "closed", "open"]
    },
    {
        "test": 48, "name": "Single Worker", "port": [22, 80, 443], "worker" : 1, "expected_statuses": ["open", "closed", "timeout"]
    }
]

host = "127.0.0.1"
timeout = 0.5
for test in test_concurrent_scan_ports:
    statuses = dict(zip(test["port"], test["expected_statuses"]))
    with patch("netwatch.discovery.check_tcp_port") as mock_check_tcp_port, \
        patch("netwatch.discovery.as_completed") as mock_as_completed:
        mock_check_tcp_port.side_effect = lambda host, port, timeout: statuses[port]
        mock_as_completed.side_effect = lambda futures: reversed(list(futures))
        results = scan_ports(host, test["port"], timeout, test["worker"])
        expected_results = [
            {"port": port, "status": status}
            for port, status in zip(test["port"], test["expected_statuses"])
        ]
        assert results == expected_results, "Results should match the expected values"
        expected_calls = [
            call(host, port, timeout)
            for port in test["port"]
        ]
        mock_check_tcp_port.assert_has_calls(
            expected_calls,
            any_order=True
        )
        assert mock_check_tcp_port.call_count == len(test["port"])
        passed(test["test"], test["name"])

test_concurrent_discover_host = [
    {
        "test": 49,
        "name": "Concurrent Host Ordering",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3", "192.168.1.4"],
        "worker": 4,
        "rtt": [12.5, None, 8.2, None],
        "expected_result": [
            {"ip": "192.168.1.1", "rtt": 12.5},
            {"ip": "192.168.1.3", "rtt": 8.2}
        ]
    },
    {
        "test": 50,
        "name": "All Hosts Unresponsive",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3"],
        "worker": 3,
        "rtt": [None, None, None],
        "expected_result": []
    },
    {
        "test": 51,
        "name": "Single Worker Discovery",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3"],
        "worker": 1,
        "rtt": [5.2, None, 10.4],
        "expected_result": [
            {"ip": "192.168.1.1", "rtt": 5.2},
            {"ip": "192.168.1.3", "rtt": 10.4}
        ]
    }
]

subnet = "192.168.1.0/24"
timeout = 0.5


for test in test_concurrent_discover_host:
    rtt_hosts = dict(zip(test["hosts"], test["rtt"]))
    with patch("netwatch.discovery.get_subnet_hosts") as mock_get_subnet_hosts, \
         patch("netwatch.discovery.measure_rtt") as mock_measure_rtt, \
         patch("netwatch.discovery.as_completed") as mock_as_completed:
        mock_get_subnet_hosts.return_value = test["hosts"]
        mock_measure_rtt.side_effect = lambda server_ip, timeout: rtt_hosts[server_ip]
        mock_as_completed.side_effect = lambda futures: reversed(list(futures))
        results = discover_hosts(subnet, timeout, test["worker"])
        assert results == test["expected_result"], "Results should match the expected values"
        mock_get_subnet_hosts.assert_called_once_with(subnet)
        expected_calls = [
                call(host, timeout= timeout)
                for host in test["hosts"]
        ]
        mock_measure_rtt.assert_has_calls(
                expected_calls,
                any_order=True
        )
        assert mock_measure_rtt.call_count == len(test["hosts"])
        passed(test["test"], test["name"])


print("\n" + "=" * 50)
print("NETWATCH - ALL 51 TESTS PASSED")
print("=" * 50)
