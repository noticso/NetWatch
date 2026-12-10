<h1 align="center">🌐 NetWatch</h1>

<p align="center">
  A concurrent Python network monitoring, discovery and service identification system with ICMP, ARP and TCP host discovery, automatic local network detection, SQLite persistence and threshold-based alerting.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.x-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/Networking-ICMP%20%7C%20ARP%20%7C%20TCP%20%7C%20DNS-2563EB?style=for-the-badge" alt="Networking">
  <img src="https://img.shields.io/badge/Concurrency-Multithreading-8B5CF6?style=for-the-badge" alt="Concurrency">
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Tests-192%20Passing-16A34A?style=for-the-badge" alt="Tests">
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
functionalities using Python's standard library and Scapy for Ethernet/ARP communication,
while exploring cybersecurity, concurrent programming and
software engineering principles.

NetWatch currently implements concurrent network discovery
and TCP port scanning, achieving significant performance
improvements through multithreading.

NetWatch also detects the primary IPv4 network automatically and
stores monitoring and scan results in SQLite for historical analysis. The
persistent alert engine tracks connectivity anomalies and their recovery. Advanced
discovery combines ICMP, selective ARP and TCP connection probes to detect
additional hosts that may not answer ICMP.

> **Project Status:** Networking, modular architecture, data persistence,
> automatic local network detection, the alerting system and advanced network discovery are complete.
> The REST API is the next development milestone; the dashboard is planned.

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
- **ICMP Host Discovery** — Identifies hosts responding to ICMP requests.
- **ARP Discovery** — Detects local IPv4 neighbors through Ethernet broadcast requests and records their reported MAC addresses.
- **TCP Host Discovery** — Uses TCP connection attempts; open and refused connections provide evidence of reachability.
- **Advanced Discovery** — Coordinates ICMP, ARP and TCP in that order, probing only remaining addresses and normalizing the results.
- **Selective Discovery** — Supports explicit target subsets, excludes the local source address in advanced scans, and restricts ARP to the verified local network.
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
- **Deterministic Ordering** — Preserves input order for concurrent ICMP and TCP results; ARP results follow response order.
- **Randomized ICMP Identifiers** — Reduces the likelihood
  of request identification collisions.

### Automatic Local Network Detection

- **Interface Inspection** — Retrieves interface addresses and operational state using `psutil`.
- **IPv4 Filtering** — Excludes inactive interfaces, loopback, link-local and unspecified addresses, and addresses without a netmask.
- **Automatic CIDR Calculation** — Derives local subnets from IPv4 addresses and netmasks.
- **Primary Network Selection** — Uses the operating system's routing decision toward a reference IPv4 destination.
- **Automatic Discovery** — Scans the detected network without manual subnet input; manual discovery remains available.

### Data Persistence

- **SQLite Storage** — Stores hosts, ICMP measurements, network scans, TCP scan results and alerts.
- **Relational Schema** — Uses strict tables, primary and foreign keys, uniqueness and validation constraints.
- **Historical Retrieval** — Retrieves monitoring and scan histories with deterministic ordering and configurable limits.
- **Transactional Writes** — Groups related records in a transaction, with commit on success and rollback on failure.
- **UTC Timestamps** — Records measurement and scan completion times in ISO 8601 format.
- **Persistence Integration** — Provides reusable wrappers for monitoring, manual scans and automatic local discovery, including advanced discovery.
- **Schema Migration** — Preserves legacy ICMP scan records while adding discovery method and nullable MAC/RTT fields.

### Alerting System

