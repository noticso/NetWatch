import socket
from unittest.mock import patch, call
from main import misura_statistiche, check_tcp_port, resolve_hostname, monitor_host, monitor_continuous, get_subnet_hosts, discover_hosts, misura_rtt, scan_ports
import errno
with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.side_effect = [10, None, 20.0, 30.0]
    risultati = misura_statistiche("8.8.8.8", b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 3, "Il numero di pacchetti ricevuti dovrebbe essere 3"
    assert risultati["pacchetti_persi"] == 1, "Il numero di pacchetti persi dovrebbe essere 1"
    assert risultati["packet_loss"] == 25.0, "La percentuale di pacchetti persi dovrebbe essere 25.0"
    assert risultati["rtt_min"] == 10.0, "Il tempo minimo di round trip dovrebbe essere 10"
    assert risultati["rtt_max"] == 30.0, "Il tempo massimo di round trip dovrebbe essere 30.0"
    assert risultati["rtt_medio"] == 20.0, "Il tempo medio di round trip dovrebbe essere 20.0"
    print("Test 01 Partial Packet Loss - PASSED")

with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.return_value = None
    risultati = misura_statistiche("8.8.8.8", b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 0, "Il numero di pacchetti ricevuti dovrebbe essere 0"
    assert risultati["pacchetti_persi"] == 4, "Il numero di pacchetti persi dovrebbe essere 4"
    assert risultati["packet_loss"] == 100.0, "La percentuale di pacchetti persi dovrebbe essere 100.0"
    assert risultati["rtt_min"] is None, "Il tempo minimo di round trip dovrebbe essere None"
    assert risultati["rtt_max"] is None, "Il tempo massimo di round trip dovrebbe essere None"
    assert risultati["rtt_medio"] is None, "Il tempo medio di round trip dovrebbe essere None"
    print("Test 02 Total Packet Loss - PASSED")

with patch('main.misura_rtt') as mock_misura_rtt:
    mock_misura_rtt.side_effect = [12.0, 18.0, 24.0, 26.0]
    risultati = misura_statistiche("8.8.8.8", payload=b"NetWatch", tentativi = 4)
    assert risultati["pacchetti_inviati"] == 4, "Il numero di pacchetti inviati dovrebbe essere 4"
    assert risultati["pacchetti_ricevuti"] == 4, "Il numero di pacchetti ricevuti dovrebbe essere 4"
    assert risultati["pacchetti_persi"] == 0, "Il numero di pacchetti persi dovrebbe essere 0"
    assert risultati["packet_loss"] == 0.0, "La percentuale di pacchetti persi dovrebbe essere 0.0"
    assert risultati["rtt_min"] == 12.0, "Il tempo minimo di round trip dovrebbe essere 12.0"
    assert risultati["rtt_max"] == 26.0, "Il tempo massimo di round trip dovrebbe essere 26.0"
    assert risultati["rtt_medio"] == 20.0, "Il tempo medio di round trip dovrebbe essere 20.0"
    print("Test 03 No Packet Loss - PASSED")

try: 
    risultati = misura_statistiche("8.8.8.8", payload=b"NetWatch", tentativi = 0)
except ValueError:
    print("Test 04 Invalid Number of Attempts - PASSED")
else:
    raise AssertionError("Il numero di tentativi deve essere un numero positivo")

with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.return_value = 0
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "open", "Il check della porta TCP dovrebbe restituire open"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 05 TCP Port Check - PASSED")

with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.return_value = errno.ECONNREFUSED
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "closed", "Il check della porta TCP dovrebbe restituire closed"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 06 TCP Connection Refused - PASSED")

with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.side_effect = OSError("Errore di connessione")
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "unknown", "Il check della porta TCP dovrebbe restituire unknown"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 07 TCP Connection Error - PASSED")

with patch('main.socket.getaddrinfo') as mock_getaddrinfo:
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('142.250.180.142', 0))]
    indirizzi = resolve_hostname("google.com")
    assert indirizzi == ['142.250.180.142'], "La risoluzione dell'hostname dovrebbe restituire l'indirizzo corretto"
    print("Test 08 Hostname Resolution - PASSED")

