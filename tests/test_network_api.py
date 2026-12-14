from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import app
from netwatch.database import initialize_database


# ============================================================
# CONSTANTS
# ============================================================

MODULE = "api.routers.network"

SCHEMA = str(
    Path(__file__).resolve().parent.parent / "data" / "schema.sql"
)

NETWORK = {
    "name": "Ethernet",
    "ip_address": "192.168.1.130",
    "netmask": "255.255.255.192",
    "subnet": "192.168.1.128/26",
    "mac_address": "AA:BB:CC:DD:EE:FF",
    "speed": 1000,
    "mtu": 1500
}

SECOND_NETWORK = {
    "name": "Wi-Fi",
    "ip_address": "192.168.0.10",
    "netmask": "255.255.255.0",
    "subnet": "192.168.0.0/24",
    "mac_address": "11:22:33:44:55:66",
    "speed": 300,
    "mtu": 1500
}


# ============================================================
# HELPERS
# ============================================================

@contextmanager
def api_client():
    with TemporaryDirectory() as directory:
        db_path = str(Path(directory) / "test.db")

        initialize_database(db_path, SCHEMA)

        with patch(
            "api.app.get_db_path",
            return_value=db_path
        ):
            with TestClient(app) as client:
                yield client


# ============================================================
# NETWORK INTERFACES ENDPOINT
# ============================================================

def netapi01():
    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[NETWORK]
        ) as get_networks:
            response = client.get("/network/interfaces")

            assert response.status_code == 200
            assert response.json() == [NETWORK]

            get_networks.assert_called_once_with()


def netapi02():
    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[NETWORK, SECOND_NETWORK]
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200

            assert response.json() == [
                NETWORK,
                SECOND_NETWORK
            ]


def netapi03():
    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[]
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200
            assert response.json() == []


def netapi04():
    network = {
        **NETWORK,
        "mac_address": None
    }

    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[network]
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200
            assert response.json() == [network]


def netapi05():
    network = {
        **NETWORK,
        "speed": 0
    }

    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[network]
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200
            assert response.json()[0]["speed"] == 0


# ============================================================
# PRIMARY NETWORK ENDPOINT
# ============================================================

def netapi06():
    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_primary_network",
            return_value=NETWORK
        ) as get_primary:
            response = client.get("/network/primary")

            assert response.status_code == 200
            assert response.json() == NETWORK

            get_primary.assert_called_once_with()


def netapi07():
    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_primary_network",
            return_value=None
        ):
            response = client.get("/network/primary")

            assert response.status_code == 404

            assert response.json() == {
                "detail": "Primary network not found"
            }


def netapi08():
    network = {
        **NETWORK,
        "mac_address": None,
        "speed": 0
    }

    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_primary_network",
            return_value=network
        ):
            response = client.get("/network/primary")

            assert response.status_code == 200
            assert response.json() == network


# ============================================================
# RESPONSE MODEL TESTS
# ============================================================

def netapi09():
    expected_fields = {
        "name",
        "ip_address",
        "netmask",
        "subnet",
        "mac_address",
        "speed",
        "mtu"
    }

    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_local_networks",
            return_value=[NETWORK]
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200
            assert set(response.json()[0]) == expected_fields


def netapi10():
    network = {
        **NETWORK,
        "internal_property": "not exposed"
    }

    with api_client() as client:
        with patch(
            f"{MODULE}.core_get_primary_network",
            return_value=network
        ):
            response = client.get("/network/primary")

            assert response.status_code == 200
            assert response.json() == NETWORK

            assert "internal_property" not in response.json()


# ============================================================
# ROUTER AND OPENAPI INTEGRATION
# ============================================================

def netapi11():
    with api_client() as client:
        response = client.get("/openapi.json")

        assert response.status_code == 200

        schema = response.json()
        paths = schema["paths"]

        assert "/network/interfaces" in paths
        assert "/network/primary" in paths

        assert "get" in paths["/network/interfaces"]
        assert "get" in paths["/network/primary"]

        assert "Network" in paths[
            "/network/interfaces"
        ]["get"]["tags"]

        assert "Network" in paths[
            "/network/primary"
        ]["get"]["tags"]


def netapi12():
    with api_client() as client:
        response = client.get("/openapi.json")

        assert response.status_code == 200

        schema = response.json()

        tags = [
            tag["name"]
            for tag in schema.get("tags", [])
        ]

        assert "Network" in tags

        assert "NetworkInterfaceResponse" in (
            schema["components"]["schemas"]
        )


def netapi13():
    with api_client() as client:
        response = client.get("/openapi.json")

        assert response.status_code == 200

        paths = response.json()["paths"]

        interfaces_schema = paths[
            "/network/interfaces"
        ]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]

        primary_schema = paths[
            "/network/primary"
        ]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]

        assert interfaces_schema["type"] == "array"

        assert interfaces_schema["items"]["$ref"] == (
            "#/components/schemas/NetworkInterfaceResponse"
        )

        assert primary_schema["$ref"] == (
            "#/components/schemas/NetworkInterfaceResponse"
        )


# ============================================================
# ENDPOINT ISOLATION
# ============================================================

def netapi14():
    with api_client() as client:
        with (
            patch(
                f"{MODULE}.core_get_local_networks",
                return_value=[NETWORK]
            ),
            patch(
                f"{MODULE}.core_get_primary_network"
            ) as get_primary
        ):
            response = client.get("/network/interfaces")

            assert response.status_code == 200

            get_primary.assert_not_called()


def netapi15():
    with api_client() as client:
        with (
            patch(
                f"{MODULE}.core_get_primary_network",
                return_value=NETWORK
            ),
            patch(
                f"{MODULE}.core_get_local_networks"
            ) as get_networks
        ):
            response = client.get("/network/primary")

            assert response.status_code == 200

            get_networks.assert_not_called()


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (netapi01, "Single Network Interface"),
    (netapi02, "Multiple Network Interfaces"),
    (netapi03, "Empty Network Interfaces"),
    (netapi04, "Nullable MAC Address"),
    (netapi05, "Unknown Link Speed"),
    (netapi06, "Primary Network Retrieval"),
    (netapi07, "Primary Network Not Found"),
    (netapi08, "Primary Network Optional Metadata"),
    (netapi09, "Response Model Fields"),
    (netapi10, "Internal Property Filtering"),
    (netapi11, "Router Registration"),
    (netapi12, "OpenAPI Metadata"),
    (netapi13, "OpenAPI Response Schemas"),
    (netapi14, "Interfaces Endpoint Isolation"),
    (netapi15, "Primary Endpoint Isolation")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — NETWORK INFORMATION API TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test NETAPI-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test NETAPI-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} NETWORK API TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()