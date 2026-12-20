"""Small standard-library client for the dashboard JSON API."""

from __future__ import annotations

import base64
import json
import urllib.error
import urllib.request


class DashboardError(RuntimeError):
    """A dashboard request failed; the message is safe to show in Discord."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class DashboardClient:
    """Calls the dashboard over HTTP Basic Auth."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8090",
        user: str = "",
        password: str = "",
        timeout: float = 15.0,
    ):
        self.base_url = (base_url or "").rstrip("/")
        self.user = user
        self.password = password
        self.timeout = timeout

    def _request(self, method: str, path: str, payload=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if self.password:
            credentials = f"{self.user}:{self.password}".encode("utf-8")
            headers["Authorization"] = "Basic " + base64.b64encode(credentials).decode("ascii")

        request = urllib.request.Request(self.base_url + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            detail = ""
            try:
                body = json.loads(exc.read().decode("utf-8"))
                if isinstance(body, dict):
                    detail = str(body.get("error") or "")
            except (ValueError, OSError):
                detail = ""
            raise DashboardError(detail or f"dashboard returned HTTP {exc.code}", status=exc.code) from None
        except (urllib.error.URLError, OSError) as exc:
            reason = getattr(exc, "reason", exc)
            raise DashboardError(f"cannot reach dashboard at {self.base_url}: {reason}") from None

        try:
            return json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise DashboardError("dashboard returned invalid JSON") from None

    def config(self) -> dict:
        return self._request("GET", "/api/config")

    def live(self) -> dict:
        return self._request("GET", "/api/server/live")

    def status(self) -> dict:
        return self._request("GET", "/api/server/status")

    def metadata(self) -> dict:
        return self._request("GET", "/api/metadata")

    def apply(self, form: dict) -> dict:
        """Save the form and restart the server when it is running."""
        return self._request("POST", "/api/server/apply", {"form": form})
