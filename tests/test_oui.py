from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, mock_open

from netwatch.oui import (
    normalize_mac,
    load_oui_database,
    identify_vendor
)


OUI_CONTENT = """
OUI Registry

00-1B-63   (hex)        Apple, Inc.
001B63     (base 16)    Apple, Inc.
                       United States

00-0C-29   (hex)        VMware, Inc.
000C29     (base 16)    VMware, Inc.

00-11-22   (hex)        Example Corporation
001122     (base 16)    Example Corporation

aabbcc     (base 16)    Lowercase Corporation
INVALID    (base 16)    Invalid Prefix
001234     (base 16)
"""

VENDORS = {
    "001B63": "Apple, Inc.",
    "000C29": "VMware, Inc.",
    "001122": "Example Corporation",
    "AABBCC": "Lowercase Corporation"
}


# ============================================================
# MAC NORMALIZATION
# ============================================================

def oui01():
    assert normalize_mac(
        "00:1B:63:84:45:E6"
    ) == "001B638445E6"


def oui02():
    assert normalize_mac(
        "00-1B-63-84-45-E6"
    ) == "001B638445E6"


def oui03():
    assert normalize_mac(
        "001b638445e6"
    ) == "001B638445E6"


def oui04():
    assert normalize_mac(
        "00:1b:63:84:45:e6"
    ) == "001B638445E6"


def oui05():
    assert normalize_mac("00:1B:63") is None


def oui06():
    assert normalize_mac(
        "001B638445E600"
    ) is None


def oui07():
    assert normalize_mac(
        "001B638445G6"
    ) is None


def oui08():
    assert normalize_mac(
        "00:1B:63:84:45:E6ZZZ"
    ) is None


def oui09():
    assert normalize_mac("") is None


# ============================================================
# OUI DATABASE LOADING
# ============================================================

def oui10():
    load_oui_database.cache_clear()

    try:
        with patch(
            "pathlib.Path.open",
            mock_open(read_data=OUI_CONTENT)
        ):
            result = load_oui_database()

            assert result == VENDORS

    finally:
        load_oui_database.cache_clear()


def oui11():
    load_oui_database.cache_clear()

    try:
        with patch(
            "pathlib.Path.open",
            mock_open(read_data=OUI_CONTENT)
        ):
            result = load_oui_database()

            assert "AABBCC" in result
            assert "aabbcc" not in result

    finally:
        load_oui_database.cache_clear()


def oui12():
    load_oui_database.cache_clear()

    try:
        with patch(
            "pathlib.Path.open",
            mock_open(read_data=OUI_CONTENT)
        ):
            result = load_oui_database()

            assert "INVALID" not in result
            assert "001234" not in result

    finally:
        load_oui_database.cache_clear()


def oui13():
    load_oui_database.cache_clear()

    try:
        with (
            patch(
                "pathlib.Path.open",
                side_effect=FileNotFoundError
            ),
            patch(
                "netwatch.oui.logger.warning"
            ) as warning
        ):
            assert load_oui_database() == {}

            warning.assert_called_once()

    finally:
        load_oui_database.cache_clear()


def oui14():
    load_oui_database.cache_clear()

    try:
        with patch(
            "pathlib.Path.open",
            mock_open(read_data=OUI_CONTENT)
        ) as file:
            first = load_oui_database()
            second = load_oui_database()
            third = load_oui_database()

            assert first is second
            assert second is third

            file.assert_called_once()

            info = load_oui_database.cache_info()

            assert info.hits == 2
            assert info.misses == 1

    finally:
        load_oui_database.cache_clear()


def oui15():
    load_oui_database.cache_clear()

    try:
        with patch(
            "pathlib.Path.open",
            mock_open(read_data="")
        ):
            assert load_oui_database() == {}

    finally:
        load_oui_database.cache_clear()


def oui16():
    load_oui_database.cache_clear()

    try:
        with TemporaryDirectory() as directory:
            root = Path(directory)

            module_directory = root / "netwatch"
            data_directory = root / "data"

            module_directory.mkdir()
            data_directory.mkdir()

            oui_path = data_directory / "oui.txt"

            oui_path.write_text(
                OUI_CONTENT,
                encoding="utf-8"
            )

            with patch(
                "netwatch.oui.__file__",
                str(module_directory / "oui.py")
            ):
                assert load_oui_database() == VENDORS

    finally:
        load_oui_database.cache_clear()


