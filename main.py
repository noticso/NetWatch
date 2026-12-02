import socket
import struct
import subprocess 
import time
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




hostname = socket.gethostname()
print(f"Nome del computer: {hostname}")
server_name = "example.com"
server_ip = socket.gethostbyname(server_name)
print(f"Indirizzo IP del server {server_name}: {server_ip}")
'''
result = subprocess.run(
    ["ping", "-4" , "-n", "4", server_name]
)

print(f"Codice di uscita: {result.returncode}")
'''
identifier = 258
sequence_number = 1
payload = b"cia"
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
print(f"Checksum calcolato: {checksum}")
print(f"Verifica: {calcola_checksum(messaggio)}")



with socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_ICMP) as sock:
    
    print("Socket ICMP creato con successo.")

    #1. Registriamo il tempo e inviamo la richiesta
    timeout = 1.0
    istante_invio = time.monotonic()
    scadenza = istante_invio + timeout


    sock.sendto(messaggio, (server_ip, 0)) # messaggio che inviamo, indirizzo del server e porta (0 per ICMP)
    while True:
        #2. Calcoliamo quanto tempo resta
        
        tempo_rimanente = scadenza - time.monotonic()
        if tempo_rimanente <= 0:
            print("Timeout scaduto. Nessuna risposta ricevuta.")
            break
        
        sock.settimeout(tempo_rimanente)
        
        #3. Aspettiamo un pacchetto
        try:
            pacchetto, mittente = sock.recvfrom(65535) # Funzione di ricezione pacchetti, dimensione max di valori da leggere
            istante_ricezione = time.monotonic()
        except socket.timeout:
            print("Timeout scaduto. Nessuna risposta ricevuta.")
            break

        #4. Controlliamo che gli header siano presenti

        if len(pacchetto) < 20: # header IP minimo 20 byte
            continue
        
        ihl = pacchetto[0] & 15 # campo IHL che ci indica la lunghezza del'header IP, usiamo 15 come maschera per leggere gli ultimi 4 bit
        lunghezza_header_ip = ihl * 4 

        if ihl < 5: # header IP minimo 20 byte, quindi IHL minimo 5
            continue

        if len(pacchetto) < lunghezza_header_ip + 8: # header ICMP minimo 8 byte
            continue

        #5. Leggiamo il messaggio ICMP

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
        print(f"Risposta ricevuta da {mittente[0]}: tempo={rtt_ms:.2f}ms")
        break