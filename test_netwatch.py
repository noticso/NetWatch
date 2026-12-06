import socket
import errno
from unittest.mock import patch, call

from main import (
    misura_statistiche, check_tcp_port, resolve_hostname,
    monitor_host, monitor_continuous, get_subnet_hosts,
    discover_hosts, scan_ports, get_service_name, grab_banner, identify_service, scan_host
)


def passed(numero, nome):
    print(f"Test {numero:02d} {nome} - PASSED")


# ==================== ICMP STATISTICS (01-04) ====================

test_cases = [
    (1, "Partial Packet Loss", [10, None, 20, 30], 3, 1, 25.0, 10.0, 30.0, 20.0),
    (2, "Total Packet Loss", [None] * 4, 0, 4, 100.0, None, None, None),
    (3, "No Packet Loss", [12, 18, 24, 26], 4, 0, 0.0, 12.0, 26.0, 20.0)
]

for numero, nome, risposte, ricevuti, persi, loss, minimo, massimo, medio in test_cases:
    with patch("main.misura_rtt") as mock_rtt:
        mock_rtt.side_effect = risposte
        risultato = misura_statistiche("8.8.8.8", b"NetWatch", tentativi=4)

        assert risultato == {
            "pacchetti_inviati": 4,
            "pacchetti_ricevuti": ricevuti,
            "pacchetti_persi": persi,
            "packet_loss": loss,
            "rtt_min": minimo,
            "rtt_max": massimo,
            "rtt_medio": medio
        }, f"Test {numero}: statistiche non corrette"

        passed(numero, nome)

try:
    misura_statistiche("8.8.8.8", tentativi=0)
except ValueError:
    passed(4, "Invalid Number of Attempts")
else:
    raise AssertionError("Il numero di tentativi deve essere positivo")


# ==================== TCP PORT CHECK (05-07, 26-28) ====================

test_cases = [
    (5, "TCP Port Check", 0, "open"),
    (6, "TCP Connection Refused", errno.ECONNREFUSED, "closed"),
    (7, "TCP Connection Error", OSError("Connection error"), "unknown"),
    (26, "TCP Connection Timeout", errno.ETIMEDOUT, "timeout"),
    (27, "TCP Timeout Exception", TimeoutError(), "timeout"),
    (28, "TCP Host Unreachable", errno.EHOSTUNREACH, "unknown")
]

for numero, nome, risposta, atteso in test_cases:
    with patch("main.socket.socket") as mock_socket:
        mock_conn = mock_socket.return_value.__enter__.return_value.connect_ex

        if isinstance(risposta, Exception):
            mock_conn.side_effect = risposta
        else:
            mock_conn.return_value = risposta

        assert check_tcp_port("127.0.0.1", 8080) == atteso, f"Test {numero}: stato errato"
        mock_conn.assert_called_once_with(("127.0.0.1", 8080))
        passed(numero, nome)


# ==================== DNS RESOLUTION (08-10) ====================

test_cases = [
    (8, "Hostname Resolution", ["142.250.180.142"]),
    (9, "Duplicate IP Addresses", [
        "142.250.180.142", "142.250.180.142", "142.250.180.110"
    ])
]

for numero, nome, indirizzi in test_cases:
    with patch("main.socket.getaddrinfo") as mock_dns:
        mock_dns.return_value = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, 0))
            for ip in indirizzi
        ]

        risultato = resolve_hostname("google.com")
        assert set(risultato) == set(indirizzi)
        assert len(risultato) == len(set(indirizzi))
        passed(numero, nome)

with patch("main.socket.getaddrinfo") as mock_dns:
    mock_dns.side_effect = socket.gaierror("Resolution error")
    assert resolve_hostname("invalid.hostname") == []
    passed(10, "Invalid Hostname Resolution")


# ==================== HOST MONITORING (11-12) ====================

stats_success = {
    "pacchetti_inviati": 4, "pacchetti_ricevuti": 4,
    "pacchetti_persi": 0, "packet_loss": 0.0,
    "rtt_min": 10.5, "rtt_max": 15.2, "rtt_medio": 12.8
}

stats_partial = {
    "pacchetti_inviati": 4, "pacchetti_ricevuti": 3,
    "pacchetti_persi": 1, "packet_loss": 25.0,
    "rtt_min": 11.0, "rtt_max": 16.5, "rtt_medio": 13.5
}

test_cases = [
    (11, "Successful Host Monitoring", "google.com", ["8.8.8.8"], stats_success),
    (12, "Invalid Hostname Monitoring", "test.invalid", [], None)
]