# ============================================================
# VENDOR IDENTIFICATION
# ============================================================

def oui17():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value=VENDORS
    ):
        assert identify_vendor(
            "00:1B:63:84:45:E6"
        ) == "Apple, Inc."


def oui18():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value=VENDORS
    ):
        assert identify_vendor(
            "00-0C-29-12-34-56"
        ) == "VMware, Inc."


def oui19():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value=VENDORS
    ):
        assert identify_vendor(
            "001b638445e6"
        ) == "Apple, Inc."


def oui20():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value=VENDORS
    ):
        assert identify_vendor(
            "00:FF:EE:12:34:56"
        ) is None


def oui21():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor(None) is None

        database.assert_not_called()


def oui22():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor("INVALID") is None

        database.assert_not_called()


def oui23():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor(
            "01:00:5E:12:34:56"
        ) is None

        database.assert_not_called()


def oui24():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor(
            "02:1B:63:84:45:E6"
        ) is None

        database.assert_not_called()


def oui25():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor(
            "FF:FF:FF:FF:FF:FF"
        ) is None

        database.assert_not_called()


def oui26():
    with patch(
        "netwatch.oui.load_oui_database"
    ) as database:
        assert identify_vendor(
            "03:11:22:33:44:55"
        ) is None

        database.assert_not_called()


def oui27():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value={}
    ):
        assert identify_vendor(
            "00:1B:63:84:45:E6"
        ) is None


def oui28():
    with patch(
        "netwatch.oui.load_oui_database",
        return_value=VENDORS
    ):
        assert identify_vendor(
            "00:1B:63:00:00:01"
        ) == identify_vendor(
            "00:1B:63:FF:FF:FE"
        )


# ============================================================
# TEST REGISTRY
# ============================================================

TESTS = [
    (oui01, "Colon-Separated MAC"),
    (oui02, "Hyphen-Separated MAC"),
    (oui03, "Compact MAC"),
    (oui04, "Lowercase MAC"),
    (oui05, "Incomplete MAC Rejection"),
    (oui06, "Oversized MAC Rejection"),
    (oui07, "Invalid Hexadecimal Character"),
    (oui08, "Invalid Suffix Rejection"),
    (oui09, "Empty MAC Rejection"),
    (oui10, "IEEE Registry Parsing"),
    (oui11, "OUI Prefix Normalization"),
    (oui12, "Invalid Registry Entry Rejection"),
    (oui13, "Missing Database Handling"),
    (oui14, "Database Cache Efficiency"),
    (oui15, "Empty Database"),
    (oui16, "Database Path Resolution"),
    (oui17, "Known Apple OUI"),
    (oui18, "Known VMware OUI"),
    (oui19, "Normalized Vendor Lookup"),
    (oui20, "Unknown OUI"),
    (oui21, "Missing MAC Address"),
    (oui22, "Invalid MAC Address"),
    (oui23, "Multicast Address Rejection"),
    (oui24, "Locally Administered Address Rejection"),
    (oui25, "Broadcast Address Rejection"),
    (oui26, "Combined Flag Rejection"),
    (oui27, "Unavailable Database Lookup"),
    (oui28, "OUI Prefix Independence")
]


# ============================================================
# TEST RUNNER
# ============================================================

def main():
    print("\n" + "=" * 70)
    print("NETWATCH — OUI VENDOR IDENTIFICATION TEST SUITE")
    print("=" * 70 + "\n")

    passed = 0

    for index, (test, name) in enumerate(TESTS, start=1):
        try:
            test()
            passed += 1

            print(
                f"Test OUI-{index:02d} "
                f"{name} - PASSED"
            )

        except Exception as error:
            print(
                f"Test OUI-{index:02d} "
                f"{name} - FAILED: {error!r}"
            )

            raise

    print("\n" + "=" * 70)
    print(f"Tests passed: {passed}/{len(TESTS)}")
    print(f"ALL {len(TESTS)} OUI TESTS PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()