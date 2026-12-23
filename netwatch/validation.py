import re
from ipaddress import IPv4Address

LABEL_PATTERN = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"


def is_valid_target(target: str) -> bool:
    if target == "" or len(target) > 253:
        return False

    try:
        IPv4Address(target)
        return True
    except ValueError:
        pass

    labels = target.removesuffix(".").split(".")

    for label in labels:
        if re.fullmatch(LABEL_PATTERN, label) is None:
            return False

    if labels[-1].isdigit():
        return False

    return True


def validate_target(target: str) -> str:
    res = is_valid_target(target)
    if not res:
        raise ValueError("Invalid IPv4 address or hostname")
    return target


def is_allowed_ipv4_target(address: str) -> bool:
    try:
        ip = IPv4Address(address)

        if ip.is_unspecified or ip.is_multicast or ip.is_link_local or ip.is_reserved:
            return False

        return True

    except ValueError:
        return False
