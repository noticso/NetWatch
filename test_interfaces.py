import socket
from types import SimpleNamespace
from unittest.mock import patch

from netwatch.interfaces import (
    get_active_interfaces,
    get_local_networks,
    get_primary_ip,
    get_primary_network
)

from netwatch.discovery import discover_local_network
from netwatch.persistence import discover_local_and_save


# ============================================================
# CONSTANTS
# ============================================================

MODULE = "netwatch.interfaces"
IP = "192.168.1.130"
NETMASK = "255.255.255.192"
SUBNET = "192.168.1.128/26"

INTERFACE = {
    "name": "Ethernet",
    "ip_address": IP,
    "netmask": NETMASK
}

NETWORK = {
    **INTERFACE,
    "subnet": SUBNET
}

HOSTS = [
    {"ip": "192.168.1.129", "rtt": 10.5},
    {"ip": "192.168.1.131", "rtt": 15.0}
]


# ============================================================
# HELPERS
# ============================================================

def nic_stats(isup=True):
    return SimpleNamespace(isup=isup)


def nic_address(address, netmask=NETMASK, family=socket.AF_INET):
    return SimpleNamespace(
        family=family,
        address=address,
        netmask=netmask
    )


def expect_error(function, error_type, message, *args):
    try:
        function(*args)
    except error_type as error:
        assert str(error) == message, \
            "Unexpected exception message"
    else:
        raise AssertionError("Expected exception was not raised")


# ============================================================
# NET-01 — Active Interface Filtering
# ============================================================

def net01():
    stats = {
        "Ethernet": nic_stats(),
        "Wi-Fi": nic_stats(False),
        "Loopback": nic_stats(),
        "LinkLocal": nic_stats(),
        "Unspecified": nic_stats()
    }

    addresses = {
        "Ethernet": [
            nic_address(IP),
            nic_address("fe80::1", family=socket.AF_INET6),
            nic_address("192.168.1.140", netmask=None)
        ],
        "Wi-Fi": [nic_address("192.168.0.10")],
        "Loopback": [nic_address("127.0.0.1")],
        "LinkLocal": [nic_address("169.254.1.10")],
        "Unspecified": [nic_address("0.0.0.0")]
    }

    with patch(f"{MODULE}.psutil.net_if_stats", return_value=stats), \
         patch(f"{MODULE}.psutil.net_if_addrs", return_value=addresses):

        assert get_active_interfaces() == [INTERFACE], \
            "Only eligible IPv4 interfaces must be returned"


# ============================================================
# NET-02 — Missing Interface Addresses
# ============================================================

def net02():
    with patch(
        f"{MODULE}.psutil.net_if_stats",
        return_value={"Ethernet": nic_stats()}
    ), patch(
        f"{MODULE}.psutil.net_if_addrs",
        return_value={}
    ):
        assert get_active_interfaces() == [], \
            "Interfaces without addresses must be ignored"


# ============================================================
# NET-03 — No Eligible Interfaces
# ============================================================

def net03():
    cases = [
        ({}, {}),
        (
            {"Ethernet": nic_stats(False)},
            {"Ethernet": [nic_address(IP)]}
        ),
        (
            {"Loopback": nic_stats()},
            {"Loopback": [nic_address("127.0.0.1")]}
        )
    ]

    for stats, addresses in cases:
        with patch(f"{MODULE}.psutil.net_if_stats", return_value=stats), \
             patch(f"{MODULE}.psutil.net_if_addrs", return_value=addresses):

            assert get_active_interfaces() == [], \
                "No eligible interfaces must return an empty list"


# ============================================================
# NET-04 — Automatic Subnet Calculation
# ============================================================

def net04():
    cases = [
        ("192.168.1.130", "255.255.255.192", "192.168.1.128/26"),
        ("192.168.1.15", "255.255.255.0", "192.168.1.0/24"),
        ("10.0.15.20", "255.255.0.0", "10.0.0.0/16"),
        ("172.16.5.10", "255.255.255.128", "172.16.5.0/25")
    ]

    for ip, netmask, subnet in cases:
        interface = {
            "name": "Ethernet",
            "ip_address": ip,
            "netmask": netmask
        }

        with patch(
            f"{MODULE}.get_active_interfaces",
            return_value=[interface]
        ):
            assert get_local_networks() == [
                {**interface, "subnet": subnet}
            ], "Incorrect automatic subnet calculation"

    with patch(f"{MODULE}.get_active_interfaces", return_value=[]):
        assert get_local_networks() == [], \
            "No active interfaces must return an empty network list"


# ============================================================
# NET-05 — Primary IP Detection
# ============================================================