- **Threshold-Based Alerting** — Evaluates latency, packet loss and ICMP reachability independently.
- **Finite State Machine** — Manages NORMAL, PENDING and FIRING states.
- **Configurable Thresholds** — Supports custom metric and consecutive-measurement thresholds at engine level.
- **Deduplication and Flapping Prevention** — Requires consecutive measurements and prevents duplicate active alerts.
- **Persistent State and History** — Stores counters and triggered/resolved alerts in SQLite.
- **Atomic Processing** — Saves ICMP measurements and alert updates in the same transaction.
- **Missing Measurements** — Treats unavailable RTT as unknown rather than healthy.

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
| sqlite3 / SQLite | Relational storage and transactions |
| datetime | UTC timestamps |
| psutil | Cross-platform network interface inspection |
| Scapy 2.8.0 | Ethernet/ARP packet construction and Layer 2 communication |
| Npcap | Windows packet capture and injection driver for Scapy |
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
│   ├── arp.py
│   ├── advanced_discovery.py
│   ├── dns.py
│   ├── monitoring.py
│   ├── discovery.py
│   ├── services.py
│   ├── interfaces.py
│   ├── database.py
│   ├── alerts.py
│   └── persistence.py
├── data/
│   ├── schema.sql
│   └── migrations/
│       └── 001_advanced_discovery.sql
├── tests/
│   ├── __init__.py
│   ├── test_netwatch.py
│   ├── test_database.py
│   ├── test_persistence.py
│   ├── test_interfaces.py
│   ├── test_alerts.py
│   ├── test_arp.py
│   ├── test_tcp_discovery.py
│   ├── test_migrations.py
│   └── test_advanced_discovery.py
├── main.py
├── requirements.txt
├── benchmark_lab.py
├── README.md
└── .gitignore
```

### Module Responsibilities

| Module | Responsibility |
|:---|:---|
| `icmp.py` | ICMP packets, checksums, RTT and packet loss statistics |
| `tcp.py` | TCP connections, port state detection and single-host TCP discovery |
| `arp.py` | ARP construction, validation, interface mapping and selective local discovery |
| `advanced_discovery.py` | ICMP/ARP/TCP orchestration and result aggregation |
| `dns.py` | Hostname resolution |
| `monitoring.py` | Host and continuous monitoring |
| `discovery.py` | Subnet generation, host discovery and concurrent scanning |
| `services.py` | Port mapping, banner grabbing and service identification |
| `interfaces.py` | Interface filtering, CIDR calculation and primary network detection |
| `database.py` | SQLite initialization, persistence and historical queries |
| `alerts.py` | Rule evaluation, state transitions and alert processing |
| `persistence.py` | Orchestration of networking, alerts, database writes and transactions |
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
        I["interfaces.py"]
        P["persistence.py"]
        DB["database.py"]
        AL["alerts.py"]
        ARP["arp.py"]
        ADV["advanced_discovery.py"]

        B --> D
        B --> E

        C --> D
        C --> F
        C --> G
        C --> I
        P --> C
        P --> D
        P --> E
        P --> I
        P --> DB
        P --> AL
        AL --> DB
        P --> ADV
        P --> ARP
        ADV --> C
        ADV --> ARP
        ARP --> C
        ARP --> I
    end

    DB --> SQL[("SQLite")]
    I --> PS["psutil"]
    ARP --> SC["Scapy"]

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
    class B,C,P,AL,ADV orchestration
    class ARP,SC core
    class I core
    classDef storage fill:#D1FAE5,stroke:#059669,color:#065F46
    class DB,SQL storage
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
host discovery, port scanning, service identification and persistent alerting.

### Network Discovery Flow

```mermaid
flowchart TD

    subgraph S1["01 · NETWORK INPUT"]
        AUTO["Automatic Local Network Detection"]
        A["IPv4 Subnet / CIDR"]
        AUTO --> A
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

    class AUTO,A,B input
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

### Advanced Network Discovery Flow

```mermaid
flowchart TD
    A["Validate local network and subnet"] --> B["Generate candidates; exclude source IP"]
    B --> C["Concurrent ICMP discovery"]
    C --> D["Filter remaining addresses"]
    D --> E["Selective ARP discovery"]
    E --> F["Filter remaining addresses"]
    F --> G["Concurrent TCP host discovery"]
    C --> H["Aggregate results"]
    E --> H
    G --> H
    H --> I["Optional SQLite persistence"]
```

