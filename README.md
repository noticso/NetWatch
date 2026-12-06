<h1 align="center">🌐 NetWatch</h1>

<p align="center">
  A concurrent Python network monitoring, discovery and service identification system.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Networking-ICMP%20%7C%20TCP%20%7C%20DNS-2563EB?style=for-the-badge" alt="Networking">
  <img src="https://img.shields.io/badge/Concurrency-Multithreading-8B5CF6?style=for-the-badge" alt="Concurrency">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Tests-51%20Passing-16A34A?style=for-the-badge" alt="Tests">
  <img src="https://img.shields.io/badge/Speedup-49.03x-0891B2?style=for-the-badge" alt="Speedup">
  <img src="https://img.shields.io/badge/Status-In%20Development-F59E0B?style=for-the-badge" alt="Status">
</p>

<p align="center">
  Discover • Monitor • Analyze
</p>

---

## About

NetWatch is a Python-based network monitoring and discovery
system designed to analyze network connectivity, discover
active devices, scan TCP ports and identify network services.

The project focuses on implementing core networking
functionalities from scratch using Python's standard library,
while exploring cybersecurity, concurrent programming and
software engineering principles.

NetWatch currently implements concurrent network discovery
and TCP port scanning, achieving significant performance
improvements through multithreading.

> **Project Status:** NetWatch is currently in active
> development. The network discovery module is complete,
> while the software architecture, persistence layer,
> REST API and dashboard are planned for future development.

## Features

### Network Monitoring

- **ICMP Echo Requests** — Constructs and sends custom ICMP
  packets using raw sockets.
- **RTT Measurement** — Measures network round-trip latency.
- **Packet Loss Analysis** — Calculates packet loss percentages.
- **Network Statistics** — Calculates minimum, maximum and
  average response times.
- **DNS Resolution** — Resolves hostnames into IPv4 addresses.
- **Continuous Monitoring** — Performs repeated connectivity checks.

### Network Discovery

- **Subnet Generation** — Generates IPv4 host addresses
  using CIDR notation.
- **Host Discovery** — Identifies hosts responding to ICMP requests.
- **TCP Port Scanning** — Detects open, closed and timed-out ports.
- **Service Identification** — Associates ports with conventional
  network services.
- **Banner Grabbing** — Retrieves available service banners.

> Port-based service identification is indicative and does
> not guarantee that the expected service is actually running.

### Concurrent Scanning

- **Multithreading** — Executes independent network operations
  concurrently.
- **Thread Pool Management** — Reuses workers through
  ThreadPoolExecutor.
- **Configurable Workers** — Allows concurrency levels
  to be customized.
- **Deterministic Ordering** — Preserves the original order
  of scan results.
- **Randomized ICMP Identifiers** — Reduces the likelihood
  of request identification collisions.

## Technologies

| Technology | Purpose |
|:---|:---|
| Python | Core programming language |
| socket | Low-level network communication |
| struct | Binary packet construction and parsing |
| ipaddress | IPv4 subnet management |
| secrets | ICMP identifier randomization |
| time | RTT and performance measurements |
| concurrent.futures | Thread pool management |
| unittest.mock | Automated testing and mocking |
| Git & GitHub | Version control |

## Software Architecture

NetWatch adopts a modular Python architecture based on
Separation of Concerns (SoC) and the Single Responsibility
Principle (SRP).

Each module is responsible for a specific networking
functionality, improving maintainability, testability
and extensibility.

### Project Structure

```text
NetWatch/
├── netwatch/
│   ├── __init__.py
│   ├── icmp.py
│   ├── tcp.py
│   ├── dns.py
│   ├── monitoring.py
│   ├── discovery.py
│   └── services.py
├── main.py
├── test_netwatch.py
├── benchmark_lab.py
├── README.md
└── .gitignore
```

### Module Responsibilities

| Module | Responsibility |
|:---|:---|
| `icmp.py` | ICMP packets, checksums, RTT and packet loss statistics |
| `tcp.py` | TCP connections and port state detection |
| `dns.py` | Hostname resolution |
| `monitoring.py` | Host and continuous monitoring |
| `discovery.py` | Subnet generation, host discovery and concurrent scanning |
| `services.py` | Port mapping, banner grabbing and service identification |
| `main.py` | Centralized access to NetWatch functionalities |

