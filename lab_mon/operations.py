"""Read-only operational status; no additional network requests."""
from datetime import datetime, timezone


def freshness(status, interval):
    result = dict(status)
    if result["state"] in ("current", "partial") and result.get("last_success"):
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(result["last_success"])).total_seconds()
        if age > 2 * interval:
            result["state"] = "stale"
    return result


def collector_status(settings, history, discovery, service_health=None):
    def state(config, collector, status):
        if settings.dashboard["demo"]:
            return {"state": "demo", "last_success": None}
        if not config.enabled:
            return {"state": "disabled", "last_success": None}
        if collector is None:
            return {"state": "unavailable", "last_success": None}
        return freshness(status, config.interval_seconds)

    history_status = history.status if history else {}
    result = discovery.result if discovery else {}
    scanned = result.get("scanned_at")
    discovery_status = {
        "state": ("waiting" if not scanned else
                  "partial" if result.get("source_errors") else "current"),
        "last_success": scanned,
    }
    health_enabled = any(service.get("health_check") for service in settings.services)
    if settings.dashboard["demo"]:
        health_status = {"state": "demo", "last_success": None}
    elif not health_enabled:
        health_status = {"state": "disabled", "last_success": None}
    elif service_health is None:
        health_status = {"state": "unavailable", "last_success": None}
    else:
        health_status = freshness(service_health.status, 60)
    return {
        "history": state(settings.history, history, history_status),
        "discovery": state(settings.discovery, discovery, discovery_status),
        "service_health": health_status,
    }