The orchestrator uses the first successful method per IP. ARP maps the
source IPv4 address to a unique Scapy interface and explicitly sets source
IP and MAC fields. ARP requests exclude the source and use only eligible
addresses within the selected subnet (up to 4096 addresses). Responses are
checked for the ARP layer, reply opcode and requested source IP, then
deduplicated by IP. ARP replies are not authenticated and can be affected by
proxy ARP or spoofing.

TCP discovery uses normal connection attempts on ports 80, 443 and 22 by
default, stopping at the first open or refused connection for each host.
Timeouts and unknown errors are inconclusive; a refusal may also come from
an intermediate firewall. No reply is not proof that a device is offline.
The timeout is per probe, not a global scan deadline.

| Discovery method | RTT (ms) | MAC |
|:---|:---|:---|
| ICMP | Measured | `None` |
| ARP | `None` | Reported MAC |
| TCP | `None` | `None` |

Results contain `ip`, `mac`, `rtt` and `discovery_method`, grouped in
ICMP → ARP → TCP order. Because later stages skip already discovered hosts,
ICMP results do not include MAC addresses. A quick ICMP-only scan remains
available; service/port scanning is a separate operation.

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

### Automatic Local Network Detection Flow

```mermaid
flowchart TD
    A["Interface addresses and status"] --> B["Filter eligible IPv4 addresses"]
    B --> C["Calculate candidate CIDR networks"]
    R["UDP route selection"] --> I["Primary local IPv4"]
    C --> M{"Matching candidate?"}
    I --> M
    M -->|Yes| V{"Supported subnet?"}
    M -->|No| E["Report detection failure"]
    V -->|Yes| D["Discover hosts"]
    V -->|No| E
    D --> S["Structured results"]
    S -->|Optional persistence| DB[("SQLite")]
    classDef input fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef core fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef storage fill:#D1FAE5,stroke:#059669,color:#065F46
    class A,R,I input
    class B,C,M,V,D core
    class S,DB storage
```

The routing probe uses a UDP socket connected to `8.8.8.8:80` without
sending application data. The selected local IPv4 address is matched against
eligible interface addresses. This is a routing-based heuristic, not a guarantee
that the selected interface is a physical LAN: VPNs and custom routes can affect
selection. If no matching network is found, automatic discovery fails rather
than choosing an arbitrary interface. Discovery is limited to subnets with at
most 4096 addresses. ICMP discovery identifies responsive hosts only.

## Data Persistence Architecture

The schema is defined in `data/schema.sql`. The local database is generated
from that schema and is excluded from version control. Networking functions
remain independent of SQLite; `persistence.py` coordinates measurements,
scans and database operations.

### Conceptual Database Design

The conceptual model includes host measurements, network discovery, TCP scans,
current alert states and historical alerts. The previous static ER image is
superseded by this editable diagram.

```mermaid
erDiagram
    HOSTS ||--o{ ICMP_STATISTICS : has
    HOSTS ||--o{ NETWORK_SCAN_HOSTS : detected_in
    NETWORK_SCANS ||--o{ NETWORK_SCAN_HOSTS : contains
    HOSTS ||--o{ TCP_SCANS : has
    TCP_SCANS ||--o{ TCP_RESULTS : produces
    HOSTS ||--o{ ALERT_STATES : has
    HOSTS ||--o{ ALERTS : generates
```

### Entity Relationship Diagram

