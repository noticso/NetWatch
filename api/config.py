import os


def get_db_path() -> str:
    db_path = os.getenv("NETWATCH_DB_PATH")
    if not db_path:
        raise RuntimeError("NETWATCH_DB_PATH environment variable is not set")
    return db_path
