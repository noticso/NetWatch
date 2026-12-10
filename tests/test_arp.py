
from types import SimpleNamespace
from unittest.mock import patch
from scapy.all import Ether, ARP

from netwatch.arp import (
    build_arp_request,
    validate_arp_response,
    get_scapy_interface,
    get_interface_mac,
    discover_arp_host,
    build_arp_scan_request,
    validate_arp_subnet,
    discover_arp_subnet,
    validate_local_network
)


# CONSTANTS

MODULE = "netwatch.arp"

SOURCE_IP = "192.168.1.49"
SOURCE_MAC = "d8:43:ae:10:6c:3d"

TARGET_IP = "192.168.1.1"
TARGET_MAC = "c0:b1:01:03:51:2e"

SUBNET = "192.168.1.0/24"
INTERFACE = "test_interface"

NETWORK = {
    "name": "Ethernet",
    "ip_address": SOURCE_IP,
    "netmask": "255.255.255.0",
    "subnet": SUBNET
}


# HELPER FUNCTIONS

def arp_reply(ip=TARGET_IP, mac=TARGET_MAC):
    return Ether(src=mac, dst=SOURCE_MAC) / ARP(
        op=2,
        psrc=ip,
        hwsrc=mac,
        pdst=SOURCE_IP,
        hwdst=SOURCE_MAC
    )


def mock_interface(ips, name=INTERFACE):
    return SimpleNamespace(
        ips=ips,
        network_name=name
    )


def simulate_subnet_discovery(responses):
    with (
        patch(
            f"{MODULE}.get_local_networks",
            return_value=[NETWORK]
        ),
        patch(
            f"{MODULE}.get_scapy_interface",
            return_value=INTERFACE
        ),
        patch(
            f"{MODULE}.get_interface_mac",
            return_value=SOURCE_MAC
        ),
        patch(
            f"{MODULE}.srp",
            return_value=(responses, [])
        ) as send
    ):
        result = discover_arp_subnet(
            SUBNET,
            SUBNET,
            SOURCE_IP
        )

        send.assert_called_once()

        assert send.call_args.kwargs["iface"] == INTERFACE
        assert send.call_args.kwargs["verbose"] is False
        assert send.call_args.kwargs["timeout"] == 1.0

        return result


# TESTS

def arp01():
    packet = build_arp_request(TARGET_IP)

    assert packet.haslayer(Ether)
    assert packet.haslayer(ARP)
    assert packet[Ether].dst == "ff:ff:ff:ff:ff:ff"
    assert packet[ARP].op == 1
    assert packet[ARP].pdst == TARGET_IP


def arp02():
    packet = build_arp_request(
        TARGET_IP,
        SOURCE_IP,
        SOURCE_MAC
    )

    assert packet[Ether].src == SOURCE_MAC
    assert packet[ARP].hwsrc == SOURCE_MAC
    assert packet[ARP].psrc == SOURCE_IP
    assert packet[ARP].pdst == TARGET_IP


def arp03():
    response = arp_reply()

    assert validate_arp_response(response, TARGET_IP)


def arp04():
    # Missing ARP layer
    assert not validate_arp_response(
        Ether(),
        TARGET_IP
    )

    # Incorrect opcode
    request = Ether() / ARP(
        op=1,
        psrc=TARGET_IP
    )

    assert not validate_arp_response(
        request,
        TARGET_IP
    )

    # Incorrect source IP
    response = arp_reply("192.168.1.100")

    assert not validate_arp_response(
        response,
        TARGET_IP
    )


def arp05():
    interfaces = {
        1: mock_interface({4: [SOURCE_IP]}),
        2: mock_interface(
            {4: ["192.168.2.10"]},
            "other_interface"
        ),
        3: mock_interface({}, "no_ipv4")
    }

    with patch(
        f"{MODULE}.conf.ifaces",
        interfaces
    ):
        assert get_scapy_interface(
            SOURCE_IP
        ) == INTERFACE

        assert get_scapy_interface(
            "10.0.0.1"
        ) is None


def arp06():
    interfaces = {
        1: mock_interface(
            {4: [SOURCE_IP]},
            "interface_1"
        ),
        2: mock_interface(
            {4: [SOURCE_IP]},
            "interface_2"
        )
    }

    with patch(
        f"{MODULE}.conf.ifaces",
        interfaces
    ):
        assert get_scapy_interface(
            SOURCE_IP
        ) is None