```mermaid
erDiagram
    HOSTS ||--o{ ICMP_STATISTICS : has
    HOSTS ||--o{ NETWORK_SCAN_HOSTS : detected_in
    NETWORK_SCANS ||--o{ NETWORK_SCAN_HOSTS : contains
    HOSTS ||--o{ TCP_SCANS : has
    TCP_SCANS ||--o{ TCP_RESULTS : produces
    HOSTS ||--o{ ALERT_STATES : has
    HOSTS ||--o{ ALERTS : generates
    HOSTS {
        INTEGER id PK
        TEXT ip_address UK
        TEXT hostname
    }
    ICMP_STATISTICS {
        INTEGER id PK
        INTEGER host_id FK
        TEXT timestamp
        INTEGER packets_sent
        INTEGER packets_received
        REAL rtt_min
        REAL rtt_max
        REAL rtt_avg
    }
    NETWORK_SCANS {
        INTEGER id PK
        TEXT timestamp
        TEXT subnet
        INTEGER max_workers
        REAL timeout
    }
    NETWORK_SCAN_HOSTS {
        INTEGER network_scan_id PK, FK
        INTEGER host_id PK, FK
        REAL rtt
        TEXT mac_address
        TEXT discovery_method
    }
    TCP_SCANS {
        INTEGER id PK
        INTEGER host_id FK
        TEXT timestamp
        REAL timeout
    }
    TCP_RESULTS {
        INTEGER id PK
        INTEGER tcp_scan_id FK
        INTEGER port
        TEXT status
        TEXT banner
    }
    ALERT_STATES {
        INTEGER host_id PK, FK
        TEXT alert_type PK
        TEXT state
        INTEGER failure_count
        INTEGER recovery_count
    }
    ALERTS {
        INTEGER id PK
        INTEGER host_id FK
        TEXT alert_type
        TEXT severity
        TEXT triggered_at
        TEXT resolved_at
    }
```

### Storage Design

| Table | Responsibility |
|:---|:---|
| `hosts` | Unique monitored IPv4 addresses and optional hostnames |
| `icmp_statistics` | Historical packet counts and RTT measurements |
| `network_scans` | Network scan metadata |
| `network_scan_hosts` | Hosts detected in each scan, nullable RTT/MAC and discovery method |
| `tcp_scans` | TCP scan metadata associated with a host |
| `tcp_results` | Individual port states and optional banners |
| `alert_states` | Current state and consecutive counters per host and rule |
| `alerts` | Historical alert activation and resolution timestamps |

Packet loss and lost-packet counts are calculated during retrieval rather than
stored redundantly. RTT values are in milliseconds; all RTT statistics are NULL
when no ICMP response is received. Conventional service names are not persisted.
Host identity is based on the stored IP address, not a permanent device identity.

### Advanced Discovery Storage Constraints

`network_scan_hosts` retains its composite primary key and foreign keys.
`discovery_method` is mandatory and restricted to `ICMP`, `ARP` or `TCP`.
The table enforces the method-specific RTT/MAC combinations shown above;
RTT must be non-negative when present. MAC presence is checked, not format.
The Python retrieval key is `mac`, while the SQL column is `mac_address`.
Legacy ICMP input dictionaries remain supported by `save_network_scan()`.

### Transaction Flow

```mermaid
flowchart TD
    A["Collect network results"] --> B["Open database connection"]
    B --> C["Write related records"]
    C --> D{"Successful?"}
    D -->|Yes| E["Commit"]
    D -->|No| F["Rollback and propagate error"]
    E --> G["Close connection"]
    F --> G
    classDef core fill:#EDE9FE,stroke:#7C3AED,color:#4C1D95
    classDef storage fill:#D1FAE5,stroke:#059669,color:#065F46
    class A,B,C,D core
    class E,F,G storage
```

Network operations complete before the write transaction is opened. Lower-level
write functions receive a connection; transaction ownership belongs to the
caller. Persistence wrappers manage commit, rollback and connection closure.

## Alerting Architecture

### Alert Rules

| Rule | Default condition | Severity |
|:---|:---|:---|
| `HIGH_LATENCY` | Average RTT > 100 ms | WARNING |
| `HIGH_PACKET_LOSS` | Packet loss ≥ 25% | WARNING |
| `HOST_UNREACHABLE` | Packet loss = 100% | CRITICAL |

Rules are evaluated independently. Complete packet loss can trigger both
packet-loss and reachability alerts. ICMP non-response does not prove that a
host is offline. Missing RTT produces an unknown latency evaluation (`None`).

### Alert Lifecycle

```mermaid
stateDiagram-v2
    [*] --> NORMAL
    NORMAL --> NORMAL: Normal or unknown
    NORMAL --> PENDING: First anomaly below threshold
    NORMAL --> FIRING: Failure threshold is 1
    PENDING --> PENDING: Anomaly below threshold
    PENDING --> NORMAL: Normal or unknown
    PENDING --> FIRING: Failure threshold reached
    FIRING --> FIRING: Anomaly or unknown resets recovery
    FIRING --> FIRING: Normal below recovery threshold
    FIRING --> NORMAL: Recovery threshold reached
```