for numero, nome, hostname, indirizzi, atteso in test_cases:
    with patch("main.resolve_hostname") as mock_dns, \
         patch("main.misura_statistiche") as mock_stats:

        mock_dns.return_value = indirizzi
        mock_stats.return_value = atteso

        assert monitor_host(hostname) == atteso
        mock_dns.assert_called_once_with(hostname)

        if indirizzi:
            mock_stats.assert_called_once_with(indirizzi[0])
        else:
            mock_stats.assert_not_called()

        passed(numero, nome)


# ==================== CONTINUOUS MONITORING (13-15) ====================

test_cases = [
    (13, "Continuous Monitoring", 2.0, 3, [stats_success, stats_partial, None]),
    (14, "Continuous Monitoring Single Cycle", 1.0, 1, [stats_success]),
    (15, "Continuous Monitoring Zero Cycles", 1.0, 0, [])
]

for numero, nome, interval, cycles, attesi in test_cases:
    with patch("main.monitor_host") as mock_monitor, \
         patch("main.time.sleep") as mock_sleep:

        mock_monitor.side_effect = attesi

        assert monitor_continuous("google.com", interval, cycles) == attesi
        assert mock_monitor.call_args_list == [call("google.com")] * cycles
        assert mock_sleep.call_args_list == [call(interval)] * max(0, cycles - 1)

        passed(numero, nome)


# ==================== SUBNET GENERATION (16-21) ====================

valid_hosts = [f"192.168.1.{i}" for i in range(1, 7)]

test_cases = [
    (16, "Valid IPv4 Subnet", "192.168.1.0/29", valid_hosts),
    (17, "Subnet Normalization", "192.168.1.5/29", valid_hosts),
    (18, "Invalid Subnet", "192.168.1.0/35", []),
    (19, "IPv6 Rejection", "2001:db8::/126", []),
    (20, "Oversized Subnet", "192.168.0.0/19", [])
]

for numero, nome, subnet, attesi in test_cases:
    assert get_subnet_hosts(subnet) == attesi, f"Test {numero}: subnet errata"
    passed(numero, nome)

risultato = get_subnet_hosts("192.168.0.0/20")

assert len(risultato) == 4094
assert risultato[0] == "192.168.0.1"
assert risultato[-1] == "192.168.15.254"

passed(21, "Subnet Size Boundary")


# ==================== HOST DISCOVERY (22-25) ====================

hosts = ["192.168.1.1", "192.168.1.2", "192.168.1.3"]

test_cases = [
    (22, "Discover Hosts", "192.168.1.0/29", hosts, [2.45, None, 4.12], 1.0),
    (23, "Discover Hosts No Responses", "192.168.1.0/29", hosts, [None] * 3, 1.0),
    (24, "Discover Hosts Invalid Subnet", "192.168.1.0/35", [], [], 1.0),
    (25, "Discover Hosts with Timeout", "192.168.1.0/29", hosts[:2], [2.45, 4.12], 0.5)
]

for numero, nome, subnet, indirizzi, risposte, timeout in test_cases:
    with patch("main.get_subnet_hosts") as mock_hosts, \
         patch("main.misura_rtt") as mock_rtt:

        mock_hosts.return_value = indirizzi
        mock_rtt.side_effect = risposte

        attesi = [
            {"ip": ip, "rtt": rtt}
            for ip, rtt in zip(indirizzi, risposte)
            if rtt is not None
        ]

        assert discover_hosts(subnet, timeout=timeout) == attesi
        mock_hosts.assert_called_once_with(subnet)
        assert mock_rtt.call_args_list == [
            call(ip, timeout=timeout) for ip in indirizzi
        ]

        passed(numero, nome)


# ==================== TCP PORT SCANNING (29-31) ====================

test_cases = [
    (29, "TCP Multiple Port Scan", [22, 80, 443, 8080],
     ["open", "closed", "timeout", "unknown"], 2.0),
    (30, "Empty Port List", [], [], 2.0),
    (31, "TCP Custom Timeout", [22, 443], ["open", "closed"], 0.5)
]

for numero, nome, ports, stati, timeout in test_cases:
    with patch("main.check_tcp_port") as mock_check:

        mock_check.side_effect = stati

        attesi = [
            {"port": port, "status": stato}
            for port, stato in zip(ports, stati)
        ]

        assert scan_ports("127.0.0.1", ports, timeout) == attesi
        assert mock_check.call_args_list == [
            call("127.0.0.1", port, timeout) for port in ports
        ]

        passed(numero, nome)

# ==================== PORT MAPPING (32-34) ====================

