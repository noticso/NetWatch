from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import socket
import time

from netwatch.dns import resolve_ip
from netwatch.discovery import enrich_discovered_hosts
from netwatch.database import (
    initialize_database,
    get_connection,
    upsert_host,
    save_network_scan,
    get_host_by_ip
)
from netwatch.persistence import (
    discover_and_save,
    discover_advanced_and_save
)
from api.schemas.discovery import (
    DiscoveredHostResponse,
    AdvancedDiscoveredHostResponse
)


SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

TIMESTAMP = "2026-12-14T12:00:00+00:00"
SUBNET = "192.168.1.0/24"


# ============================================================
# REVERSE DNS
# ============================================================

def rdns01():
    with patch(
        "netwatch.dns.socket.gethostbyaddr",
        return_value=(
            "desktop.local",
            [],
            ["192.168.1.10"]
        )
    ) as lookup:
        result = resolve_ip("192.168.1.10")

        assert result == "desktop.local"
        lookup.assert_called_once_with("192.168.1.10")


def rdns02():
    with patch(
        "netwatch.dns.socket.gethostbyaddr",
        side_effect=socket.herror("Host not found")
    ):
        assert resolve_ip("192.168.1.10") is None


def rdns03():
    with patch(
        "netwatch.dns.socket.gethostbyaddr",
        side_effect=socket.gaierror("Resolution failed")
    ):
        assert resolve_ip("192.168.1.10") is None


def rdns04():
    with patch(
        "netwatch.dns.socket.gethostbyaddr",
        return_value=(
            "192.168.1.10",
            [],
            ["192.168.1.10"]
        )
    ):
        assert resolve_ip("192.168.1.10") is None


def rdns05():
    with patch(
        "netwatch.dns.socket.gethostbyaddr",
        return_value=("", [], ["192.168.1.10"])
    ):
        assert resolve_ip("192.168.1.10") is None


# ============================================================
# DISCOVERY ENRICHMENT
# ============================================================

def rdns06():
    with patch("netwatch.discovery.resolve_ip") as resolver:
        assert enrich_discovered_hosts([]) == []

        resolver.assert_not_called()


def rdns07():
    hosts = [
        {"ip": "192.168.1.10", "rtt": 12.5}
    ]

    with patch(
        "netwatch.discovery.resolve_ip",
        return_value="desktop.local"
    ):
        result = enrich_discovered_hosts(hosts)

        assert result == [
            {
                "ip": "192.168.1.10",
                "rtt": 12.5,
                "hostname": "desktop.local",
                "vendor": None
            }
        ]



def rdns08():
    hosts = [
        {"ip": "192.168.1.10", "rtt": 12.5},
        {"ip": "192.168.1.20", "rtt": 20.0}
    ]

    names = {
        "192.168.1.10": "desktop.local",
        "192.168.1.20": None
    }

    with patch(
        "netwatch.discovery.resolve_ip",
        side_effect=lambda ip: names[ip]
    ):
        result = enrich_discovered_hosts(hosts)

        assert len(result) == 2
        assert result[0]["hostname"] == "desktop.local"
        assert result[1]["hostname"] is None
        assert result[1]["ip"] == "192.168.1.20"


def rdns09():
    hosts = [
        {"ip": "192.168.1.10", "rtt": 10.0},
        {"ip": "192.168.1.20", "rtt": 20.0},
        {"ip": "192.168.1.30", "rtt": 30.0}
    ]

    def fake_resolver(ip):
        if ip.endswith(".10"):
            time.sleep(0.05)
        elif ip.endswith(".20"):
            time.sleep(0.02)

        return f"host-{ip}"

    with patch(
        "netwatch.discovery.resolve_ip",
        side_effect=fake_resolver
    ):
        result = enrich_discovered_hosts(
            hosts,
            max_workers=3
        )

        assert [host["ip"] for host in result] == [
            host["ip"] for host in hosts
        ]

        for host in result:
            assert host["hostname"] == f"host-{host['ip']}"


