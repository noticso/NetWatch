
import sqlite3

from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import contextmanager
from unittest.mock import patch
from scapy.all import ARP

from netwatch.discovery import (
    get_remaining_hosts,
    discover_hosts
)

from netwatch.arp import build_arp_scan_request

from netwatch.advanced_discovery import (
    discover_advanced,
    aggregate_discovery_results
)

from netwatch.database import (
    initialize_database,
    get_connection,
    save_network_scan,
    get_network_scan_hosts,
    get_network_scans
)

from netwatch.persistence import (
    discover_advanced_and_save,
    discover_advanced_local_and_save
)


# CONSTANTS

ADV = "netwatch.advanced_discovery"
DISCOVERY = "netwatch.discovery"
PERSISTENCE = "netwatch.persistence"

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = ROOT / "data" / "schema.sql"

SUBNET = "192.168.1.0/29"
SOURCE_IP = "192.168.1.2"
SOURCE_MAC = "02:00:00:00:00:02"

HOSTS = [
    "192.168.1.1",
    "192.168.1.2",
    "192.168.1.3",
    "192.168.1.4",
    "192.168.1.5",
    "192.168.1.6"
]

PORTS = [80, 443, 22]
TIMESTAMP = "2026-12-10T10:00:00.000Z"

NETWORK = {
    "name": "Ethernet",
    "ip_address": SOURCE_IP,
    "netmask": "255.255.255.248",
    "subnet": SUBNET
}

ICMP_HOSTS = [
    {"ip": HOSTS[0], "rtt": 12.5}
]

ARP_HOSTS = [
    {"ip": HOSTS[2], "mac": "02:00:00:00:00:03"}
]

TCP_HOSTS = [
    {"ip": HOSTS[3]}
]

EXPECTED = [
    {
        "ip": HOSTS[0],
        "mac": None,
        "rtt": 12.5,
        "discovery_method": "ICMP"
    },
    {
        "ip": HOSTS[2],
        "mac": "02:00:00:00:00:03",
        "rtt": None,
        "discovery_method": "ARP"
    },
    {
        "ip": HOSTS[3],
        "mac": None,
        "rtt": None,
        "discovery_method": "TCP"
    }
]


# HELPERS

@contextmanager
def temporary_database():
    with TemporaryDirectory() as directory:
        path = str(Path(directory) / "test.db")
        initialize_database(path, str(SCHEMA))
        yield path


@contextmanager
def read_database(path):
    connection = get_connection(path)

    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def mocked_discovery():
    with (
        patch(
            f"{ADV}.validate_local_network",
            return_value=True
        ),
        patch(
            f"{ADV}.discover_hosts",
            return_value=ICMP_HOSTS
        ) as icmp,
        patch(
            f"{ADV}.discover_arp_subnet",
            return_value=ARP_HOSTS
        ) as arp,
        patch(
            f"{ADV}.discover_tcp_hosts",
            return_value=TCP_HOSTS
        ) as tcp
    ):
        yield icmp, arp, tcp


@contextmanager
def mocked_persistence():
    with (
        patch(
            f"{PERSISTENCE}.validate_local_network",
            return_value=True
        ),
        patch(
            f"{PERSISTENCE}.discover_advanced",
            return_value=EXPECTED
        ) as discover
    ):
        yield discover


def count(connection, table):
    return connection.execute(
        f"SELECT COUNT(*) FROM {table}"
    ).fetchone()[0]


# TESTS

def adv01():
    hosts = HOSTS.copy()
    discovered = ICMP_HOSTS + ARP_HOSTS

    result = get_remaining_hosts(hosts, discovered)

    assert result == [
        HOSTS[1],
        HOSTS[3],
        HOSTS[4],
        HOSTS[5]
    ]

    assert hosts == HOSTS
    assert get_remaining_hosts(hosts, []) == hosts
    assert get_remaining_hosts([], discovered) == []


def adv02():
    targets = [HOSTS[0], HOSTS[3], "10.0.0.1"]

    with patch(
        f"{DISCOVERY}.measure_rtt",
        return_value=15.0
    ) as measure:

        result = discover_hosts(
            SUBNET,
            target_hosts=targets
        )

        assert result == [
            {"ip": HOSTS[0], "rtt": 15.0},
            {"ip": HOSTS[3], "rtt": 15.0}
        ]

        assert measure.call_count == 2

        measure.assert_any_call(HOSTS[0], timeout=1.0)
        measure.assert_any_call(HOSTS[3], timeout=1.0)