test_cases = [
    {
        "test": 32, "nome": "Standard Port", "port": 22, "risultato_atteso" : "ssh"
    },
    {
        "test": 33, "nome": "Alternative Port", "port": 8080, "risultato_atteso" : "http-alt"
    },
    {
        "test": 34, "nome": "Unknown Port", "port": 12345, "risultato_atteso" : "unknown"
    }
    
]

for test in test_cases:
    risultati = get_service_name(test["port"])
    assert risultati == test["risultato_atteso"], "La funzione dovrebbe restituire i risultati attesi"
    passed(test["test"], test["nome"])

# ==================== BANNER GRABBING (35-39) ====================

host = "127.0.0.1"
port = 22
timeout = 0.5

test_banner = [
    {
        "test": 35, "nome": "Successful Banner Grabbing","risposta": b"SSH-2.0-OpenSSH_9.6\r\n",  "risultato_atteso" : "SSH-2.0-OpenSSH_9.6"
    },
    {
        "test": 36, "nome": "Empty Banner", "risposta": b"", "risultato_atteso" : None
    },
    {
        "test": 37, "nome": "Banner Timeout", "risposta": TimeoutError,"risultato_atteso" : None
    },
    {
        "test": 39, "nome": "Invalid UTF-8 Bytes", "risposta": 	b"SSH-2.0-OpenSSH\xff\r\n" , "risultato_atteso" : "SSH-2.0-OpenSSH\uFFFD"
    }
    
]

for test in test_banner:
    with patch("main.socket.socket") as mock_socket:
        mock_socket_instance = mock_socket.return_value.__enter__.return_value
        if test["risposta"] is TimeoutError:
            mock_socket_instance.recv.side_effect = test["risposta"]
        else:
            mock_socket_instance.recv.return_value = test["risposta"]
        risultato = grab_banner(host, port, timeout)
        assert risultato == test["risultato_atteso"], "La funzione deve pulire i byte in entrata"
        mock_socket_instance.connect.assert_called_once_with((host, port))
        mock_socket_instance.recv.assert_called_once_with(1024)
        mock_socket_instance.settimeout.assert_called_once_with(0.5)
        passed(test["test"], test["nome"] )


with patch("main.socket.socket") as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect.side_effect = OSError
    risultato = grab_banner(host, port, timeout)
    assert risultato is None, "La funzione deve restituire None"
    mock_socket_instance.connect.assert_called_once_with((host, port))
    mock_socket_instance.recv.assert_not_called()
    mock_socket_instance.settimeout.assert_called_once_with(0.5)
    passed(38, "Connection Error")




test_identify_service = [
    {
        "test": 40, "nome": "Successful Service Identification", "port": 22, "servizio" : "ssh", "banner": "SSH-2.0-OpenSSH_9.6"
    },
    {
        "test": 41, "nome": "Known Service Without Banner", "port": 80, "servizio" : "http", "banner" : None
    },
    {
        "test": 42, "nome": "Unknown Service", "port": 12345, "servizio" : "unknown", "banner": None
    }    
]
host = "127.0.0.1"
timeout = 0.5
for test in test_identify_service:
    port = test["port"]
    with patch("main.get_service_name") as mock_get_service_name, \
        patch("main.grab_banner") as mock_grab_banner:
            mock_get_service_name.return_value = test["servizio"]
            mock_grab_banner.return_value = test["banner"]
            risultati = identify_service(host, port, timeout)
            assert risultati == {
                "service": test["servizio"],
                "banner": test["banner"]
            }, "I risultati dovrebbero essere uguali a quelli attesi"
            mock_get_service_name.assert_called_once_with(port)
            mock_grab_banner.assert_called_once_with(host, port, timeout)
            passed(test["test"], test["nome"])


