from contextlib import closing
from unittest.mock import patch

from pydantic import ValidationError

from api.schemas.monitoring import ICMPMonitoringRequest
from api.schemas.scheduler import MonitoringJobRequest
from api.schemas.tcp import TCPScanRequest
from netwatch.database import get_connection, get_hosts
from netwatch.dns import resolve_allowed_ipv4_addresses
from netwatch.persistence import monitor_and_save, scan_and_save
from netwatch.scheduler import resolve_monitoring_target
from netwatch.validation import is_allowed_ipv4_target, is_valid_target, validate_target
from tests.test_notifications import (
    api_client,
    expect_exception,
    temporary_database,
)

VALID_TARGETS = [
    "192.168.1.10",
    "8.8.8.8",
    "127.0.0.1",
    "0.0.0.0",
    "localhost",
    "router.local",
    "server-01.example.com",
    "SERVER.local",
    "1server.local",
    "example.com.",
    "a" * 63 + ".local",
]

INVALID_TARGETS = [
    "",
    " ",
    "999.999.999.999",
    "192.168.1",
    "192.168.1.10:443",
    "https://example.com",
    "example.com/path",
    "server..local",
    "-server.local",
    "server-.local",
    "server_name.local",
    "server local",
    " example.com",
    "example.com ",
    "::1",
    ".",
    "a" * 64 + ".local",
    "a" * 254,
]


def tv01():
    for target in VALID_TARGETS:
        assert is_valid_target(target) is True, target


def tv02():
    for target in INVALID_TARGETS:
        assert is_valid_target(target) is False, target


def tv03():
    for target in VALID_TARGETS:
        assert validate_target(target) == target


def tv04():
    for target in INVALID_TARGETS:
        expect_exception(ValueError, validate_target, target)


def tv05():
    for target in VALID_TARGETS:
        assert ICMPMonitoringRequest(hostname=target).hostname == target

        assert TCPScanRequest(host=target, ports=[80]).host == target

        assert MonitoringJobRequest(hostname=target).hostname == target


def tv06():
    for target in INVALID_TARGETS:
        expect_exception(
            ValidationError,
            ICMPMonitoringRequest,
            hostname=target,
        )

        expect_exception(
            ValidationError,
            TCPScanRequest,
            host=target,
            ports=[80],
        )

        expect_exception(
            ValidationError,
            MonitoringJobRequest,
            hostname=target,
        )


def tv07():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with (
                patch("api.routers.monitoring.monitor_and_save") as monitor,
                patch("api.routers.tcp.scan_and_save") as scan,
                patch("api.routers.scheduler.core_add_monitoring_job") as schedule,
            ):
                for target in INVALID_TARGETS:
                    assert (
                        client.post(
                            "/monitoring/icmp",
                            json={"hostname": target},
                        ).status_code
                        == 422
                    )

                    assert (
                        client.post(
                            "/tcp/scan",
                            json={"host": target, "ports": [80]},
                        ).status_code
                        == 422
                    )

                    assert (
                        client.post(
                            "/scheduler/jobs",
                            json={"hostname": target},
                        ).status_code
                        == 422
                    )

                monitor.assert_not_called()
                scan.assert_not_called()
                schedule.assert_not_called()


# Test 08 - Semantic IPv4 Validation


def tv08():
    allowed = [
        "127.0.0.1",
        "192.168.1.10",
        "10.0.0.1",
        "8.8.8.8",
    ]

    forbidden = [
        "0.0.0.0",
        "224.0.0.1",
        "169.254.10.20",
        "255.255.255.255",
        "240.0.0.1",
        "999.999.999.999",
        "::1",
    ]

    for address in allowed:
        assert is_allowed_ipv4_target(address) is True

    for address in forbidden:
        assert is_allowed_ipv4_target(address) is False


# Test 09 - Invalid Target Prevents DNS Resolution


def tv09():
    with patch("netwatch.dns.resolve_hostname") as resolve:
        assert resolve_allowed_ipv4_addresses("https://example.com") == []

        resolve.assert_not_called()


