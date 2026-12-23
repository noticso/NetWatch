import logging
import re
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)


def normalize_mac(mac_address: str) -> str | None:
    cleaned = re.sub(r"[:-]", "", mac_address)
    if not re.fullmatch(r"[0-9a-fA-F]{12}", cleaned):
        return None
    cleaned = cleaned.upper()
    return cleaned


@lru_cache(maxsize=1)
def load_oui_database() -> dict[str, str]:
    oui = Path(__file__).resolve().parent.parent / "data" / "oui.txt"
    results = {}
    try:
        with oui.open("r", encoding="utf-8") as file:
            for line in file:
                if "(base 16)" in line:
                    parts = line.split("(base 16)", 1)
                    prefix = parts[0].strip()
                    vendor = parts[1].strip()
                    if re.fullmatch(r"[0-9A-Fa-f]{6}", prefix) and vendor:
                        results[prefix.upper()] = vendor
    except FileNotFoundError:
        logger.warning("OUI database not found: %s", oui)
    return results


def identify_vendor(mac_address: str | None) -> str | None:
    if mac_address is None:
        return None
    normalized_mac = normalize_mac(mac_address)
    if normalized_mac is None:
        return None
    first_byte = int(normalized_mac[:2], 16)
    if (first_byte & 0x01) != 0 or (
        first_byte & 0x02
    ) != 0:  # multicast or locally administrated
        return None
    prefix = normalized_mac[:6]
    oui_db = load_oui_database()
    vendor = oui_db.get(prefix)
    return vendor
