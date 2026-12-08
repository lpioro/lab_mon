"""Opt-in HTTP checks for administrator-configured services."""
import http.client
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlsplit


def validate(url):
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment or parsed.port == 0):
        raise ValueError("Health check wymaga adresu HTTP(S) bez danych logowania, query i fragmentu.")
    return parsed


def probe(url, expected=200):
    started = time.monotonic()
    connection = None
    code = None
    try:
        target = validate(url)
        cls = http.client.HTTPSConnection if target.scheme == "https" else http.client.HTTPConnection
        connection = cls(target.hostname, target.port, timeout=3)
        connection.request("GET", target.path or "/")
        response = connection.getresponse()
        code = response.status
    except (OSError, ValueError, http.client.HTTPException):
        pass
    finally:
        if connection is not None:
            connection.close()
    return {"state": "up" if code == expected else "down", "code": code,
            "latency_ms": round((time.monotonic() - started) * 1000),
            "checked_at": datetime.now(timezone.utc).isoformat()}


class ServiceHealth:
    def __init__(self, services):
        self.targets = [s for s in services if s.get("health_check")]
        self.result = [{"name": s["name"], "state": "waiting"} for s in self.targets]
        self.status = {
            "state": "waiting", "last_success": None, "last_attempt": None,
            "monitored": len(self.targets),
        }

    def sample(self):
        checked_at = datetime.now(timezone.utc).isoformat()
        self.result = [{"name": s["name"], **probe(s["endpoint"], s.get("health_expected", 200))}
                       for s in self.targets]
        self.status = {
            "state": "current", "last_success": checked_at, "last_attempt": checked_at,
            "monitored": len(self.targets),
        }

    def run(self):
        while True:
            started = time.monotonic()
            try:
                self.sample()
            except Exception:  # Keep the dashboard alive if this background collector fails.
                self.status = {
                    "state": "unavailable", "last_success": self.status.get("last_success"),
                    "last_attempt": datetime.now(timezone.utc).isoformat(),
                    "monitored": len(self.targets),
                }
            time.sleep(max(1, 60 - (time.monotonic() - started)))

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="service-health").start()
