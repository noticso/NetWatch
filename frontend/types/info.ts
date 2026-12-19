/** GET /info. OS and architecture describe where the backend runs (e.g. a container), not the user's machine. */
export interface BackendInfo {
  name: string;
  version: string;
  api_version: string;
  python_version: string;
  os: string;
  os_release: string;
  architecture: string;
  sqlite_version: string;
}