with patch('main.socket.getaddrinfo') as mock_getaddrinfo:
    mock_getaddrinfo.return_value = [
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('142.250.180.142',0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('142.250.180.142',0)),
        (socket.AF_INET, socket.SOCK_STREAM, 6, '', ('142.250.180.110',0))
    ]
    resolved_addresses = resolve_hostname("google.com")
    assert set(resolved_addresses) == {'142.250.180.142', '142.250.180.110'}, "La risoluzione dell'hostname dovrebbe restituire gli indirizzi corretti"
    assert len(resolved_addresses) == 2, "La risoluzione dell'hostname dovrebbe restituire solo indirizzi unici"
    print("Test 09 Duplicate IP Addresses - PASSED")

with patch('main.socket.getaddrinfo') as mock_getaddrinfo:
    mock_getaddrinfo.side_effect = socket.gaierror("Errore di risoluzione")
    indirizzi = resolve_hostname("invalid.hostname")
    assert indirizzi == [], "La risoluzione dell'hostname dovrebbe restituire una lista vuota per un hostname non valido"
    print("Test 10 Invalid Hostname Resolution - PASSED")    

with patch('main.resolve_hostname') as mock_resolve_hostname, \
     patch('main.misura_statistiche') as mock_misura_statistiche:
    mock_resolve_hostname.return_value = ['8.8.8.8']
    mock_misura_statistiche.return_value = {
        "pacchetti_inviati": 4,
        "pacchetti_ricevuti": 4,
        "pacchetti_persi": 0,
        "packet_loss": 0.0,
        "rtt_min": 10.5,
        "rtt_max": 15.2,
        "rtt_medio": 12.8
    }
    risultati = monitor_host("google.com")
    assert risultati is not None, "Il monitoraggio dell'host dovrebbe restituire i risultati"
    assert risultati == mock_misura_statistiche.return_value, "I risultati del monitoraggio dell'host dovrebbero corrispondere ai risultati simulati"
    mock_resolve_hostname.assert_called_once_with('google.com')
    mock_misura_statistiche.assert_called_once_with('8.8.8.8')
    print("Test 11 Successful Host Monitoring - PASSED")

with patch('main.resolve_hostname') as mock_resolve_hostname, \
     patch('main.misura_statistiche') as mock_misura_statistiche:
    mock_resolve_hostname.return_value = []
    risultati = monitor_host("test.invalid")
    assert risultati is None, "Il monitoraggio dell'host dovrebbe restituire None per un hostname non valido"
    mock_resolve_hostname.assert_called_once_with('test.invalid')
    mock_misura_statistiche.assert_not_called()
    print("Test 12 Invalid Hostname Monitoring - PASSED")

with patch('main.monitor_host') as mock_monitor_host, \
     patch('main.time.sleep') as mock_sleep:
    res = [
        {"pacchetti_inviati": 4, "pacchetti_ricevuti": 4, "pacchetti_persi": 0, "packet_loss": 0.0, "rtt_min": 10.5, "rtt_max": 15.2, "rtt_medio": 12.8},
        {"pacchetti_inviati": 4, "pacchetti_ricevuti": 3, "pacchetti_persi": 1, "packet_loss": 25.0, "rtt_min": 11.0, "rtt_max": 16.5, "rtt_medio": 13.5},
        None
    ]
    mock_monitor_host.side_effect = res
    risultati = monitor_continuous("google.com", interval=2.0, cycles=3)
    assert len(risultati) == 3, "Il monitoraggio continuo dovrebbe restituire tre risultati"
    assert risultati == res, "I risultati del monitoraggio continuo dovrebbero corrispondere ai risultati simulati"
    assert mock_monitor_host.call_count == 3, "Il monitoraggio continuo dovrebbe chiamare monitor_host tre volte"
    assert mock_sleep.call_count == 2, "Il monitoraggio continuo dovrebbe chiamare time.sleep due volte"
    print("Test 13 Continuous Monitoring - PASSED")

