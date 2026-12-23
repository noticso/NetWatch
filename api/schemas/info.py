from pydantic import BaseModel


class BackendInfoResponse(BaseModel):
    name: str
    version: str
    api_version: str
    python_version: str
    os: str
    os_release: str
    architecture: str
    sqlite_version: str