By default, three consecutive abnormal measurements trigger an alert and
three consecutive normal measurements resolve it. Unknown measurements break
consecutive sequences without resolving an active alert.

| State | Failure count | Recovery count |
|:---|:---|:---|
| NORMAL | 0 | 0 |
| PENDING | Positive | 0 |
| FIRING | 0 | Non-negative |

Counters reset upon activation and resolution. A `TRIGGER` event is generated
when entering FIRING; a `RESOLVE` event is generated when returning from FIRING
to NORMAL. Other transitions produce no event.

### Persistent Alert Processing

```mermaid
flowchart TD
    A["ICMP statistics"] --> B["Save measurement"]
    B --> C["Evaluate alert rules"]
    C --> D["Load state or initialize NORMAL"]
    D --> E["Calculate next state"]
    E --> F{"Transition event"}
    F -->|TRIGGER| G["Create alert"]
    F -->|RESOLVE| H["Resolve active alert"]
    F -->|None| I["Upsert alert state"]
    G --> I
    H --> I
    I --> J{"More rules?"}
    J -->|Yes| D
    J -->|No| K["Commit transaction"]
    classDef engine fill:#DBEAFE,stroke:#2563EB,color:#1E3A8A
    classDef storage fill:#D1FAE5,stroke:#059669,color:#065F46
    classDef alert fill:#FEF3C7,stroke:#D97706,color:#92400E
    class A,C,E engine
    class B,D,I,K storage
    class F,G,H alert
```

The `alert_states` table uses a composite primary key `(host_id, alert_type)`.
The `alerts` table stores historical events, with `resolved_at IS NULL`
representing an active alert. The partial unique index `unique_active_alert`
prevents multiple active alerts for the same host and rule. Resolution
preserves the historical record and permits later reactivation.

`monitor_and_save()` saves measurements and processes all rules using the same
connection and timestamp before committing. Any exception rolls back the
transaction. A failed resolution raises an error rather than silently updating
the state. Lower-level alert functions do not commit or roll back independently.

Alert evaluation is performed when `monitor_and_save()` is called; a standalone
background scheduler and external notifications are not yet implemented.
Metric and state thresholds are configurable through the alert engine functions;
the monitoring wrapper currently uses defaults.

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

### Advanced Discovery Benchmark (December 10, 2026)

| Method | Discovered hosts | Execution time |
|:---|---:|---:|
| ICMP only | 9 | 13.105 s |
| ICMP + ARP + TCP | 10 | 53.647 s |

Both runs used a local /24 Ethernet network on Windows, 20 workers and a
1-second per-probe timeout. Advanced discovery took 40.542 s longer (4.09x
as long). The raw host count increased from 9 to 10 (+11.1%). An earlier
advanced scan returned 7 ICMP and 3 ARP results, with no additional TCP hits.

These are single-run observations, not a controlled comparison: the ICMP-only
run did not explicitly exclude the local source IP, whereas advanced discovery
did. Network conditions and device availability may also change. The numbers
do not establish a general detection-rate improvement. TCP timeout accumulation
is a likely contributor to the added time; per-stage timing was not measured.

## Testing

NetWatch currently includes **192 passing automated tests**, as reported in local development.

| Test Suite | File | Tests |
|:---|:---|---:|
| Networking | `tests/test_netwatch.py` | 51 |
| Database | `tests/test_database.py` | 48 |
| Persistence Integration | `tests/test_persistence.py` | 12 |
| Network Interfaces | `tests/test_interfaces.py` | 10 |
| Alert Engine | `tests/test_alerts.py` | 22 |
| ARP Discovery | `tests/test_arp.py` | 17 |
| TCP Host Discovery | `tests/test_tcp_discovery.py` | 10 |
| Database Migration | `tests/test_migrations.py` | 8 |
| Advanced Discovery | `tests/test_advanced_discovery.py` | 14 |
| **Total** | | **192** |

