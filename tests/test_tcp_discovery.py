
from unittest.mock import patch
from netwatch.tcp import discover_tcp_host
from netwatch.discovery import discover_tcp_hosts


# CONSTANTS

TCP_MODULE = "netwatch.tcp"
DISCOVERY_MODULE = "netwatch.discovery"

HOST = "192.168.1.1"
PORTS = [80, 443, 22]

HOSTS = [
    "192.168.1.1",
    "192.168.1.12",
    "192.168.1.25"
]


# TESTS

def tcp01():
    with patch(
        f"{TCP_MODULE}.check_tcp_port",
        return_value="open"
    ):
        assert discover_tcp_host(HOST, PORTS) is True


def tcp02():
    with patch(
        f"{TCP_MODULE}.check_tcp_port",
        return_value="closed"
    ):
        assert discover_tcp_host(HOST, PORTS) is True


def tcp03():
    with patch(
        f"{TCP_MODULE}.check_tcp_port",
        side_effect=["timeout", "unknown", "timeout"]
    ) as check:

        assert discover_tcp_host(HOST, PORTS) is False
        assert check.call_count == len(PORTS)


def tcp04():
    with patch(
        f"{TCP_MODULE}.check_tcp_port"
    ) as check:

        assert discover_tcp_host(HOST, []) is False
        check.assert_not_called()


def tcp05():
    with patch(
        f"{TCP_MODULE}.check_tcp_port",
        side_effect=["timeout", "closed"]
    ) as check:

        assert discover_tcp_host(HOST, PORTS) is True
        assert check.call_count == 2


def tcp06():
    def simulate_discovery(host, ports, timeout):
        return host != HOSTS[1]

    with patch(
        f"{DISCOVERY_MODULE}.discover_tcp_host",
        side_effect=simulate_discovery
    ) as discover:

        assert discover_tcp_hosts(HOSTS, PORTS) == [
            {"ip": HOSTS[0]},
            {"ip": HOSTS[2]}
        ]

        assert discover.call_count == len(HOSTS)


def tcp07():
    with (
        patch(
            f"{DISCOVERY_MODULE}.discover_tcp_host",
            return_value=True
        ),
        patch(
            f"{DISCOVERY_MODULE}.as_completed",
            side_effect=lambda futures: reversed(list(futures))
        )
    ):
        assert discover_tcp_hosts(HOSTS, PORTS) == [
            {"ip": HOSTS[0]},
            {"ip": HOSTS[1]},
            {"ip": HOSTS[2]}
        ]


def tcp08():
    with patch(
        f"{DISCOVERY_MODULE}.discover_tcp_host"
    ) as discover:

        assert discover_tcp_hosts([], PORTS) == []
        discover.assert_not_called()


def tcp09():
    with patch(
        f"{DISCOVERY_MODULE}.discover_tcp_host",
        return_value=False
    ):
        assert discover_tcp_hosts(HOSTS, PORTS) == []


def tcp10():
    with patch(
        f"{TCP_MODULE}.check_tcp_port",
        return_value="open"
    ) as check:

        assert discover_tcp_host(
            HOST,
            PORTS,
            timeout=2.5
        ) is True

        check.assert_called_once_with(
            HOST,
            PORTS[0],
            2.5
        )

    with patch(
        f"{DISCOVERY_MODULE}.discover_tcp_host",
        return_value=True
    ) as discover:

        result = discover_tcp_hosts(
            HOSTS,
            PORTS,
            timeout=2.5,
            max_workers=1
        )

        assert result == [
            {"ip": host} for host in HOSTS
        ]

        for host in HOSTS:
            discover.assert_any_call(
                host,
                PORTS,
                2.5
            )


# TEST REGISTRY

TESTS = [
    (tcp01, "Open Port Detection"),
    (tcp02, "Closed Port Detection"),
    (tcp03, "Unresponsive Host"),
    (tcp04, "Empty Port List"),
    (tcp05, "Early Return"),
    (tcp06, "Concurrent Host Discovery"),
    (tcp07, "Host Ordering"),
    (tcp08, "Empty Host List"),
    (tcp09, "All Hosts Unresponsive"),
    (tcp10, "Custom Timeout & Workers")
]


# TEST RUNNER

if __name__ == "__main__":
    passed = 0

    for index, (test, name) in enumerate(TESTS, 1):
        try:
            test()
            passed += 1
            print(f"Test TCP-{index:02d} {name} - PASSED")

        except Exception as error:
            print(
                f"Test TCP-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

    print(f"\nTests passed: {passed}/{len(TESTS)}")

    if passed != len(TESTS):
        raise SystemExit(1)
