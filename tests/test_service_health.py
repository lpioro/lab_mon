import unittest
from unittest.mock import patch
from lab_mon.service_health import ServiceHealth, probe, validate


class ServiceHealthTests(unittest.TestCase):
    def test_invalid_urls(self):
        for url in ("file:///tmp/test", "http://user:pass@localhost/", "http://localhost/?secret=1"):
            with self.assertRaises(ValueError):
                validate(url)

    @patch("lab_mon.service_health.http.client.HTTPConnection")
    def test_recovery(self, connection):
        client = connection.return_value
        client.getresponse.side_effect = [OSError("offline"), unittest.mock.Mock(status=200)]
        health = ServiceHealth([{"name": "test", "endpoint": "http://localhost/health", "health_check": True}])
        self.assertEqual(health.result[0]["state"], "waiting")
        health.sample()
        self.assertEqual(health.result[0]["state"], "down")
        self.assertEqual(health.status["state"], "current")
        self.assertEqual(health.status["monitored"], 1)
        self.assertIsNotNone(health.status["last_success"])
        health.sample()
        self.assertEqual(health.result[0]["state"], "up")
        self.assertNotIn("endpoint", health.result[0])
        client.request.assert_called_with("GET", "/health")

    def test_disabled(self):
        health = ServiceHealth([{"name": "test"}])
        self.assertEqual(health.result, [])
        self.assertEqual(health.status["monitored"], 0)