### Module Dependencies

```mermaid
flowchart TD

    A["main.py"]

    subgraph NW["NETWATCH PACKAGE"]
        B["monitoring.py"]
        C["discovery.py"]
        D["icmp.py"]
        E["dns.py"]
        F["tcp.py"]
        G["services.py"]

        B --> D
        B --> E

        C --> D
        C --> F
        C --> G
    end

    A --> B
    A --> C
    A --> D
    A --> E
    A --> F
    A --> G

    classDef entry fill:#FEF3C7,stroke:#D97706,color:#92400E
    classDef orchestration fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef core fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A

    class A entry
    class B,C orchestration
    class D,E,F,G core

    style NW fill:transparent,stroke:#94A3B8
```

### Architectural Principles

- **Separation of Concerns** — Networking responsibilities
  are distributed across dedicated modules.
- **Single Responsibility Principle** — Each module focuses
  on a specific responsibility.
- **High Cohesion** — Related functionalities are grouped
  together.
- **Low Coupling** — Unnecessary dependencies between
  modules are minimized.
- **Relative Imports** — Internal package dependencies
  are managed through relative imports.
- **Testability** — Individual modules can be tested
  independently.
- **Extensibility** — New functionalities can be integrated
  without restructuring the entire application.
- **Acyclic Dependencies** — Circular imports are avoided.

## How It Works

NetWatch provides reusable functions for network monitoring,
host discovery, port scanning and service identification.

### Network Discovery Flow

```mermaid
flowchart TD

    subgraph S1["01 · NETWORK INPUT"]
        A["IPv4 Subnet / CIDR"]
        B["Host Generation"]
        A --> B
    end

    subgraph S2["02 · HOST DISCOVERY"]
        C["Thread Pool Executor"]
        D["ICMP Echo Requests"]
        E["Response Validation"]
        F["Responsive Hosts"]
        C --> D --> E --> F
    end

    subgraph S3["03 · PORT SCANNING"]
        G["TCP Port Scanner"]
        H["Concurrent TCP Connections"]
        I["Port States"]
        G --> H --> I
    end

    subgraph S4["04 · SERVICE IDENTIFICATION"]
        J["Port Mapping"]
        K["Banner Grabbing"]
        L["Service Information"]
        J --> L
        K --> L
    end

    subgraph S5["05 · OUTPUT"]
        M["Structured Scan Results"]
    end

    B --> C
    F --> G
    I -->|Open ports| J
    I -->|Open ports| K
    I --> M
    L --> M

    classDef input fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A,stroke-width:2px
    classDef discovery fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95,stroke-width:2px
    classDef scanning fill:#D1FAE5,stroke:#059669,color:#065F46,stroke-width:2px
    classDef service fill:#CFFAFE,stroke:#0891B2,color:#164E63,stroke-width:2px
    classDef output fill:#FEF3C7,stroke:#D97706,color:#92400E,stroke-width:2px

    class A,B input
    class C,D,E,F discovery
    class G,H,I scanning
    class J,K,L service
    class M output

    style S1 fill:transparent,stroke:#93C5FD
    style S2 fill:transparent,stroke:#C4B5FD
    style S3 fill:transparent,stroke:#6EE7B7
    style S4 fill:transparent,stroke:#67E8F9
    style S5 fill:transparent,stroke:#FCD34D
```

*Conceptual workflow connecting the currently implemented
network discovery functions.*

### Concurrent Execution

NetWatch uses Python's `ThreadPoolExecutor` to execute
independent network operations concurrently.

```mermaid
flowchart LR

    A["Task Queue"] --> B["Thread Pool"]

    B --> C["Worker 1"]
    B --> D["Worker 2"]
    B --> E["Worker 3"]
    B --> F["Worker N"]

    C --> G["Future Results"]
    D --> G
    E --> G
    F --> G

    G --> H["Result Ordering"]
    H --> I["Structured Output"]

    classDef queue fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef pool fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef worker fill:#D1FAE5,stroke:#059669,color:#065F46
    classDef output fill:#CFFAFE,stroke:#0891B2,color:#164E63

    class A queue
    class B pool
    class C,D,E,F worker
    class G,H,I output
```