with patch('main.monitor_host') as mock_monitor_host, \
     patch('main.time.sleep') as mock_sleep:
    mock_monitor_host.return_value = {"pacchetti_inviati": 4, "pacchetti_ricevuti": 4, "pacchetti_persi": 0, "packet_loss": 0.0, "rtt_min": 10.5, "rtt_max": 15.2, "rtt_medio": 12.8}
    risultati = monitor_continuous("google.com", interval=1.0, cycles=1)
    assert len(risultati) == 1, "Il monitoraggio continuo dovrebbe restituire un solo risultato"
    assert risultati == [mock_monitor_host.return_value], "Il risultato del monitoraggio continuo dovrebbe corrispondere al risultato simulato"
    mock_monitor_host.assert_called_once_with("google.com")
    assert mock_sleep.call_count == 0, "Il monitoraggio continuo non dovrebbe chiamare time.sleep quando cycles è 1"
    print("Test 14 Continuous Monitoring Single Cycle - PASSED")

with patch('main.monitor_host') as mock_monitor_host, \
     patch('main.time.sleep') as mock_sleep:
    risultati = monitor_continuous("google.com", interval=1.0, cycles=0)
    assert len(risultati) == 0, "Il monitoraggio continuo dovrebbe restituire una lista vuota quando cycles è 0"
    mock_monitor_host.assert_not_called()
    mock_sleep.assert_not_called()
    print("Test 15 Continuous Monitoring Zero Cycles - PASSED")

# Tests 16-20 — Subnet Host Generation

risultati_attesi = [
    f"192.168.1.{i}" for i in range(1, 7)
]

test_cases = [
    (16, "Valid IPv4 Subnet", "192.168.1.0/29", risultati_attesi),
    (17, "Subnet Normalization", "192.168.1.5/29", risultati_attesi),
    (18, "Invalid Subnet", "192.168.1.0/35", []),
    (19, "IPv6 Rejection", "2001:db8::/126", []),
    (20, "Oversized Subnet", "192.168.0.0/19", [])
]

for numero, nome, subnet, attesi in test_cases:
    risultati = get_subnet_hosts(subnet)

    assert risultati == attesi, (
        f"Test {numero} {nome}: risultati non corrispondenti"
    )

    print(f"Test {numero} {nome} - PASSED")

# Test 21 — Subnet Size Boundary

risultati = get_subnet_hosts("192.168.0.0/20")

assert len(risultati) == 4094, "Numero di host non corretto"
assert risultati[0] == "192.168.0.1", "Primo indirizzo non corretto"
assert risultati[-1] == "192.168.15.254", "Ultimo indirizzo non corretto"

print("Test 21 Subnet Size Boundary - PASSED")

with patch('main.misura_rtt') as mock_misura_rtt, \
        patch('main.get_subnet_hosts') as mock_get_subnet_hosts:
    mock_get_subnet_hosts.return_value=["192.168.1.1", "192.168.1.2", "192.168.1.3"]
    mock_misura_rtt.side_effect=[2.45, None, 4.12]
    risultati_attesi = [
        {"ip": "192.168.1.1", "rtt": 2.45},
        {"ip": "192.168.1.3", "rtt": 4.12}
    ]
    risultati = discover_hosts("192.168.1.0/29")
    assert risultati == risultati_attesi, "I risultati della scoperta degli host non corrispondono ai risultati attesi"
    mock_get_subnet_hosts.assert_called_once_with("192.168.1.0/29")
    assert mock_misura_rtt.call_count == 3, "La funzione misura_rtt dovrebbe essere chiamata tre volte"
    print("Test 22 Discover Hosts - PASSED")

with patch('main.get_subnet_hosts') as mock_get_subnet_hosts, \
        patch('main.misura_rtt') as mock_misura_rtt:
    mock_get_subnet_hosts.return_value = ["192.168.1.1", "192.168.1.2", "192.168.1.3"]
    mock_misura_rtt.return_value = None
    risultati = discover_hosts("192.168.1.0/29")
    assert risultati == [], "I risultati della scoperta degli host dovrebbero essere una lista vuota quando tutti gli host non rispondono"
    mock_get_subnet_hosts.assert_called_once_with("192.168.1.0/29")
    assert mock_misura_rtt.call_count == 3, "La funzione misura_rtt dovrebbe essere chiamata tre volte"
    print("Test 23 Discover Hosts No Responses - PASSED")