def net05():
    with patch(f"{MODULE}.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value
        sock.getsockname.return_value = (IP, 54321)

        assert get_primary_ip() == IP, \
            "Incorrect primary IP address"

        socket_mock.assert_called_once_with(
            socket.AF_INET,
            socket.SOCK_DGRAM
        )

        sock.connect.assert_called_once_with(("8.8.8.8", 80))
        sock.getsockname.assert_called_once_with()

        socket_mock.return_value.__exit__.assert_called_once()


# ============================================================
# NET-06 — Primary IP Detection Failure
# ============================================================

def net06():
    with patch(
        f"{MODULE}.socket.socket",
        side_effect=OSError("Socket creation failed")
    ):
        assert get_primary_ip() is None, \
            "Socket creation failure must return None"

    with patch(f"{MODULE}.socket.socket") as socket_mock:
        sock = socket_mock.return_value.__enter__.return_value
        sock.connect.side_effect = OSError("Network unreachable")

        assert get_primary_ip() is None, \
            "Routing failure must return None"

        sock.getsockname.assert_not_called()
        socket_mock.return_value.__exit__.assert_called_once()


# ============================================================
# NET-07 — Primary Network Selection
# ============================================================

def net07():
    other_network = {
        "name": "Wi-Fi",
        "ip_address": "192.168.0.15",
        "netmask": "255.255.255.0",
        "subnet": "192.168.0.0/24"
    }

    with patch(f"{MODULE}.get_primary_ip", return_value=IP), \
         patch(
             f"{MODULE}.get_local_networks",
             return_value=[other_network, NETWORK]
         ):

        assert get_primary_network() == NETWORK, \
            "Primary network must match the selected IP address"


# ============================================================
# NET-08 — Primary Network Not Found
# ============================================================

def net08():
    with patch(f"{MODULE}.get_primary_ip", return_value=None), \
         patch(f"{MODULE}.get_local_networks") as networks:

        assert get_primary_network() is None, \
            "Missing primary IP must return None"

        networks.assert_not_called()

    with patch(f"{MODULE}.get_primary_ip", return_value="10.0.0.1"), \
         patch(f"{MODULE}.get_local_networks", return_value=[NETWORK]):

        assert get_primary_network() is None, \
            "Unmatched primary IP must return None"

    with patch(f"{MODULE}.get_primary_ip", return_value=IP), \
         patch(f"{MODULE}.get_local_networks", return_value=[]):

        assert get_primary_network() is None, \
            "Missing local networks must return None"


# ============================================================
# NET-09 — Automatic Network Discovery
# ============================================================

def net09():
    module = "netwatch.discovery"

    with patch(f"{module}.get_primary_network", return_value=NETWORK), \
         patch(f"{module}.discover_hosts", return_value=HOSTS) as discover:

        assert discover_local_network(0.5, 50) == HOSTS, \
            "Automatic discovery must return discovered hosts"

        discover.assert_called_once_with(SUBNET, 0.5, 50)

    with patch(f"{module}.get_primary_network", return_value=NETWORK), \
         patch(f"{module}.discover_hosts", return_value=[]):

        assert discover_local_network() == [], \
            "Valid empty scan must return an empty list"

    with patch(f"{module}.get_primary_network", return_value=None), \
         patch(f"{module}.discover_hosts") as discover:

        expect_error(
            discover_local_network,
            RuntimeError,
            "Unable to detect primary network"
        )

        discover.assert_not_called()

    unsupported = {**NETWORK, "subnet": "10.0.0.0/8"}

    with patch(f"{module}.get_primary_network", return_value=unsupported), \
         patch(f"{module}.discover_hosts") as discover:

        expect_error(
            discover_local_network,
            RuntimeError,
            "Invalid or unsupported subnet"
        )

        discover.assert_not_called()


# ============================================================
# NET-10 — Automatic Discovery & Persistence
# ============================================================

def net10():
    module = "netwatch.persistence"
    db_path = "test.db"

    with patch(f"{module}.get_primary_network", return_value=NETWORK), \
         patch(f"{module}.discover_and_save", return_value=HOSTS) as save:

        result = discover_local_and_save(db_path, 0.5, 50)

        assert result == HOSTS, \
            "Automatic persistence must return discovered hosts"

        save.assert_called_once_with(
            db_path, SUBNET, 0.5, 50
        )

    with patch(f"{module}.get_primary_network", return_value=None), \
         patch(f"{module}.discover_and_save") as save:

        expect_error(
            discover_local_and_save,
            RuntimeError,
            "Unable to detect primary network",
            db_path
        )

        save.assert_not_called()

    with patch(f"{module}.get_primary_network", return_value=NETWORK), \
         patch(
             f"{module}.discover_and_save",
             side_effect=ValueError("Invalid or unsupported subnet")
         ):

        expect_error(
            discover_local_and_save,
            ValueError,
            "Invalid or unsupported subnet",
            db_path
        )


# ============================================================
# TEST RUNNER
# ============================================================

TESTS = [
    (net01, "Active Interface Filtering"),
    (net02, "Missing Interface Addresses"),
    (net03, "No Eligible Interfaces"),
    (net04, "Automatic Subnet Calculation"),
    (net05, "Primary IP Detection"),
    (net06, "Primary IP Detection Failure"),
    (net07, "Primary Network Selection"),
    (net08, "Primary Network Not Found"),
    (net09, "Automatic Network Discovery"),
    (net10, "Automatic Discovery & Persistence")
]


if __name__ == "__main__":
    for index, (test, name) in enumerate(TESTS, start=1):
        test()
        print(f"Test NET-{index:02d} {name} - PASSED")

    print(f"\nAll {len(TESTS)} network interface tests passed.")