Counts refer to named tests; some contain multiple data-driven cases.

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
- Schema initialization, integrity constraints and transactions
- Host and scan persistence and historical retrieval
- Networking-to-database integration with temporary SQLite databases
- Interface filtering, automatic subnet calculation and routing selection
- Automatic discovery and persistence delegation
- Alert rules, threshold boundaries and state transitions
- Missing measurements, severity mapping and independent rules
- Alert constraints, deduplication, recovery and reactivation
- Persistent counters across connections and transactional rollback
- ARP packet construction, validation, interface mapping, selective targets and deduplication
- TCP reachability detection, early return and concurrent ordering
- Legacy schema migration, data preservation, foreign keys and method-specific constraints
- Advanced orchestration, source exclusion, normalized results, automatic persistence and rollback

### Testing Methodologies

- Unit Testing
- Integration Testing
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
- SQLite 3.37 or later (required for STRICT tables)
- Git
- Administrator or root privileges for raw ICMP sockets
- Access to an authorized network

Core networking and persistence use Python's standard library.
Automatic interface inspection requires `psutil`, pinned in `requirements.txt`.
ARP discovery additionally requires `scapy==2.8.0` and, on Windows,
[Npcap](https://npcap.com/). Install Npcap using its official installer;
packet injection/capture may require elevated privileges. On Linux, ensure
appropriate raw socket and packet capture permissions. The Windows LAN is the
reported real-network test environment; Linux behavior has not been verified.

### Installation

**1. Clone the repository:**

```bash
git clone https://github.com/noticso/NetWatch.git
```

**2. Navigate to the project directory:**

```bash
cd NetWatch
```

**3. Install dependencies (preferably in a virtual environment):**

```bash
python -m pip install -r requirements.txt
```

Check the SQLite runtime version if needed:

```bash
python -c "import sqlite3; print(sqlite3.sqlite_version)"
```

### Run Automated Tests

```bash
python -m tests.test_netwatch
python -m tests.test_database
python -m tests.test_persistence
python -m tests.test_interfaces
python -m tests.test_alerts
python -m tests.test_arp
python -m tests.test_tcp_discovery
python -m tests.test_migrations
python -m tests.test_advanced_discovery
```

Expected result: all 192 named tests pass. Automated tests mock network
operations and use temporary databases rather than the production database.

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

### Automatic Local Discovery

```python
from netwatch.interfaces import get_primary_network
from netwatch.discovery import discover_local_network

network = get_primary_network()
print(network)

# Only proceed if the detected network is authorized for scanning.
# hosts = discover_local_network(timeout=1.0, max_workers=20)
```

`get_primary_network()` returns the interface name, IPv4 address, netmask and
CIDR subnet, or `None` when no match is found. `discover_local_network()`
raises `RuntimeError` if detection fails or the subnet is unsupported.

### Advanced Discovery Usage

```python
from netwatch.interfaces import get_primary_network
from netwatch.advanced_discovery import discover_advanced

network = get_primary_network()
print(network)

# After verifying that the detected network is authorized:
# if network is not None:
#     hosts = discover_advanced(
#         network["subnet"], network["subnet"], network["ip_address"],
#         timeout=1.0, max_workers=20, tcp_ports=[80, 443, 22]
#     )
#     print(hosts)
```

Illustrative normalized result:

```python
[
    {"ip": "192.168.1.1", "mac": None, "rtt": 2.45,
     "discovery_method": "ICMP"},
    {"ip": "192.168.1.12", "mac": "02:00:00:00:00:12", "rtt": None,
     "discovery_method": "ARP"},
    {"ip": "192.168.1.25", "mac": None, "rtt": None,
     "discovery_method": "TCP"}
]
```

`discover_hosts()` and `discover_arp_subnet()` accept an optional
`target_hosts` list: `None` means all eligible candidates; `[]` means no
candidates. `discover_tcp_hosts()` accepts an explicit list of addresses.
`discover_advanced()` returns an empty list for invalid local configuration
or no discovered hosts; its persistence wrapper raises `ValueError` for
invalid subnet or local network configuration.

### Persistent Monitoring and Discovery

```python
from netwatch.database import initialize_database, get_connection, get_hosts, get_network_scans
from netwatch.persistence import discover_local_and_save

DB_PATH = "data/netwatch.db"
initialize_database(DB_PATH, "data/schema.sql")  # Fresh or already migrated database

# Only on an authorized network:
# hosts = discover_local_and_save(DB_PATH)

connection = get_connection(DB_PATH)
try:
    print(get_hosts(connection))
    print(get_network_scans(connection, limit=10))
finally:
    connection.close()
```

Other persistence entry points include `monitor_and_save(db_path, hostname)`,
`discover_and_save(db_path, subnet, timeout, max_workers)` and
`scan_and_save(db_path, host, ports, timeout)`. Historical data can be queried
using `get_icmp_history`, `get_network_scan_hosts`, `get_tcp_scans` and
`get_tcp_scan_results`.

Advanced persistence entry points:

```python
from netwatch.persistence import (
    discover_advanced_and_save, discover_advanced_local_and_save
)

# Only after database initialization/migration and network authorization:
# hosts = discover_advanced_local_and_save("data/netwatch.db")
```

The explicit wrapper takes `db_path`, `subnet`, `local_subnet`, `source_ip`,
`timeout`, `max_workers` and optional `tcp_ports`. The automatic wrapper
selects the primary network before delegating. Both preserve transaction
ownership and propagate database failures after rollback.

### Persistent Alert Monitoring

```python
from netwatch.database import (
    initialize_database, get_connection, get_hosts,
    get_active_alerts, get_alert_history
)
from netwatch.persistence import monitor_and_save

DB_PATH = "data/netwatch.db"
initialize_database(DB_PATH, "data/schema.sql")  # Fresh or already migrated database

# Repeat for an authorized host to evaluate consecutive measurements.
# monitor_and_save(DB_PATH, "192.168.1.1")

connection = get_connection(DB_PATH)
try:
    print(get_active_alerts(connection))
    for host in get_hosts(connection):
        print(get_alert_history(connection, host["id"], limit=10))
finally:
    connection.close()
```

### Migrating an Existing Database

Fresh installations use `data/schema.sql` directly. Existing databases with
legacy three-column `network_scan_hosts` require the one-time migration
`data/migrations/001_advanced_discovery.sql`. Rerunning `initialize_database()`
alone will not change an existing table. Databases predating the alerting
milestone may also need the additive tables/index from the current schema.

Stop all NetWatch processes and close database editors before migration.
Inspect the current columns first:

```bash
python -c "import sqlite3; c=sqlite3.connect('file:data/netwatch.db?mode=ro', uri=True); print(c.execute('PRAGMA table_info(network_scan_hosts)').fetchall()); c.close()"
```

If `mac_address` and `discovery_method` already exist, do not rerun this
migration. If the table has only `network_scan_id`, `host_id` and `rtt`,
create a fresh backup (choose an unused backup filename):

```bash
python -c "import sqlite3; s=sqlite3.connect('file:data/netwatch.db?mode=ro', uri=True); b=sqlite3.connect('data/netwatch_pre_advanced_backup.db'); s.backup(b); b.close(); s.close()"
python -c "import sqlite3; c=sqlite3.connect('file:data/netwatch_pre_advanced_backup.db?mode=ro', uri=True); print(c.execute('PRAGMA integrity_check').fetchall()); print(c.execute('PRAGMA foreign_key_check').fetchall()); c.close()"
```

Proceed only if the backup reports `[('ok',)]` and `[]`. Apply the migration
once (the script enables foreign keys and uses a transaction):

```bash
python -c "import sqlite3; from pathlib import Path; c=sqlite3.connect('file:data/netwatch.db?mode=rw', uri=True); c.executescript(Path('data/migrations/001_advanced_discovery.sql').read_text(encoding='utf-8')); c.close()"
```

The script creates a replacement table, copies existing rows with `NULL`
MAC and `ICMP` method, drops the old table and renames the replacement.
Verify structural integrity, foreign keys and preservation of the legacy rows:

```bash
python -c "import sqlite3; o=sqlite3.connect('file:data/netwatch_pre_advanced_backup.db?mode=ro', uri=True); n=sqlite3.connect('file:data/netwatch.db?mode=ro', uri=True); q='SELECT network_scan_id, host_id, rtt FROM network_scan_hosts ORDER BY 1, 2'; print('Data preserved:', o.execute(q).fetchall()==n.execute(q).fetchall()); print(n.execute('PRAGMA integrity_check').fetchall()); print(n.execute('PRAGMA foreign_key_check').fetchall()); o.close(); n.close()"
```

Expected: `Data preserved: True`, `[('ok',)]`, and `[]`. Retain the backup.
If migration fails, stop and inspect the error before retrying or restoring.
This is a specific migration script, not an automatic migration/versioning
framework. Keep local databases and backups out of version control.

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

### Phase 06 — Database & Persistence

Implementation of a relational SQLite schema, historical queries and
transactional integration with networking functions.

**Main concepts explored:**

- Conceptual, logical and physical database design
- Entity relationships, normalization and integrity constraints
- Parameterized queries, UPSERT and data retrieval
- Transaction management and UTC timestamps
- Separation of persistence and networking responsibilities
- Database and integration testing

### Phase 07 — Automatic Local Network Detection

Detection of eligible IPv4 interfaces, automatic CIDR calculation and
routing-based selection of the primary network, integrated with discovery
and persistence.

**Main concepts explored:**

- Network interfaces and operational state
- IPv4 address filtering and subnet masks
- Routing and UDP socket behavior
- Dependency management with `requirements.txt`
- Mocked interface and discovery tests

### Phase 08 — Alerting System

Implementation of a persistent threshold-based alert engine integrated with
ICMP monitoring and SQLite.

**Main concepts explored:**

- Finite State Machines (FSM) and alert lifecycle management
- Threshold-based rule evaluation and severity mapping
- Deduplication and flapping prevention
- Pure functions and software orchestration
- Composite keys and partial unique indexes
- Transactional consistency and atomicity
- Unit and integration testing

### Phase 09 — Advanced Network Discovery

Implementation of selective, multi-protocol discovery with unified results,
automatic local execution and backward-compatible SQLite persistence.

**Main concepts explored:**

- Ethernet framing and ARP request/reply validation
- Scapy and Npcap, interface mapping and source address selection
- TCP connection-based reachability and early return
- Selective probing, deduplication and orchestration
- Nullable fields and method-specific relational constraints
- Transactional schema migration, backups and integrity verification
- Regression testing and detection/time trade-offs

## Development Roadmap

**Progress: 12 of 15 milestones completed (80%).** This measures completed
milestones, not remaining development time.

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
| Database & Persistence | ✅ Completed |
| Automatic Local Network Detection | ✅ Completed |
| Alerting System | ✅ Completed |
| Advanced Network Discovery | ✅ Completed |
| REST API (FastAPI) | 🔜 Next |
| Web Dashboard (React) | ⏳ Planned |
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

*Target architecture: networking engines (including advanced discovery), SQLite persistence and alerting are implemented; the REST API, dashboard and deployment automation are planned.*

## Learning Objectives

NetWatch is being developed to gain practical experience in:

- Computer Networking
- Cybersecurity
- Network Protocol Engineering
- Concurrent Programming
- Automated Testing
- Software Engineering
- Relational Database Design and Persistence
- Network Interface Detection and Routing
- Finite State Machines and Persistent Alerting
- Ethernet and Multi-Protocol Host Discovery
- Database Migration and Data Integrity
- Backend Development
- Full-Stack Development
- DevOps

## Ethical Use

NetWatch is intended for educational purposes and
authorized network monitoring.

Only scan networks and devices that you own or have
explicit permission to test. Automatic detection does not establish authorization;
verify the selected network before scanning.

---

<p align="center">
  Built with Python • NetWatch
</p>

<p align="center">
  Discover • Monitor • Analyze
</p>