def adv03():
    packet = build_arp_scan_request(
        SUBNET,
        SOURCE_IP,
        SOURCE_MAC,
        target_hosts=[
            HOSTS[0],
            HOSTS[1],
            HOSTS[3],
            "10.0.0.1"
        ]
    )

    assert packet is not None

    targets = [
        request[ARP].pdst
        for request in packet
    ]

    assert targets == [HOSTS[0], HOSTS[3]]


def adv04():
    with patch(
        f"{DISCOVERY}.measure_rtt"
    ) as measure:

        assert discover_hosts(
            SUBNET,
            target_hosts=[]
        ) == []

        measure.assert_not_called()

    assert build_arp_scan_request(
        SUBNET,
        SOURCE_IP,
        SOURCE_MAC,
        target_hosts=[]
    ) is None


def adv05():
    result = aggregate_discovery_results(
        ICMP_HOSTS,
        ARP_HOSTS,
        TCP_HOSTS
    )

    assert result == EXPECTED

    assert ICMP_HOSTS == [
        {"ip": HOSTS[0], "rtt": 12.5}
    ]

    assert ARP_HOSTS == [
        {"ip": HOSTS[2], "mac": "02:00:00:00:00:03"}
    ]

    assert TCP_HOSTS == [
        {"ip": HOSTS[3]}
    ]

    assert aggregate_discovery_results([], [], []) == []


def adv06():
    with mocked_discovery() as (icmp, arp, tcp):

        result = discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP
        )

        assert result == EXPECTED

        icmp.assert_called_once_with(
            SUBNET,
            1.0,
            20,
            [
                HOSTS[0],
                HOSTS[2],
                HOSTS[3],
                HOSTS[4],
                HOSTS[5]
            ]
        )

        arp.assert_called_once_with(
            SUBNET,
            SUBNET,
            SOURCE_IP,
            1.0,
            [
                HOSTS[2],
                HOSTS[3],
                HOSTS[4],
                HOSTS[5]
            ]
        )

        tcp.assert_called_once_with(
            [
                HOSTS[3],
                HOSTS[4],
                HOSTS[5]
            ],
            PORTS,
            1.0,
            20
        )


def adv07():
    with mocked_discovery() as (icmp, arp, tcp):

        assert discover_advanced(
            "10.0.0.0/24",
            SUBNET,
            SOURCE_IP
        ) == []

        icmp.assert_not_called()
        arp.assert_not_called()
        tcp.assert_not_called()

    with (
        patch(
            f"{ADV}.validate_local_network",
            return_value=False
        ),
        patch(f"{ADV}.discover_hosts") as icmp
    ):
        assert discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP
        ) == []

        icmp.assert_not_called()


def adv08():
    with mocked_discovery() as (icmp, arp, tcp):

        discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP
        )

        assert SOURCE_IP not in icmp.call_args.args[3]
        assert SOURCE_IP not in arp.call_args.args[4]
        assert SOURCE_IP not in tcp.call_args.args[0]

    with mocked_discovery() as (icmp, arp, tcp):

        assert discover_advanced(
            f"{SOURCE_IP}/32",
            SUBNET,
            SOURCE_IP
        ) == []

        icmp.assert_not_called()
        arp.assert_not_called()
        tcp.assert_not_called()


def adv09():
    with mocked_discovery() as (_, _, tcp):

        discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP
        )

        assert tcp.call_args.args[1] == PORTS


def adv10():
    custom_ports = [8080, 8443]

    with mocked_discovery() as (icmp, arp, tcp):

        discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP,
            timeout=2.5,
            max_workers=5,
            tcp_ports=custom_ports
        )

        assert tcp.call_args.args[1:] == (
            custom_ports,
            2.5,
            5
        )

        assert icmp.call_args.args[1:3] == (2.5, 5)
        assert arp.call_args.args[3] == 2.5

    with mocked_discovery() as (_, _, tcp):

        discover_advanced(
            SUBNET,
            SUBNET,
            SOURCE_IP,
            tcp_ports=[]
        )

        assert tcp.call_args.args[1] == []


