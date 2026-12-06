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
def calcola_checksum(dati):
    if len(dati) % 2 != 0:
        dati += b'\x00'
    somma = 0
    for i in range(0, len(dati), 2):
        somma += dati[i] * 256 + dati[i+1]
    while somma > 65535:
        parte_bassa = somma % 65536 
        riporto = somma // 65536
        somma = parte_bassa + riporto
    return 65535 - somma

def misura_rtt(server_ip: str, payload: bytes = b"NetWatch", timeout: float = 1.0) -> float | None:
    identifier = secrets.randbelow(2**16)
    sequence_number = secrets.randbelow(2**16)
    header = struct.pack(
        "!BBHHH",  
        8, # type: ECHO_REQUEST 
        0, # CODE
        0, # checksum provvisorio
        identifier, 
        sequence_number
    )
    messaggio = header + payload
    checksum = calcola_checksum(messaggio)
    header = struct.pack(
        "!BBHHH",
        8, # type: ECHO_REQUEST
        0, # CODE
        checksum,
        identifier,
        sequence_number
    )
    messaggio = header + payload
    with socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP) as sock:
        sock.settimeout(timeout)
        istante_invio = time.monotonic()
        scadenza = istante_invio + timeout
        sock.sendto(messaggio, (server_ip, 0))
        while True:
            tempo_rimanente = scadenza - time.monotonic()
            if tempo_rimanente <= 0:
                return None
            sock.settimeout(tempo_rimanente)
            try:
                pacchetto, mittente = sock.recvfrom(65535)
                istante_ricezione = time.monotonic()
            except socket.timeout:
                return None
            if len(pacchetto) < 20: # header IP minimo 20 byte
                        continue
            ihl = pacchetto[0] & 15 # campo IHL che ci indica la lunghezza del'header IP, usiamo 15 come maschera per leggere gli ultimi 4 bit
            lunghezza_header_ip = ihl * 4 
            if ihl < 5: # header IP minimo 20 byte, quindi IHL minimo 5
                        continue
            if len(pacchetto) < lunghezza_header_ip + 8:
                continue
            messaggio_icmp = pacchetto[lunghezza_header_ip:] # usiamo una slice per estrarre il messaggio ICMP
            tipo,codice, checksum_ricevuto, id_ricevuto, sequenza_ricevuta = (
                 struct.unpack("!BBHHH", messaggio_icmp[:8]) # inverso di struct.pack
            )
            risposta_pertinente = (
                tipo == 0
                and codice == 0
                and id_ricevuto == identifier
                and sequenza_ricevuta == sequence_number
                and mittente[0] == server_ip
                )
            checksum_valido = calcola_checksum(messaggio_icmp) == 0
            #6. Ignoriamo ciò che non è una risposta valida alla richiesta
            if not risposta_pertinente or not checksum_valido:
                continue
            #7. Abbiamo la risposta: misuriamo e terminiamo l'attesa
            rtt_ms = (istante_ricezione - istante_invio) * 1000
            return rtt_ms
       
def misura_statistiche(server_ip: str, payload: bytes = b"NetWatch", timeout: float = 1.0, tentativi: int=4) -> dict[str, int|float | None]:
    if tentativi <= 0:
         raise ValueError("Il numero di tentativi deve essere maggiore di zero.")
    rtt_list = []
    for _ in range(tentativi):
        rtt = misura_rtt(server_ip, payload, timeout)
        rtt_list.append(rtt)
    rtt_list_validi = [rtt for rtt in rtt_list if rtt is not None]
    pacchetti_inviati = len(rtt_list)
    pacchetti_persi = rtt_list.count(None)
    pacchetti_ricevuti = pacchetti_inviati - pacchetti_persi
    packet_loss = (pacchetti_persi / pacchetti_inviati) * 100
    rtt_min = min(rtt_list_validi) if rtt_list_validi else None
    rtt_max = max(rtt_list_validi) if rtt_list_validi else None
    rtt_medio = sum(rtt_list_validi) / len(rtt_list_validi) if rtt_list_validi else None
    return {
        "pacchetti_inviati": pacchetti_inviati,
        "pacchetti_ricevuti": pacchetti_ricevuti,
        "pacchetti_persi": pacchetti_persi,
        "packet_loss": packet_loss,
        "rtt_min": rtt_min,
        "rtt_max": rtt_max,
        "rtt_medio": rtt_medio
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
        risultati = socket.getaddrinfo(hostname, None, family=socket.AF_INET, type=socket.SOCK_STREAM)
        indirizzi = set()
        for risultato in risultati:
            indirizzi.add(risultato[4][0])
        return list(indirizzi)
    except socket.gaierror as e:
         return []

def monitor_host(hostname: str) -> dict | None:
    indirizzi = resolve_hostname(hostname)
    if not indirizzi:
        return None
    ip = indirizzi[0]
    risultati = misura_statistiche(ip)
    return risultati

def monitor_continuous(hostname: str, interval: float = 5.0, cycles: int = 3 ) -> list[dict | None]:
     risultati = []
     for i in range(cycles):
         risultato = monitor_host(hostname)
         risultati.append(risultato)
         if i < cycles - 1:
              time.sleep(interval)
     return risultati

def get_subnet_hosts(subnet: str) -> list[str]:
    try:
        rete = ipaddress.ip_network(subnet, strict=False)
        if(rete.version != 4):
            raise ValueError("La sottorete deve essere IPv4")
        if(rete.num_addresses > 4096):
            raise ValueError("La sottorete è troppo grande, massimo 4096 indirizzi")
        return [str(indirizzo) for indirizzo in rete.hosts()]
    except ValueError:
        return []

def discover_hosts(subnet: str, timeout: float = 1.0, max_workers : int = 20) -> list[dict]:
    hosts = get_subnet_hosts(subnet)
    futures = {}
    risultati = [None] * len(hosts)
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        for index, host in enumerate(hosts):
            future = executor.submit(misura_rtt, host, timeout=timeout)
            futures[future] = (index, host)
        for future in as_completed(futures):
            rtt = future.result()
            if rtt is not None:
                 index, host = futures[future]
                 risultati[index] = {
                      "ip" : host,
                      "rtt" : rtt 
                 }
        return [risultato for risultato in risultati if risultato is not None]
                 

    risultati = []
    for host in hosts:
        rtt = misura_rtt(host, timeout=timeout)
        if rtt is not None:
            risultati.append({"ip": host, "rtt": rtt})
    return risultati 

def scan_ports(host:str, ports: list[int], timeout: float = 2.0, max_workers: int = 20) -> list[dict]:
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {}
        risultati = [None] * len(ports)
        for index, port in enumerate(ports):
            future = executor.submit(check_tcp_port, host, port, timeout)
            futures[future] = (index, port)
        for future in as_completed(futures):
             index, port = futures[future]
             status = future.result()
             risultati[index]= {
                  "port" : port,
                  "status" : status
             }
        return risultati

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
    risultati_scan = scan_ports(host, ports, timeout)
    for port in risultati_scan:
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
    