from pydantic import ValidationError

from api.app import app
from api.schemas.alerts import AcknowledgeAlertResponse
from api.schemas.scheduler import RemoveMonitoringJobResponse
from api.schemas.health import HealthResponse

from tests.test_notifications import expect_exception


CASES = [
    (
        AcknowledgeAlertResponse,
        {
            "status": "acknowledged",
            "alert_id": 1,
            "acknowledged_at": "2026-01-01T10:00:00.000Z"
        }
    ),
    (
        RemoveMonitoringJobResponse,
        {
            "status": "removed",
            "ip_address": "192.168.1.10"
        }
    ),
    (
        HealthResponse,
        {
            "status": "ok",
            "service": "NetWatch"
        }
    )
]


def aq01():
    for model, expected in CASES:
        assert model(**expected).model_dump() == expected


def aq02():
    for model, expected in CASES:
        invalid = {**expected, "status": "invalid"}

        expect_exception(
            ValidationError, model, **invalid
        )


def aq03():
    for model, expected in CASES:
        for field in expected:
            invalid = expected.copy()
            del invalid[field]

            expect_exception(
                ValidationError, model, **invalid
            )


def aq04():
    for model, expected in CASES:
        for field in expected:
            invalid = {**expected, field: None}

            expect_exception(
                ValidationError, model, **invalid
            )


def aq05():
    expect_exception(
        ValidationError,
        HealthResponse,
        status="ok",
        service="Unknown"
    )


def aq06():
    schema = app.openapi()

    endpoints = [
        (
            "/alerts/{alert_id}/acknowledge",
            "post",
            "AcknowledgeAlertResponse"
        ),
        (
            "/scheduler/jobs/{ip_address}",
            "delete",
            "RemoveMonitoringJobResponse"
        ),
        (
            "/health",
            "get",
            "HealthResponse"
        )
    ]

    for path, method, model in endpoints:
        response = (
            schema["paths"][path][method]
            ["responses"]["200"]["content"]
            ["application/json"]["schema"]
        )

        assert response["$ref"] == (
            f"#/components/schemas/{model}"
        )


TESTS = [
    ("Valid Response Models", aq01),
    ("Invalid Status Rejection", aq02),
    ("Required Fields", aq03),
    ("Null Value Rejection", aq04),
    ("Invalid Health Service", aq05),
    ("OpenAPI Response Models", aq06)
]


def main():
    for index, (name, test) in enumerate(TESTS, start=1):
        try:
            test()
            print(f"Test AQ-{index:02d} {name} - PASSED")
        except Exception:
            print(f"Test AQ-{index:02d} {name} - FAILED")
            raise

    print(f"\nALL {len(TESTS)} API QUALITY TESTS PASSED")


if __name__ == "__main__":
    main()