def arp07():
    with patch(
        f"{MODULE}.get_if_hwaddr",
        return_value=SOURCE_MAC
    ) as get_mac:

        assert get_interface_mac(
            INTERFACE
        ) == SOURCE_MAC

        get_mac.assert_called_once_with(INTERFACE)

    with patch(
        f"{MODULE}.get_if_hwaddr",
        side_effect=ValueError
    ):
        assert get_interface_mac(
            INTERFACE
        ) is None


def arp08():
    request = build_arp_request(
        TARGET_IP,
        SOURCE_IP,
        SOURCE_MAC
    )

    response = arp_reply()

    with (
        patch(
            f"{MODULE}.get_interface_mac",
            return_value=SOURCE_MAC
        ),
        patch(
            f"{MODULE}.srp",
            return_value=([(request, response)], [])
        ) as send
    ):
        result = discover_arp_host(
            TARGET_IP,
            interface=INTERFACE,
            source_ip=SOURCE_IP
        )

        assert result == {
            "ip": TARGET_IP,
            "mac": TARGET_MAC
        }

        send.assert_called_once()

        packet = send.call_args.args[0]

        assert packet[Ether].src == SOURCE_MAC
        assert packet[ARP].psrc == SOURCE_IP
        assert packet[ARP].hwsrc == SOURCE_MAC

        assert send.call_args.kwargs["iface"] == INTERFACE
        assert send.call_args.kwargs["verbose"] is False


def arp09():
    # No response
    with patch(
        f"{MODULE}.srp",
        return_value=([], [])
    ):
        assert discover_arp_host(TARGET_IP) is None

    # Invalid response
    request = build_arp_request(TARGET_IP)
    response = arp_reply("192.168.1.100")

    with patch(
        f"{MODULE}.srp",
        return_value=([(request, response)], [])
    ):
        assert discover_arp_host(TARGET_IP) is None

    # Interface MAC unavailable
    with (
        patch(
            f"{MODULE}.get_interface_mac",
            return_value=None
        ),
        patch(f"{MODULE}.srp") as send
    ):
        assert discover_arp_host(
            TARGET_IP,
            interface=INTERFACE
        ) is None

        send.assert_not_called()


def arp10():
    assert validate_arp_subnet(
        SUBNET,
        SUBNET
    )

    assert validate_arp_subnet(
        "192.168.1.0/25",
        SUBNET
    )

    assert not validate_arp_subnet(
        "192.168.2.0/24",
        SUBNET
    )

    assert not validate_arp_subnet(
        "invalid",
        SUBNET
    )

    assert not validate_arp_subnet(
        SUBNET,
        "invalid"
    )

    assert not validate_arp_subnet(
        "2001:db8::/64",
        "2001:db8::/64"
    )

    assert not validate_arp_subnet(
        "192.168.1.15/24",
        SUBNET
    )


def arp11():
    # Exactly 4096 addresses
    assert validate_arp_subnet(
        "192.168.0.0/20",
        "192.168.0.0/16"
    )

    # More than 4096 addresses
    assert not validate_arp_subnet(
        "192.168.0.0/19",
        "192.168.0.0/16"
    )


def arp12():
    packet = build_arp_scan_request(
        "192.168.1.0/29",
        "192.168.1.2",
        SOURCE_MAC
    )

    assert packet is not None

    targets = [
        request[ARP].pdst
        for request in packet
    ]

    assert len(targets) == 5

    assert set(targets) == {
        "192.168.1.1",
        "192.168.1.3",
        "192.168.1.4",
        "192.168.1.5",
        "192.168.1.6"
    }


def arp13():
    # No targets available
    with patch(
        f"{MODULE}.get_subnet_hosts",
        return_value=[]
    ):
        assert build_arp_scan_request(
            SUBNET,
            SOURCE_IP
        ) is None

    # Source IP is the only target
    with patch(
        f"{MODULE}.get_subnet_hosts",
        return_value=[SOURCE_IP]
    ):
        assert build_arp_scan_request(
            SUBNET,
            SOURCE_IP
        ) is None

    # No packets must be sent
    with (
        patch(
            f"{MODULE}.get_local_networks",
            return_value=[NETWORK]
        ),
        patch(
            f"{MODULE}.get_scapy_interface",
            return_value=INTERFACE
        ),
        patch(
            f"{MODULE}.get_interface_mac",
            return_value=SOURCE_MAC
        ),
        patch(
            f"{MODULE}.build_arp_scan_request",
            return_value=None
        ),
        patch(f"{MODULE}.srp") as send
    ):
        assert discover_arp_subnet(
            SUBNET,
            SUBNET,
            SOURCE_IP
        ) == []

        send.assert_not_called()


