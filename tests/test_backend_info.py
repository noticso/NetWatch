from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

from netwatch.version import VERSION, API_VERSION
from netwatch.info import get_backend_info

from api.schemas.info import BackendInfoResponse
from api.app import app


# ============================================================
# CONSTANTS
# ============================================================

EXPECTED = {
    "name": "NetWatch",
    "version": VERSION,
    "api_version": API_VERSION,
    "python_version": "3.12.10",
    "os": "Windows",
    "os_release": "11",
    "architecture": "AMD64",
    "sqlite_version": "3.45.3"
}


# ============================================================
# VERSION MANAGEMENT
# ============================================================

def info01():
    result = get_backend_info()

    assert result["name"] == "NetWatch"
    assert result["version"] == VERSION


def info02():
    result = get_backend_info()

    assert result["api_version"] == API_VERSION
    assert app.version == API_VERSION


# ============================================================
# RUNTIME INFORMATION
# ============================================================

def info03():
    with patch(
        "netwatch.info.platform.python_version",
        return_value="3.12.10"
    ):
        result = get_backend_info()

        assert result["python_version"] == "3.12.10"


def info04():
    cases = [
        ("Windows", "11"),
        ("Linux", "6.8.0"),
        ("Darwin", "24.0.0")
    ]

    for system, release in cases:
        with (
            patch(
                "netwatch.info.platform.system",
                return_value=system
            ),
            patch(
                "netwatch.info.platform.release",
                return_value=release
            )
        ):
            result = get_backend_info()

            assert result["os"] == system
            assert result["os_release"] == release


def info05():
    for architecture in ("AMD64", "x86_64", "aarch64", ""):
        with patch(
            "netwatch.info.platform.machine",
            return_value=architecture
        ):
            result = get_backend_info()

            assert result["architecture"] == architecture


def info06():
    with patch(
        "netwatch.info.sqlite3.sqlite_version",
        "3.45.3"
    ):
        result = get_backend_info()

        assert result["sqlite_version"] == "3.45.3"


# ============================================================
# RESPONSE STRUCTURE
# ============================================================

def info07():
    result = get_backend_info()

    assert isinstance(result, dict)

    assert set(result.keys()) == set(EXPECTED.keys())

    assert all(
        isinstance(value, str)
        for value in result.values()
    )


# ============================================================
# PYDANTIC RESPONSE MODEL
# ============================================================

def info08():
    response = BackendInfoResponse(**EXPECTED)

    assert response.model_dump() == EXPECTED


def info09():
    for field in EXPECTED:
        incomplete = EXPECTED.copy()
        del incomplete[field]

        try:
            BackendInfoResponse(**incomplete)

        except ValidationError as error:
            assert any(
                item["loc"] == (field,)
                and item["type"] == "missing"
                for item in error.errors()
            )

        else:
            raise AssertionError(
                f"Missing required field accepted: {field}"
            )

    for field in EXPECTED:
        invalid = EXPECTED.copy()
        invalid[field] = None

        try:
            BackendInfoResponse(**invalid)

        except ValidationError as error:
            assert any(
                item["loc"] == (field,)
                for item in error.errors()
            )

        else:
            raise AssertionError(
                f"Null field accepted: {field}"
            )


# ============================================================
# HTTP API INTEGRATION
# ============================================================

def info10():
    client = TestClient(app)

    try:
        with (
            patch(
                "netwatch.info.platform.python_version",
                return_value="3.12.10"
            ),
            patch(
                "netwatch.info.platform.system",
                return_value="Windows"
            ),
            patch(
                "netwatch.info.platform.release",
                return_value="11"
            ),
            patch(
                "netwatch.info.platform.machine",
                return_value="AMD64"
            ),
            patch(
                "netwatch.info.sqlite3.sqlite_version",
                "3.45.3"
            )
        ):
            response = client.get("/info")

        assert response.status_code == 200
        assert response.json() == EXPECTED

    finally:
        client.close()


# ============================================================
# OPENAPI INTEGRATION
# ============================================================

def info11():
    client = TestClient(app)

    try:
        response = client.get("/openapi.json")

        assert response.status_code == 200

        schema = response.json()

        assert schema["info"]["version"] == API_VERSION

        assert "/info" in schema["paths"]

        endpoint = schema["paths"]["/info"]["get"]

        assert "Info" in endpoint["tags"]
        assert "200" in endpoint["responses"]

        assert any(
            tag["name"] == "Info"
            for tag in schema["tags"]
        )

    finally:
        client.close()


# ============================================================
# HEALTH ENDPOINT COMPATIBILITY
# ============================================================

def info12():
    client = TestClient(app)

    try:
        response = client.get("/health")

        assert response.status_code == 200

        assert response.json() == {
            "status": "ok",
            "service": "NetWatch"
        }

    finally:
        client.close()


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (info01, "Software Version"),
    (info02, "API Version"),
    (info03, "Python Version"),
    (info04, "Operating System"),
    (info05, "Architecture"),
    (info06, "SQLite Version"),
    (info07, "Response Structure"),
    (info08, "Response Schema"),
    (info09, "Required and Non-Nullable Fields"),
    (info10, "HTTP Response"),
    (info11, "OpenAPI Version and Metadata"),
    (info12, "Health Compatibility")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    if not __debug__:
        raise RuntimeError(
            "Run tests without Python optimization (-O)"
        )

    print("\n" + "=" * 70)
    print("NETWATCH — BACKEND INFORMATION TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test INFO-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test INFO-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} BACKEND INFORMATION TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()