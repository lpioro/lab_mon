from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from lab_mon.config import HistorySettings, DiscoverySettings, load_settings
from lab_mon.operations import collector_status, freshness
from lab_mon.history import History
from lab_mon.proxmox import APIError


class OperationsTests(unittest.TestCase):
    def test_demo(self):
        with TemporaryDirectory() as folder:
            settings = load_settings(Path(folder) / "missing.toml", demo=True)
            self.assertEqual(collector_status(settings, None, None)["history"]["state"], "demo")

    def test_disabled_and_unavailable(self):
        settings = SimpleNamespace(dashboard={"demo": False}, history=HistorySettings(),
                                   discovery=DiscoverySettings(), services=[])
        status = collector_status(settings, None, None)
        self.assertEqual(status["history"]["state"], "unavailable")
        self.assertEqual(status["discovery"]["state"], "disabled")
        self.assertEqual(status["service_health"]["state"], "disabled")

    def test_service_health_status(self):
        settings = SimpleNamespace(
            dashboard={"demo": False}, history=HistorySettings(), discovery=DiscoverySettings(),
            services=[{"health_check": True}],
        )
        collector = SimpleNamespace(status={
            "state": "current", "last_success": datetime.now(timezone.utc).isoformat(), "monitored": 1,
        })
        status = collector_status(settings, None, None, collector)["service_health"]
        self.assertEqual(status["state"], "current")
        self.assertEqual(status["monitored"], 1)

    def test_freshness(self):
        now = datetime.now(timezone.utc)
        status = {"state": "current", "last_success": (now - timedelta(seconds=121)).isoformat()}
        self.assertEqual(freshness(status, 60)["state"], "stale")
        self.assertEqual(status["state"], "current")

    def test_history_recovery(self):
        with TemporaryDirectory() as folder:
            client = Mock()
            client.node_metrics.side_effect = [APIError("offline"),
                [{"type": "node", "node": "pve", "status": "online"}]]
            history = History(HistorySettings(path=Path(folder) / "history.sqlite3"),
                              [], {"lab": client})
            self.assertEqual(history.status["state"], "waiting")
            history.sample()
            self.assertEqual(history.status["state"], "unavailable")
            history.sample()
            self.assertEqual(history.status["state"], "current")
            self.assertIsNotNone(history.status["last_success"])