def arp14():
    with patch(
        f"{MODULE}.get_local_networks",
        return_value=[NETWORK]
    ):
        assert validate_local_network(
            SOURCE_IP,
            SUBNET
        )

        assert not validate_local_network(
            "192.168.1.50",
            SUBNET
        )

        assert not validate_local_network(
            SOURCE_IP,
            "192.168.0.0/16"
        )

    with patch(
        f"{MODULE}.get_local_networks",
        return_value=[]
    ):
        assert not validate_local_network(
            SOURCE_IP,
            SUBNET
        )


def arp15():
    ip2 = "192.168.1.12"
    mac2 = "aa:bb:cc:dd:ee:ff"

    responses = [
        (
            build_arp_request(TARGET_IP),
            arp_reply()
        ),
        (
            build_arp_request(ip2),
            arp_reply(ip2, mac2)
        ),
        (
            build_arp_request("192.168.1.25"),
            arp_reply("192.168.1.30")
        )
    ]

    assert simulate_subnet_discovery(responses) == [
        {
            "ip": TARGET_IP,
            "mac": TARGET_MAC
        },
        {
            "ip": ip2,
            "mac": mac2
        }
    ]

    assert simulate_subnet_discovery([]) == []


def arp16():
    request = build_arp_request(TARGET_IP)

    responses = [
        (request, arp_reply()),
        (request, arp_reply()),
        (
            request,
            arp_reply(
                TARGET_IP,
                "11:22:33:44:55:66"
            )
        )
    ]

    assert simulate_subnet_discovery(responses) == [
        {
            "ip": TARGET_IP,
            "mac": TARGET_MAC
        }
    ]


def arp17():
    # Invalid subnet
    with patch(f"{MODULE}.srp") as send:

        assert discover_arp_subnet(
            "192.168.2.0/24",
            SUBNET,
            SOURCE_IP
        ) == []

        send.assert_not_called()

    # Incorrect local network
    with (
        patch(
            f"{MODULE}.get_local_networks",
            return_value=[NETWORK]
        ),
        patch(f"{MODULE}.srp") as send
    ):
        assert discover_arp_subnet(
            SUBNET,
            "192.168.0.0/16",
            SOURCE_IP
        ) == []

        send.assert_not_called()

    # Interface unavailable
    with (
        patch(
            f"{MODULE}.get_local_networks",
            return_value=[NETWORK]
        ),
        patch(
            f"{MODULE}.get_scapy_interface",
            return_value=None
        ),
        patch(f"{MODULE}.srp") as send
    ):
        assert discover_arp_subnet(
            SUBNET,
            SUBNET,
            SOURCE_IP
        ) == []

        send.assert_not_called()

    # MAC unavailable
    with (
        patch(
            f"{MODULE}.get_local_networks",
            return_value=[NETWORK]
        ),
        patch(
            f"{MODULE}.get_scapy_interface",
            return_value=INTERFACE
        ),
        patch(
            f"{MODULE}.get_interface_mac",
            return_value=None
        ),
        patch(f"{MODULE}.srp") as send
    ):
        assert discover_arp_subnet(
            SUBNET,
            SUBNET,
            SOURCE_IP
        ) == []

        send.assert_not_called()


# TEST REGISTRY

TESTS = [
    (arp01, "ARP Request Construction"),
    (arp02, "Explicit Source Addresses"),
    (arp03, "Valid ARP Response"),
    (arp04, "Invalid ARP Responses"),
    (arp05, "Interface Mapping"),
    (arp06, "Ambiguous Interface Mapping"),
    (arp07, "Interface MAC Retrieval"),
    (arp08, "Single Host Discovery"),
    (arp09, "Unresponsive Host"),
    (arp10, "Subnet Validation"),
    (arp11, "Subnet Size Limit"),
    (arp12, "Target Address Filtering"),
    (arp13, "Empty Target Handling"),
    (arp14, "Local Network Validation"),
    (arp15, "Subnet Discovery"),
    (arp16, "Host Deduplication"),
    (arp17, "Invalid Network Rejection")
]


# TEST RUNNER

if __name__ == "__main__":
    passed = 0

    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(
                f"Test ARP-{index:02d} "
                f"{name} - PASSED"
            )
        except Exception as error:
            print(
                f"Test ARP-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

    print(f"\nTests passed: {passed}/{len(TESTS)}")

    if passed != len(TESTS):
        raise SystemExit(1)