Each task is associated with its original index and network
destination through a Future object.

Results are collected as they become available and restored
to their original order before being returned.

## Performance Benchmark

ICMP host discovery was benchmarked using different numbers
of concurrent workers.

### Testing Environment

| Parameter | Configuration |
|:---|:---|
| Operating System | Windows |
| Network | Local Ethernet LAN |
| Subnet | /24 |
| Usable IP Addresses | 254 |
| ICMP Timeout | 1 second |
| Default Workers | 20 |

### Benchmark Results

| Workers | Execution Time | Discovered Hosts | Speedup |
|:---:|---:|:---:|---:|
| 1 | 249.01 s | 9 | 1.00x |
| 5 | 49.42 s | 9 | 5.04x |
| 10 | 25.31 s | 8 | 9.84x |
| 20 | 13.09 s | 9 | 19.02x |
| 50 | 5.08 s | 9 | **49.03x** |

### Execution Time

```text
 1 Worker   ████████████████████████████████████████  249.01s
 5 Workers  ████████                                 49.42s
10 Workers  ████                                     25.31s
20 Workers  ██                                       13.09s
50 Workers  █                                         5.08s
```

<h3 align="center">Benchmark Highlights</h3>

<table align="center">
  <tr>
    <td align="center">
      <h2>49.03x</h2>
      Maximum Speedup
    </td>
    <td align="center">
      <h2>97.96%</h2>
      Time Reduction
    </td>
    <td align="center">
      <h2>5.08s</h2>
      Fastest Scan
    </td>
  </tr>
</table>

> **Benchmark Note:** Results are based on a single run
> per configuration. Network conditions, hardware and
> ICMP response policies may affect performance and
> discovery results. One configuration discovered eight
> hosts instead of nine.

## Testing

NetWatch currently includes **51 passing automated tests**.

### Test Coverage

- ICMP statistics
- DNS resolution
- Host monitoring
- Continuous monitoring
- IPv4 subnet generation
- Network discovery
- TCP port scanning
- Service identification
- Banner grabbing
- Concurrent TCP scanning
- Concurrent ICMP discovery

### Testing Methodologies

- Unit Testing
- Regression Testing
- Data-Driven Testing
- Mocking and Patching
- Arrange-Act-Assert (AAA)
- Deterministic output ordering tests
- Performance Benchmarking

Performance benchmarks are conducted separately from
automated unit tests.

The tests retain their data-driven tables and use mocked network
operations, so the automated suite needs no network access or elevated
privileges. Concurrent mocks select responses by host or port rather
than call order. Call assertions allow any worker order while checking
the exact call count; result assertions still require input order,
including duplicate ports. Dedicated cases reverse future collection
order to verify this behavior.

## How to Run

### Requirements

- Python 3.10 or later
- Git
- Administrator or root privileges for raw ICMP sockets
- Access to an authorized network

The current implementation uses Python's standard library.

### Installation

**1. Clone the repository:**

```bash
git clone https://github.com/noticso/NetWatch.git
```

**2. Navigate to the project directory:**

```bash
cd NetWatch
```

### Run Automated Tests

```bash
python test_netwatch.py
```

Expected output:

```text
NETWATCH - ALL 51 TESTS PASSED
```

### Run Performance Benchmark

```bash
python benchmark_lab.py
```

Configure the benchmark parameters according to your
authorized local network:

```python
subnet = "192.168.1.0/24"
timeout = 1.0
workers = [1, 5, 10, 20, 50]
```

### Basic Usage

NetWatch is currently organized as a collection of reusable
Python functions.

All identifiers, parameters, result keys, comments and messages use
English. The ICMP helpers are `calculate_checksum(data)`,
`measure_rtt(server_ip, payload=b"NetWatch", timeout=1.0)` and
`measure_statistics(server_ip, payload=b"NetWatch", timeout=1.0, attempts=4)`.
Callers should use these names and the English statistics keys below.