def rdns10():
    hosts = [
        {
            "ip": "192.168.1.10",
            "rtt": None,
            "mac": "AA:BB:CC:DD:EE:FF",
            "discovery_method": "ARP"
        }
    ]

    original = [host.copy() for host in hosts]

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value="printer.local"
        ),
        patch(
            "netwatch.discovery.identify_vendor",
            return_value=None
        )
    ):
        result = enrich_discovered_hosts(hosts)

        assert hosts == original
        assert result is not hosts
        assert result[0] is not hosts[0]

        assert result[0] == {
            **original[0],
            "hostname": "printer.local",
            "vendor": None
        }


# ============================================================
# DATABASE PERSISTENCE
# ============================================================

def rdns11():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            save_network_scan(
                connection,
                TIMESTAMP,
                SUBNET,
                20,
                1.0,
                [
                    {
                        "ip": "192.168.1.10",
                        "rtt": 10.0,
                        "hostname": "desktop.local"
                    }
                ]
            )

            connection.commit()

            host = get_host_by_ip(
                connection,
                "192.168.1.10"
            )

            assert host["ip_address"] == "192.168.1.10"
            assert host["hostname"] == "desktop.local"

        finally:
            connection.close()


def rdns12():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            upsert_host(
                connection,
                "192.168.1.10",
                "existing.local"
            )

            save_network_scan(
                connection,
                TIMESTAMP,
                SUBNET,
                20,
                1.0,
                [
                    {
                        "ip": "192.168.1.10",
                        "rtt": 10.0,
                        "hostname": None
                    }
                ]
            )

            connection.commit()

            host = get_host_by_ip(
                connection,
                "192.168.1.10"
            )

            assert host["hostname"] == "existing.local"

        finally:
            connection.close()


def rdns13():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            upsert_host(
                connection,
                "192.168.1.10",
                "old.local"
            )

            save_network_scan(
                connection,
                TIMESTAMP,
                SUBNET,
                20,
                1.0,
                [
                    {
                        "ip": "192.168.1.10",
                        "rtt": 10.0,
                        "hostname": "new.local"
                    }
                ]
            )

            connection.commit()

            host = get_host_by_ip(
                connection,
                "192.168.1.10"
            )

            assert host["hostname"] == "new.local"

        finally:
            connection.close()


def rdns14():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        connection = get_connection(db_path)

        try:
            save_network_scan(
                connection,
                TIMESTAMP,
                SUBNET,
                20,
                1.0,
                [
                    {
                        "ip": "192.168.1.10",
                        "rtt": 10.0
                    }
                ]
            )

            connection.commit()

            host = get_host_by_ip(
                connection,
                "192.168.1.10"
            )

            assert host["hostname"] is None

        finally:
            connection.close()


# ============================================================
# STANDARD DISCOVERY INTEGRATION
# ============================================================

def rdns15():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        discovered = [
            {"ip": "192.168.1.10", "rtt": 10.0},
            {"ip": "192.168.1.20", "rtt": 20.0}
        ]

        names = {
            "192.168.1.10": "desktop.local",
            "192.168.1.20": None
        }

        with (
            patch(
                "netwatch.persistence.discover_hosts",
                return_value=discovered
            ),
            patch(
                "netwatch.discovery.resolve_ip",
                side_effect=lambda ip: names[ip]
            ) as resolver
        ):
            result = discover_and_save(
                db_path,
                SUBNET
            )

            assert resolver.call_count == 2
            assert len(result) == 2
            assert result[0]["hostname"] == "desktop.local"
            assert result[1]["hostname"] is None

        connection = get_connection(db_path)

        try:
            first = get_host_by_ip(
                connection,
                "192.168.1.10"
            )

            second = get_host_by_ip(
                connection,
                "192.168.1.20"
            )

            assert first["hostname"] == "desktop.local"
            assert second["hostname"] is None

        finally:
            connection.close()


# ============================================================
# ADVANCED DISCOVERY INTEGRATION
# ============================================================

