"""Optional, read-only Cloudflare Tunnel inventory."""
import json
import logging
import re
from threading import Thread
from time import sleep
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .operations import freshness
from .proxmox import timestamp

INTERVAL = 60


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def read_tunnels(account, token):
    opener = build_opener(NoRedirect())
    rows = []
    for page in range(1, 101):
        url = (f"https://api.cloudflare.com/client/v4/accounts/{account}/cfd_tunnel"
               f"?is_deleted=false&per_page=100&page={page}")
        request = Request(url, headers={"Authorization": f"Bearer {token}"})
        with opener.open(request, timeout=5) as response:
            data = json.loads(response.read(4_000_000))
        if data.get("success") is not True or not isinstance(data["result"], list):
            raise ValueError("Invalid response")
        for tunnel in data["result"]:
            status = tunnel["status"]
            if status not in ("healthy", "degraded", "down", "inactive"):
                status = "unknown"
            connections = tunnel.get("connections")
            rows.append({"name": tunnel["name"], "status": status,
                         "connections": len(connections) if isinstance(connections, list) else None,
                         "inactive_at": tunnel.get("conns_inactive_at")})
        pages = data.get("result_info", {}).get("total_pages")
        if (pages is not None and page >= pages) or (pages is None and len(data["result"]) < 100):
            return sorted(rows, key=lambda row: (row["status"] == "healthy", row["name"]))
    raise ValueError("Too many pages")


class Cloudflare:
    def __init__(self, account, token):
        self.account = account
        self.token = token
        self.snapshot = {"state": "waiting", "last_success": None, "tunnels": []}

    def poll(self):
        error = "Błąd odczytu API"
        try:
            rows = read_tunnels(self.account, self.token)
            self.snapshot = {"state": "current", "last_success": timestamp(), "tunnels": rows}
            return
        except HTTPError as exc:
            error = f"API HTTP {exc.code}"
            exc.close()
        except Exception:
            # Never include upstream messages, URLs or credentials in logs or JSON.
            pass
        logging.warning("Cloudflare: %s", error)
        self.snapshot = {**self.snapshot, "state": "unavailable", "error": error}

    def run(self):
        while True:
            self.poll()
            sleep(INTERVAL)

    @property
    def result(self):
        return freshness(self.snapshot, INTERVAL)


def configure(env, demo):
    if demo:
        return None
    account = env.get("LAB_MON_CF_ACCOUNT_ID", "").strip()
    token = env.get("LAB_MON_CF_API_TOKEN", "").strip()
    if not account and not token:
        return None
    collector = Cloudflare(account, token)
    if not re.fullmatch(r"[a-fA-F0-9]{32}", account) or not token or not token.isprintable():
        collector.snapshot["state"] = "misconfigured"
    else:
        Thread(target=collector.run, daemon=True, name="cloudflare").start()
    return collector


def report(collector, demo):
    if demo:
        return {"state": "demo", "last_success": None, "tunnels": [
            {"name": "demo-docs", "status": "down", "connections": 0, "inactive_at": None},
            {"name": "demo-web", "status": "healthy", "connections": 4, "inactive_at": None}]}
    return collector.result if collector else {"state": "disabled", "last_success": None, "tunnels": []}
