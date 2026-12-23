import platform
import sqlite3

from .version import API_VERSION, VERSION


def get_backend_info() -> dict:
    return {
        "name": "NetWatch",
        "version": VERSION,
        "api_version": API_VERSION,
        "python_version": platform.python_version(),
        "os": platform.system(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "sqlite_version": sqlite3.sqlite_version,
    }
