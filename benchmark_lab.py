import time

from netwatch.discovery import discover_hosts


subnet = "192.168.1.0/24"
timeout = 1.0
workers = [1, 5, 10, 20, 50]

for worker in workers:
    start = time.monotonic()
    results = discover_hosts(subnet, timeout, worker)
    end = time.monotonic()
    elapsed_time = end - start
    if worker == 1:
        baseline_time = elapsed_time
        print(f"Worker: {worker}, Time: {elapsed_time}s, Host: {len(results)}")
    else:
        speedup = baseline_time / elapsed_time
        print(f"Worker: {worker}, Time: {elapsed_time}s, Host: {len(results)}, Speedup: {speedup}x")