with patch('main.get_subnet_hosts') as mock_get_subnet_hosts, \
        patch('main.misura_rtt') as mock_misura_rtt:
    mock_get_subnet_hosts.return_value = []
    risultati = discover_hosts("192.168.1.0/35")
    assert risultati == [], "I risultati della scoperta degli host dovrebbero essere una lista vuota quando la sottorete è invalida"
    mock_get_subnet_hosts.assert_called_once_with("192.168.1.0/35")
    mock_misura_rtt.assert_not_called()
    print("Test 24 Discover Hosts Invalid Subnet - PASSED")

with patch('main.get_subnet_hosts') as mock_get_subnet_hosts, \
        patch('main.misura_rtt') as mock_misura_rtt:
    mock_get_subnet_hosts.return_value = ["192.168.1.1", "192.168.1.2"]
    mock_misura_rtt.side_effect = [2.45, 4.12]
    risultati_attesi = [
        {"ip": "192.168.1.1", "rtt": 2.45},
        {"ip": "192.168.1.2", "rtt": 4.12}
    ]
    risultati = discover_hosts("192.168.1.0/29", timeout=0.5)
    assert risultati == risultati_attesi, "I risultati della scoperta degli host non corrispondono ai risultati attesi con timeout specificato"
    mock_get_subnet_hosts.assert_called_once_with("192.168.1.0/29")
    assert mock_misura_rtt.call_args_list == [
        call("192.168.1.1", timeout=0.5),
        call("192.168.1.2", timeout=0.5)
    ], "La funzione misura_rtt dovrebbe essere chiamata con il timeout specificato"
    print("Test 25 Discover Hosts with Timeout - PASSED")

with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.return_value = errno.ETIMEDOUT
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "timeout", "Il check della porta TCP dovrebbe restituire timeout"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 26 TCP Connection Timeout - PASSED")


with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.side_effect = TimeoutError("Errore di connessione")
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "timeout", "Il check della porta TCP dovrebbe restituire timeout"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 27 TCP Timeout Exception - PASSED")

with patch('main.socket.socket') as mock_socket:
    mock_socket_instance = mock_socket.return_value.__enter__.return_value
    mock_socket_instance.connect_ex.return_value = errno.EHOSTUNREACH
    risultato = check_tcp_port("127.0.0.1", 8080)
    assert risultato == "unknown", "Il check della porta TCP dovrebbe restituire unknown"
    mock_socket_instance.connect_ex.assert_called_once_with(("127.0.0.1", 8080))
    print("Test 28 TCP Host Unreachable - PASSED")

with patch('main.check_tcp_port') as mock_check_tcp_port:
    host_simulato = "127.0.0.1"
    ports = [22, 80, 443, 8080]
    mock_check_tcp_port.side_effect = ["open", "closed", "timeout", "unknown"]
    risultati_attesi = [
        {"port": 22, "status": "open"},
        {"port": 80, "status": "closed"},
        {"port": 443, "status": "timeout"},
        {"port": 8080, "status": "unknown"}
    ]
    risultato = scan_ports(host_simulato, ports)
    assert risultato == risultati_attesi, "Il check deve produrre i risultati attesi"
    assert mock_check_tcp_port.call_count == 4, "La funzione deve essere chiamata 4 volte"
    print("Test 29 TCP Multiple Port Scan - PASSED")


with patch('main.check_tcp_port') as mock_check_tcp_port:
    host_simulato = "127.0.0.1"
    ports = []
    risultati_attesi = []
    risultato = scan_ports(host_simulato, ports)
    assert risultato == risultati_attesi, "Il check deve produrre 0 risultati"
    mock_check_tcp_port.assert_not_called()
    print("Test 30 Empty Port List - PASSED")

with patch('main.check_tcp_port') as mock_check_tcp_port:
    host_simulato = "127.0.0.1"
    ports = [22, 443]
    mock_check_tcp_port.side_effect = ["open", "closed"]
    risultati_attesi = [
    {"port": 22, "status": "open"},
    {"port": 443, "status": "closed"}
]
    risultato = scan_ports(host_simulato, ports, timeout=0.5)
    assert risultato == risultati_attesi, "Il check deve produrre i risultati attesi"
    assert mock_check_tcp_port.call_args_list == [
        call("127.0.0.1", 22, 0.5),
        call("127.0.0.1", 443, 0.5)
    ]
    print("Test 31 TCP Custom Timeout - PASSED")