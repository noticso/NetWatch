import socket

from unittest.mock import patch, sentinel

from netwatch.dns import resolve_hostname
from netwatch.discovery import discover_hosts
from netwatch.arp import build_arp_scan_request
from unittest.mock import MagicMock

from netwatch.persistence import _dispatch_event, monitor_and_save

from tests.test_notifications import (
    temporary_database,
    make_statistics
)

SUBNET = "192.168.1.0/29"
IP1 = "192.168.1.1"
IP2 = "192.168.1.2"
IP3 = "192.168.1.3"


# Test 01 - DNS Order Preservation

def cr01():
    addresses = [IP3, IP1, IP3, IP2, IP1]

    results = [
        (
            socket.AF_INET,
            socket.SOCK_STREAM,
            6,
            "",
            (ip, 0)
        )
        for ip in addresses
    ]

    with patch(
        "netwatch.dns.socket.getaddrinfo",
        return_value=results
    ):
        assert resolve_hostname("test.local") == [
            IP3, IP1, IP2
        ]


# Test 02 - DNS Resolution Failure

def cr02():
    with patch(
        "netwatch.dns.socket.getaddrinfo",
        side_effect=socket.gaierror
    ):
        assert resolve_hostname("invalid.local") == []


# Test 03 - ICMP Target Filtering

def cr03():
    targets = [IP3, IP1, IP3, "10.0.0.1"]

    with patch(
        "netwatch.discovery.measure_rtt",
        return_value=10.0
    ) as measure:
        result = discover_hosts(
            SUBNET,
            target_hosts=targets
        )

    assert result == [
        {"ip": IP1, "rtt": 10.0},
        {"ip": IP3, "rtt": 10.0}
    ]

    assert measure.call_count == 2

    assert targets == [
        IP3, IP1, IP3, "10.0.0.1"
    ]


# Test 04 - Empty ICMP Target List

def cr04():
    with patch(
        "netwatch.discovery.measure_rtt"
    ) as measure:
        assert discover_hosts(
            SUBNET,
            target_hosts=[]
        ) == []

        measure.assert_not_called()


# Test 05 - Unfiltered ICMP Discovery

def cr05():
    with patch(
        "netwatch.discovery.measure_rtt",
        return_value=10.0
    ) as measure:
        result = discover_hosts(
            SUBNET,
            target_hosts=None
        )

    assert len(result) == 6
    assert measure.call_count == 6


# Test 06 - ARP Target Filtering

def cr06():
    targets = [IP3, IP1, IP2, IP3, "10.0.0.1"]

    with patch(
        "netwatch.arp.build_arp_request",
        return_value=sentinel.request
    ) as build:
        result = build_arp_scan_request(
            SUBNET,
            source_ip=IP1,
            target_hosts=targets
        )

    assert result is sentinel.request

    build.assert_called_once_with(
        [IP2, IP3], IP1, None
    )

    assert targets == [
        IP3, IP1, IP2, IP3, "10.0.0.1"
    ]


# Test 07 - Empty ARP Target List

def cr07():
    with patch(
        "netwatch.arp.build_arp_request"
    ) as build:
        assert build_arp_scan_request(
            SUBNET,
            target_hosts=[]
        ) is None

        build.assert_not_called()


# Test 08 - Unfiltered ARP Discovery

def cr08():
    with patch(
        "netwatch.arp.build_arp_request",
        return_value=sentinel.request
    ) as build:
        result = build_arp_scan_request(
            SUBNET,
            source_ip=IP1,
            target_hosts=None
        )

    assert result is sentinel.request

    build.assert_called_once_with(
        [
            "192.168.1.2",
            "192.168.1.3",
            "192.168.1.4",
            "192.168.1.5",
            "192.168.1.6"
        ],
        IP1,
        None
    )
# Test 09 - Missing Event Callback

def cr09():
    with patch("netwatch.persistence.logger") as logger:
        _dispatch_event(None, {"event": "TEST"}, "Error")

        logger.exception.assert_not_called()


# Test 10 - Successful Event Dispatch

def cr10():
    callback = MagicMock()
    message = {"event": "TEST"}

    _dispatch_event(callback, message, "Error")

    callback.assert_called_once_with(message)


# Test 11 - Failed Event Dispatch

def cr11():
    callback = MagicMock(
        side_effect=RuntimeError("Dispatch failure")
    )

    with patch("netwatch.persistence.logger") as logger:
        _dispatch_event(
            callback,
            {"event": "TEST"},
            "Failed to dispatch test event"
        )

        logger.exception.assert_called_once_with(
            "Failed to dispatch test event"
        )


# Test 12 - Event Dispatch Isolation

def cr12():
    callback = MagicMock(
        side_effect=[
            RuntimeError("ICMP dispatch failed"),
            None,
            None
        ]
    )

    stats = make_statistics(150.0)

    events = [{
        "alert_type": "HIGH_LATENCY",
        "event": "TRIGGER"
    }]

    with temporary_database() as db_path:
        with (
            patch(
                "netwatch.persistence.resolve_hostname",
                return_value=[IP1]
            ),
            patch(
                "netwatch.persistence.measure_statistics",
                return_value=stats
            ),
            patch(
                "netwatch.persistence.process_alerts",
                return_value=events
            ),
            patch("netwatch.persistence.logger") as logger
        ):
            result = monitor_and_save(
                db_path,
                IP1,
                callback
            )

    assert result == stats
    assert callback.call_count == 3

    event_types = [
        call.args[0]["event"]
        for call in callback.call_args_list
    ]

    assert event_types == [
        "ICMP_UPDATE",
        "ALERT_UPDATE",
        "NOTIFICATION_UPDATE"
    ]

    logger.exception.assert_called_once_with(
        "Failed to dispatch ICMP update"
    )


# Test 13 - Monitoring Without Alert Events

def cr13():
    callback = MagicMock()
    stats = make_statistics()

    with temporary_database() as db_path:
        with (
            patch(
                "netwatch.persistence.resolve_hostname",
                return_value=[IP1]
            ),
            patch(
                "netwatch.persistence.measure_statistics",
                return_value=stats
            ),
            patch(
                "netwatch.persistence.process_alerts",
                return_value=[]
            )
        ):
            result = monitor_and_save(
                db_path,
                IP1,
                callback
            )

    assert result == stats
    assert callback.call_count == 1

    assert callback.call_args.args[0]["event"] == (
        "ICMP_UPDATE"
    )

TESTS = [
    ("DNS Order Preservation", cr01),
    ("DNS Resolution Failure", cr02),
    ("ICMP Target Filtering", cr03),
    ("Empty ICMP Target List", cr04),
    ("Unfiltered ICMP Discovery", cr05),
    ("ARP Target Filtering", cr06),
    ("Empty ARP Target List", cr07),
    ("Unfiltered ARP Discovery", cr08),
    ("Missing Event Callback", cr09),
    ("Successful Event Dispatch", cr10),
    ("Failed Event Dispatch", cr11),
    ("Event Dispatch Isolation", cr12),
    ("Monitoring Without Alert Events", cr13)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test CR-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test CR-{index:02d} {name} - FAILED")
            raise

    print()
    print(f"ALL {len(TESTS)} CORE REFACTORING TESTS PASSED")


if __name__ == "__main__":
    main()
    