def rdns16():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        discovered = [
            {
                "ip": "192.168.1.10",
                "rtt": 12.0,
                "mac": None,
                "discovery_method": "ICMP"
            },
            {
                "ip": "192.168.1.20",
                "rtt": None,
                "mac": "AA:BB:CC:DD:EE:FF",
                "discovery_method": "ARP"
            },
            {
                "ip": "192.168.1.30",
                "rtt": None,
                "mac": None,
                "discovery_method": "TCP"
            }
        ]

        names = {
            "192.168.1.10": "desktop.local",
            "192.168.1.20": "printer.local",
            "192.168.1.30": None
        }

        with (
            patch(
                "netwatch.persistence.validate_local_network",
                return_value=True
            ),
            patch(
                "netwatch.persistence.validate_arp_subnet",
                return_value=True
            ),
            patch(
                "netwatch.persistence.discover_advanced",
                return_value=discovered
            ),
            patch(
                "netwatch.discovery.resolve_ip",
                side_effect=lambda ip: names[ip]
            ) as resolver,
            patch(
                "netwatch.discovery.identify_vendor",
                return_value=None
            )
        ):
            result = discover_advanced_and_save(
                db_path,
                SUBNET,
                SUBNET,
                "192.168.1.100"
            )

            assert resolver.call_count == 3
            assert len(result) == 3

            for original, enriched in zip(discovered, result):
                assert enriched == {
                    **original,
                    "hostname": names[original["ip"]],
                    "vendor": None
                }

        connection = get_connection(db_path)

        try:
            for ip, hostname in names.items():
                host = get_host_by_ip(connection, ip)

                assert host["hostname"] == hostname

        finally:
            connection.close()

# ============================================================
# PYDANTIC RESPONSE MODELS
# ============================================================

def rdns17():
    response = DiscoveredHostResponse(
        ip="192.168.1.10",
        rtt=12.0,
        hostname="desktop.local"
    )

    assert response.model_dump() == {
        "ip": "192.168.1.10",
        "rtt": 12.0,
        "hostname": "desktop.local"
    }

    legacy_response = DiscoveredHostResponse(
        ip="192.168.1.10",
        rtt=12.0
    )

    assert legacy_response.hostname is None


def rdns18():
    response = AdvancedDiscoveredHostResponse(
        ip="192.168.1.20",
        mac="AA:BB:CC:DD:EE:FF",
        rtt=None,
        hostname="printer.local",
        discovery_method="ARP"
    )

    assert response.model_dump() == {
        "ip": "192.168.1.20",
        "mac": "AA:BB:CC:DD:EE:FF",
        "rtt": None,
        "hostname": "printer.local",
        "vendor": None,
        "discovery_method": "ARP"
    }

    legacy_response = AdvancedDiscoveredHostResponse(
        ip="192.168.1.20",
        mac="AA:BB:CC:DD:EE:FF",
        rtt=None,
        discovery_method="ARP"
    )

    assert legacy_response.hostname is None
    assert legacy_response.vendor is None

# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (rdns01, "Successful Reverse DNS"),
    (rdns02, "DNS Host Not Found"),
    (rdns03, "DNS Resolution Error"),
    (rdns04, "IP Address Rejection"),
    (rdns05, "Empty Hostname Rejection"),
    (rdns06, "Empty Discovery Results"),
    (rdns07, "Single Host Enrichment"),
    (rdns08, "Unresolved Host Preservation"),
    (rdns09, "Original Result Ordering"),
    (rdns10, "Metadata Preservation and Immutability"),
    (rdns11, "Hostname Persistence"),
    (rdns12, "Existing Hostname Preservation"),
    (rdns13, "Existing Hostname Update"),
    (rdns14, "Legacy Discovery Compatibility"),
    (rdns15, "Standard Discovery Integration"),
    (rdns16, "Advanced Discovery Integration"),
    (rdns17, "Standard Discovery Response Model"),
    (rdns18, "Advanced Discovery Response Model")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — REVERSE DNS TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test RDNS-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test RDNS-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} REVERSE DNS TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()