test_scan_host = [
    {
        "test": 43,
        "nome": "Mixed Port States",
        "ports": [22, 80, 443],
        "stati": ["open", "closed", "timeout"],
        "call_identify": 1,
        "risultato_atteso": {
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
        "nome": "No Open Ports",
        "ports": [80, 443],
        "stati": ["closed", "timeout"],
        "call_identify": 0,
        "risultato_atteso": {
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
        "nome": "Empty Port List",
        "ports": [],
        "stati": [],
        "call_identify": 0,
        "risultato_atteso": {
            "host": "127.0.0.1",
            "ports": []
        }
    }
]
host = "127.0.0.1"
timeout = 0.5

for test in test_scan_host:
    with patch("main.scan_ports") as mock_scan_ports, \
        patch("main.identify_service") as mock_identify_service:
            mock_scan_ports.return_value = [
                {"port" : port, "status" : status}
                for port, status in zip(test["ports"], test["stati"])
            ]
            if test["call_identify"]:
                mock_identify_service.return_value = {
                    "service": "ssh",
                    "banner": "SSH-2.0-OpenSSH_9.6"
                }
            risultati = scan_host(host, test["ports"], timeout)
            assert risultati == test["risultato_atteso"], "Il risultato deve essere uguale a quello atteso"
            mock_scan_ports.assert_called_once_with(host, test["ports"], timeout)
            assert mock_identify_service.call_args_list == [
                call(host, port, timeout)
                for port, status in zip(test["ports"], test["stati"])
                if status == "open"
            ]
            passed(test["test"], test["nome"])




test_concurrent_scan_ports = [
    {
        "test": 46, "nome": "Concurrent Port Ordering", "port": [443, 22, 80],"worker" : 3, "stati_attesi": ["open", "closed", "timeout"]
    },
    {
        "test": 47, "nome": "Duplicate Ports", "port": [22, 80, 22], "worker" : 3, "stati_attesi": ["open", "closed", "open"]
    },
    {
        "test": 48, "nome": "Single Worker", "port": [22, 80, 443], "worker" : 1, "stati_attesi": ["open", "closed", "timeout"]
    }  
]

host = "127.0.0.1"
timeout = 0.5
for test in test_concurrent_scan_ports:
    stati = dict(zip(test["port"], test["stati_attesi"]))
    with patch("main.check_tcp_port") as mock_check_tcp_port, \
        patch("main.as_completed") as mock_as_completed:
        mock_check_tcp_port.side_effect = lambda host, port, timeout: stati[port]
        mock_as_completed.side_effect = lambda futures: reversed(list(futures))
        risultati = scan_ports(host, test["port"], timeout, test["worker"])
        risultati_attesi = [
            {"port": port, "status": status}
            for port, status in zip(test["port"], test["stati_attesi"])
        ]
        assert risultati == risultati_attesi, "I risultati devono essere uguali a quelli attesi"
        chiamate_attese = [
            call(host, port, timeout)
            for port in test["port"]
        ]
        mock_check_tcp_port.assert_has_calls(
            chiamate_attese,
            any_order=True
        )
        assert mock_check_tcp_port.call_count == len(test["port"])
        passed(test["test"], test["nome"])

test_concurrent_discover_host = [
    {
        "test": 49,
        "nome": "Concurrent Host Ordering",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3", "192.168.1.4"],
        "worker": 4,
        "rtt": [12.5, None, 8.2, None],
        "risultato_atteso": [
            {"ip": "192.168.1.1", "rtt": 12.5},
            {"ip": "192.168.1.3", "rtt": 8.2}
        ]
    },
    {
        "test": 50,
        "nome": "All Hosts Unresponsive",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3"],
        "worker": 3,
        "rtt": [None, None, None],
        "risultato_atteso": []
    },
    {
        "test": 51,
        "nome": "Single Worker Discovery",
        "hosts": ["192.168.1.1", "192.168.1.2", "192.168.1.3"],
        "worker": 1,
        "rtt": [5.2, None, 10.4],
        "risultato_atteso": [
            {"ip": "192.168.1.1", "rtt": 5.2},
            {"ip": "192.168.1.3", "rtt": 10.4}
        ]
    }
]

subnet = "192.168.1.0/24"
timeout = 0.5


for test in test_concurrent_discover_host:
    rtt_hosts = dict(zip(test["hosts"], test["rtt"]))
    with patch("main.get_subnet_hosts") as mock_get_subnet_hosts, \
         patch("main.misura_rtt") as mock_misura_rtt, \
         patch("main.as_completed") as mock_as_completed:
            mock_get_subnet_hosts.return_value = test["hosts"]
            mock_misura_rtt.side_effect = lambda server_ip, timeout: rtt_hosts[server_ip]
            mock_as_completed.side_effect = lambda futures: reversed(list(futures))
            risultati = discover_hosts(subnet, timeout, test["worker"])
            assert risultati == test["risultato_atteso"], "I risultati prodotti devono essere identici a quelli attesi"
            mock_get_subnet_hosts.assert_called_once_with(subnet)
            chiamate_attese = [
                call(host, timeout= timeout)
                for host in test["hosts"]
            ]
            mock_misura_rtt.assert_has_calls(
                chiamate_attese,
                any_order=True
            )
            assert mock_misura_rtt.call_count == len(test["hosts"])
            passed(test["test"], test["nome"])

            
print("\n" + "=" * 50)
print("NETWATCH - ALL 51 TESTS PASSED")
print("=" * 50)


