from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from netwatch.discovery import enrich_discovered_hosts
from netwatch.database import initialize_database
from api.schemas.discovery import (
    DiscoveredHostResponse,
    AdvancedDiscoveredHostResponse
)
from api.app import app


SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

VENDORS = {
    "001B63": "Apple, Inc.",
    "000C29": "VMware, Inc."
}

HOST = {
    "ip": "192.168.1.10",
    "mac": "00:1B:63:84:45:E6",
    "rtt": None,
    "discovery_method": "ARP"
}


# ============================================================
# DISCOVERY ENRICHMENT
# ============================================================

def vendor01():
    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value="desktop.local"
        ),
        patch(
            "netwatch.oui.load_oui_database",
            return_value=VENDORS
        )
    ):
        result = enrich_discovered_hosts([HOST])

        assert result == [
            {
                **HOST,
                "hostname": "desktop.local",
                "vendor": "Apple, Inc."
            }
        ]


def vendor02():
    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value=None
        ),
        patch(
            "netwatch.oui.load_oui_database",
            return_value=VENDORS
        )
    ):
        result = enrich_discovered_hosts([HOST])

        assert result[0]["hostname"] is None
        assert result[0]["vendor"] == "Apple, Inc."


def vendor03():
    host = {
        **HOST,
        "mac": "00:FF:EE:12:34:56"
    }

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value="unknown.local"
        ),
        patch(
            "netwatch.oui.load_oui_database",
            return_value=VENDORS
        )
    ):
        result = enrich_discovered_hosts([host])

        assert result[0]["vendor"] is None
        assert result[0]["hostname"] == "unknown.local"


def vendor04():
    host = {
        **HOST,
        "mac": None
    }

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value=None
        ),
        patch(
            "netwatch.oui.load_oui_database"
        ) as database
    ):
        result = enrich_discovered_hosts([host])

        assert result[0]["vendor"] is None
        database.assert_not_called()


def vendor05():
    host = {
        "ip": "192.168.1.20",
        "rtt": 12.5
    }

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value="desktop.local"
        ),
        patch(
            "netwatch.oui.load_oui_database"
        ) as database
    ):
        result = enrich_discovered_hosts([host])

        assert result == [
            {
                **host,
                "hostname": "desktop.local",
                "vendor": None
            }
        ]

        database.assert_not_called()


def vendor06():
    host = {
        **HOST,
        "mac": "02:1B:63:84:45:E6"
    }

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value=None
        ),
        patch(
            "netwatch.oui.load_oui_database"
        ) as database
    ):
        result = enrich_discovered_hosts([host])

        assert result[0]["vendor"] is None
        database.assert_not_called()


def vendor07():
    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value="desktop.local"
        ),
        patch(
            "netwatch.oui.load_oui_database",
            return_value={}
        )
    ):
        result = enrich_discovered_hosts([HOST])

        assert result[0]["vendor"] is None
        assert result[0]["hostname"] == "desktop.local"


def vendor08():
    hosts = [
        HOST.copy(),
        {
            **HOST,
            "ip": "192.168.1.20",
            "mac": "00:0C:29:12:34:56"
        },
        {
            **HOST,
            "ip": "192.168.1.30",
            "mac": None
        }
    ]

    original = [host.copy() for host in hosts]

    with (
        patch(
            "netwatch.discovery.resolve_ip",
            return_value=None
        ),
        patch(
            "netwatch.oui.load_oui_database",
            return_value=VENDORS
        )
    ):
        result = enrich_discovered_hosts(hosts)

        assert len(result) == 3

        assert [host["vendor"] for host in result] == [
            "Apple, Inc.",
            "VMware, Inc.",
            None
        ]

        assert [host["ip"] for host in result] == [
            host["ip"] for host in original
        ]

        assert hosts == original

        for source, enriched in zip(hosts, result):
            assert source is not enriched


def vendor09():
    with (
        patch(
            "netwatch.discovery.resolve_ip"
        ) as resolver,
        patch(
            "netwatch.discovery.identify_vendor"
        ) as vendor
    ):
        assert enrich_discovered_hosts([]) == []

        resolver.assert_not_called()
        vendor.assert_not_called()


# ============================================================
# PYDANTIC RESPONSE MODELS
# ============================================================

def vendor10():
    response = AdvancedDiscoveredHostResponse(
        **HOST,
        hostname="desktop.local",
        vendor="Apple, Inc."
    )

    assert response.model_dump() == {
        **HOST,
        "hostname": "desktop.local",
        "vendor": "Apple, Inc."
    }


def vendor11():
    response = AdvancedDiscoveredHostResponse(
        **HOST
    )

    assert response.vendor is None
    assert response.hostname is None


def vendor12():
    response = DiscoveredHostResponse(
        ip="192.168.1.10",
        rtt=12.5,
        hostname="desktop.local",
        vendor=None
    )

    assert "vendor" not in response.model_dump()


# ============================================================
# HTTP API INTEGRATION
# ============================================================

def vendor13():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        discovered = {
            **HOST,
            "hostname": "desktop.local",
            "vendor": "Apple, Inc."
        }

        with (
            patch(
                "api.app.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.discover_advanced_local_and_save",
                return_value=[discovered]
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/discovery/local/advanced",
                    json={}
                )

                assert response.status_code == 200
                assert response.json() == [discovered]


def vendor14():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        discovered = {
            **HOST,
            "hostname": None,
            "vendor": None
        }

        with (
            patch(
                "api.app.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.discover_advanced_local_and_save",
                return_value=[discovered]
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/discovery/local/advanced",
                    json={}
                )

                assert response.status_code == 200
                assert response.json() == [discovered]


def vendor15():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")
        initialize_database(db_path, SCHEMA)

        discovered = {
            "ip": "192.168.1.10",
            "rtt": 12.5,
            "hostname": "desktop.local",
            "vendor": None
        }

        with (
            patch(
                "api.app.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.get_db_path",
                return_value=db_path
            ),
            patch(
                "api.routers.discovery.discover_local_and_save",
                return_value=[discovered]
            )
        ):
            with TestClient(app) as client:
                response = client.post(
                    "/discovery/local",
                    json={}
                )

                assert response.status_code == 200

                assert response.json() == [
                    {
                        "ip": "192.168.1.10",
                        "rtt": 12.5,
                        "hostname": "desktop.local"
                    }
                ]


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (vendor01, "Known Vendor Enrichment"),
    (vendor02, "Vendor Without Hostname"),
    (vendor03, "Hostname Without Known Vendor"),
    (vendor04, "Missing MAC Address"),
    (vendor05, "Standard Discovery Compatibility"),
    (vendor06, "Locally Administered MAC"),
    (vendor07, "Unavailable OUI Database"),
    (vendor08, "Multiple Hosts and Immutability"),
    (vendor09, "Empty Discovery Results"),
    (vendor10, "Advanced Response Vendor"),
    (vendor11, "Nullable Vendor Field"),
    (vendor12, "Standard Response Field Filtering"),
    (vendor13, "Advanced Discovery HTTP Contract"),
    (vendor14, "Nullable Vendor HTTP Response"),
    (vendor15, "Standard Discovery HTTP Contract")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — VENDOR INTEGRATION TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test VENDOR-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test VENDOR-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} VENDOR INTEGRATION TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()