```python
from netwatch.icmp import measure_statistics

statistics = measure_statistics("192.168.1.1", attempts=4)
print(statistics)
# Example result (RTTs in milliseconds, packet loss as a percentage):
# {
#     "packets_sent": 4, "packets_received": 3, "packets_lost": 1,
#     "packet_loss": 25.0, "rtt_min": 10.0, "rtt_max": 30.0,
#     "rtt_avg": 20.0
# }
```

When every request times out, all three RTT statistics are `None`.
The `attempts` parameter must be greater than zero.

```python
from netwatch.discovery import discover_hosts, scan_host

hosts = discover_hosts(
    "192.168.1.0/24",
    timeout=1.0,
    max_workers=20
)

print(hosts)

result = scan_host(
    "192.168.1.1",
    [22, 80, 443]
)

print(result)
```

Replace the example network addresses with addresses
belonging to a network you are authorized to scan.

## Project Evolution

### Phase 01 — Networking Fundamentals

Implementation of low-level ICMP communication using
Python raw sockets.

**Main concepts explored:**

- Binary packet construction
- ICMP headers
- Checksum algorithms
- Socket programming
- Network latency measurement

### Phase 02 — Host Monitoring

Introduction of reusable monitoring functions and network
statistics.

**Main concepts explored:**

- DNS resolution
- Packet loss
- RTT statistics
- Continuous monitoring
- Error handling

### Phase 03 — Network Discovery

Development of network-wide discovery and service
identification functionalities.

**Main concepts explored:**

- IPv4 addressing and CIDR
- Subnet generation
- TCP Connect scanning
- Port mapping
- Banner grabbing

### Phase 04 — Concurrent Programming

Optimization of network scanning through multithreading.

**Main concepts explored:**

- Processes and threads
- Concurrency and parallelism
- I/O-bound operations
- ThreadPoolExecutor
- Future objects
- Deterministic result ordering
- Concurrent testing
- Performance benchmarking
### Phase 05 — Software Architecture

Refactoring of the original monolithic implementation
into a modular and reusable Python package.

**Main concepts explored:**

- Modular programming
- Separation of Concerns
- Single Responsibility Principle
- Coupling and cohesion
- Python modules and packages
- Absolute and relative imports
- Dependency management
- Circular dependency prevention
- Unit test refactoring
- Mock namespace resolution
## Development Roadmap

| Phase | Status |
|:---|:---:|
| Networking Fundamentals | ✅ Completed |
| Host Monitoring | ✅ Completed |
| Continuous Monitoring | ✅ Completed |
| Network Discovery | ✅ Completed |
| Service Identification | ✅ Completed |
| Concurrent Scanning | ✅ Completed |
| Performance Benchmarking | ✅ Completed |
| Software Architecture | ✅ Completed |
| Database & Persistence | 🔜 Next |
| Alerting System | ⏳ Planned |
| REST API | ⏳ Planned |
| Web Dashboard | ⏳ Planned |
| Docker & CI/CD | ⏳ Planned |

## Future Architecture

The planned architecture will transform NetWatch from
a collection of Python networking functions into a
complete network monitoring application.

```mermaid
flowchart TD

    A["Web Dashboard"] <--> B["REST API"]
    B <--> C["Application Services"]
    C --> D["Monitoring Engine"]
    C --> E["Discovery Engine"]
    C <--> F["Database"]
    D --> G["Network"]
    E --> G
    D --> H["Alerting System"]
    H --> F

    classDef frontend fill:#CFFAFE,stroke:#0891B2,color:#164E63
    classDef backend fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef engine fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef storage fill:#D1FAE5,stroke:#059669,color:#065F46
    classDef alert fill:#FEF3C7,stroke:#D97706,color:#92400E

    class A frontend
    class B,C backend
    class D,E,G engine
    class F storage
    class H alert
```

*Planned architecture — not yet implemented.*

## Learning Objectives

NetWatch is being developed to gain practical experience in:

- Computer Networking
- Cybersecurity
- Network Protocol Engineering
- Concurrent Programming
- Automated Testing
- Software Engineering
- Backend Development
- Full-Stack Development
- DevOps

## Ethical Use

NetWatch is intended for educational purposes and
authorized network monitoring.

Only scan networks and devices that you own or have
explicit permission to test.

---

<p align="center">
  Built with Python • NetWatch
</p>

<p align="center">
  Discover • Monitor • Analyze
</p>