def adv11():
    with temporary_database() as path:

        with (
            mocked_persistence() as discover,
            patch(
                "netwatch.discovery.resolve_ip",
                return_value=None
            ),
            patch(
                "netwatch.discovery.identify_vendor",
                return_value=None
            )
        ):
            result = discover_advanced_and_save(
                path,
                SUBNET,
                SUBNET,
                SOURCE_IP
            )

            expected = [
                {
                    **host,
                    "hostname": None,
                    "vendor": None
                }
                for host in EXPECTED
            ]

            assert result == expected
            discover.assert_called_once()

        with read_database(path) as connection:

            scans = get_network_scans(connection)

            assert len(scans) == 1

            stored = get_network_scan_hosts(
                connection,
                scans[0]["id"]
            )

            normalized = [
                {
                    "ip": host["ip_address"],
                    "mac": host["mac"],
                    "rtt": host["rtt"],
                    "discovery_method": host["discovery_method"]
                }
                for host in stored
            ]

            assert normalized == EXPECTED
def adv12():
    with (
        patch(
            f"{PERSISTENCE}.get_primary_network",
            return_value=NETWORK
        ),
        patch(
            f"{PERSISTENCE}.discover_advanced_and_save",
            return_value=EXPECTED
        ) as save
    ):
        result = discover_advanced_local_and_save(
            "test.db"
        )

        assert result == EXPECTED

        save.assert_called_once_with(
            "test.db",
            SUBNET,
            SUBNET,
            SOURCE_IP,
            1.0,
            20,
            None
        )

    with patch(
        f"{PERSISTENCE}.get_primary_network",
        return_value=None
    ):
        try:
            discover_advanced_local_and_save("test.db")
        except RuntimeError as error:
            assert str(error) == "Unable to detect primary network"
        else:
            raise AssertionError("Expected RuntimeError")


def adv13():
    with temporary_database() as path:

        def failing_save(*args, **kwargs):
            save_network_scan(*args, **kwargs)
            raise RuntimeError("Simulated persistence failure")

        with (
            mocked_persistence(),
            patch(
                f"{PERSISTENCE}.save_network_scan",
                side_effect=failing_save
            )
        ):
            try:
                discover_advanced_and_save(
                    path,
                    SUBNET,
                    SUBNET,
                    SOURCE_IP
                )
            except RuntimeError as error:
                assert str(error) == "Simulated persistence failure"
            else:
                raise AssertionError("Expected RuntimeError")

        with read_database(path) as connection:

            assert count(connection, "hosts") == 0
            assert count(connection, "network_scans") == 0
            assert count(connection, "network_scan_hosts") == 0


def adv14():
    invalid_hosts = [
        {
            "ip": HOSTS[0],
            "mac": None,
            "rtt": None,
            "discovery_method": "ICMP"
        },
        {
            "ip": HOSTS[0],
            "mac": None,
            "rtt": None,
            "discovery_method": "ARP"
        },
        {
            "ip": HOSTS[0],
            "mac": None,
            "rtt": 15.0,
            "discovery_method": "TCP"
        },
        {
            "ip": HOSTS[0],
            "mac": None,
            "rtt": None,
            "discovery_method": "UDP"
        },
        {
            "ip": HOSTS[0],
            "mac": None,
            "rtt": -5.0,
            "discovery_method": "ICMP"
        }
    ]

    with temporary_database() as path:

        with read_database(path) as connection:

            for invalid_host in invalid_hosts:

                try:
                    save_network_scan(
                        connection,
                        TIMESTAMP,
                        SUBNET,
                        20,
                        1.0,
                        [invalid_host]
                    )
                except sqlite3.IntegrityError:
                    connection.rollback()
                else:
                    connection.rollback()
                    raise AssertionError(
                        "Expected IntegrityError"
                    )

            assert count(connection, "network_scan_hosts") == 0
            assert count(connection, "network_scans") == 0
            assert count(connection, "hosts") == 0


# TEST REGISTRY

TESTS = [
    (adv01, "Remaining Hosts Filtering"),
    (adv02, "Selective ICMP Discovery"),
    (adv03, "Selective ARP Discovery"),
    (adv04, "Empty Target Selection"),
    (adv05, "Result Aggregation"),
    (adv06, "Complete Advanced Discovery"),
    (adv07, "Invalid Network Rejection"),
    (adv08, "Source IP Exclusion"),
    (adv09, "Default TCP Ports"),
    (adv10, "Custom TCP Ports"),
    (adv11, "Advanced Discovery Persistence"),
    (adv12, "Automatic Advanced Discovery"),
    (adv13, "Transaction Rollback"),
    (adv14, "Discovery Database Constraints")
]


# TEST RUNNER

if __name__ == "__main__":
    passed = 0

    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(f"Test ADV-{index:02d} {name} - PASSED")

        except Exception as error:
            print(
                f"Test ADV-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

    print(f"\nTests passed: {passed}/{len(TESTS)}")

    if passed != len(TESTS):
        raise SystemExit(1)
