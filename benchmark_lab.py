import time
from main import discover_hosts

subnet = "192.168.1.0/24"
timeout = 1.0
workers = [1, 5, 10, 20, 50]

for worker in workers:
    inizio = time.monotonic()
    risultati = discover_hosts(subnet, timeout, worker)
    fine = time.monotonic()
    tempo_totale = fine - inizio
    if worker == 1:
        tempo_base = tempo_totale
        print(f"Worker: {worker}, Tempo: {tempo_totale}s, Host: {len(risultati)}")
    else:
        speedup = tempo_base / tempo_totale
        print(f"Worker: {worker}, Tempo: {tempo_totale}s, Host: {len(risultati)}, Speedup: {speedup}x")
    