# Test 10 - DNS Result Filtering


def tv10():
    with patch(
        "netwatch.dns.resolve_hostname",
        return_value=[
            "169.254.10.20",
            "192.168.1.10",
            "224.0.0.1",
            "8.8.8.8",
        ],
    ) as resolve:
        result = resolve_allowed_ipv4_addresses("example.com")

        assert result == ["192.168.1.10", "8.8.8.8"]
        resolve.assert_called_once_with("example.com")


# Test 11 - Forbidden Targets Prevent Network Operations


def tv11():
    with temporary_database() as db_path:
        with (
            patch(
                "netwatch.dns.resolve_hostname",
                return_value=["169.254.10.20"],
            ),
            patch("netwatch.persistence.measure_statistics") as measure,
            patch("netwatch.persistence.scan_host") as scan,
        ):
            assert monitor_and_save(db_path, "example.com") is None

            assert scan_and_save(db_path, "example.com", [80]) is None

            measure.assert_not_called()
            scan.assert_not_called()

        with closing(get_connection(db_path)) as connection:
            assert get_hosts(connection) == []


# Test 12 - Scheduler Target Protection


def tv12():
    with patch("netwatch.dns.resolve_hostname") as resolve:
        assert resolve_monitoring_target("224.0.0.1") is None

        resolve.assert_not_called()

    with patch(
        "netwatch.dns.resolve_hostname",
        return_value=["169.254.10.20"],
    ):
        assert resolve_monitoring_target("example.com") is None


# Test 13 - TCP Uses Validated IPv4


def tv13():
    hostname = "router.local"
    ip_address = "192.168.1.10"

    scan_result = {
        "host": ip_address,
        "ports": [
            {
                "port": 22,
                "status": "open",
                "service": "ssh",
                "banner": None,
            }
        ],
    }

    with temporary_database() as db_path:
        with (
            patch(
                "netwatch.dns.resolve_hostname",
                return_value=[ip_address],
            ),
            patch(
                "netwatch.persistence.scan_host",
                return_value=scan_result,
            ) as scan,
        ):
            result = scan_and_save(db_path, hostname, [22])

            scan.assert_called_once_with(ip_address, [22], 2.0)

            assert result["host"] == hostname
            assert result["ip_address"] == ip_address

        with closing(get_connection(db_path)) as connection:
            hosts = get_hosts(connection)

            assert len(hosts) == 1
            assert hosts[0]["ip_address"] == ip_address


# Test 14 - API Rejects Forbidden Destinations


def tv14():
    with temporary_database() as db_path:
        with api_client(db_path) as client:
            with (
                patch(
                    "api.routers.tcp.get_db_path",
                    return_value=db_path,
                ),
                patch(
                    "netwatch.dns.resolve_hostname",
                    return_value=["169.254.10.20"],
                ),
            ):
                response = client.post(
                    "/tcp/scan",
                    json={
                        "host": "example.com",
                        "ports": [80],
                    },
                )

                assert response.status_code == 422
                assert response.json() == {
                    "detail": "Unable to resolve an allowed target"
                }


TESTS = [
    ("Valid Targets", tv01),
    ("Invalid Targets", tv02),
    ("Validate Target Success", tv03),
    ("Validate Target Failure", tv04),
    ("Valid Pydantic Requests", tv05),
    ("Invalid Pydantic Requests", tv06),
    ("Invalid API Requests Prevent Network Operations", tv07),
    ("Semantic IPv4 Validation", tv08),
    ("Invalid Target Prevents DNS Resolution", tv09),
    ("DNS Result Filtering", tv10),
    ("Forbidden Targets Prevent Network Operations", tv11),
    ("Scheduler Target Protection", tv12),
    ("TCP Uses Validated IPv4", tv13),
    ("API Rejects Forbidden Destinations", tv14),
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test TV-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test TV-{index:02d} {name} - FAILED")
            raise

    print(f"\nALL {len(TESTS)} TARGET VALIDATION TESTS PASSED")


if __name__ == "__main__":
    main()
