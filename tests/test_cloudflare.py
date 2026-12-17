import io
import json
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from lab_mon import cloudflare as cf
from lab_mon.__main__ import create_app


class CloudflareTests(unittest.TestCase):
    def setUp(self):
        self.env = {"LAB_MON_CF_ACCOUNT_ID": "a" * 32, "LAB_MON_CF_API_TOKEN": "secret"}

    @patch.object(cf, "Thread")
    def test_opt_in(self, thread):
        self.assertIsNone(cf.configure({}, False))
        self.assertIsNone(cf.configure(self.env, True))
        for bad in ({"LAB_MON_CF_API_TOKEN": "secret"}, {**self.env, "LAB_MON_CF_ACCOUNT_ID": "../"}):
            self.assertEqual(cf.configure(bad, False).result["state"], "misconfigured")
        thread.assert_not_called()
        self.assertEqual(cf.configure(self.env, False).result["state"], "waiting")
        thread.return_value.start.assert_called_once()

    @patch.object(cf, "build_opener")
    def test_pages_projection_and_outage(self, opener):
        def page(name, status, count):
            row = dict(name=name, status=status, connections=[{"ip": "private"}] * count,
                       conns_inactive_at="2026-11-04T16:36:43Z" if not count else None, id="private")
            return io.BytesIO(json.dumps(dict(success=True, result=[row],
                                              result_info={"total_pages": 2})).encode())
        send = opener.return_value.open
        send.side_effect = [page("web", "healthy", 4), page("docs", "down", 0)]
        collector = cf.Cloudflare("a" * 32, "secret")
        collector.poll()
        self.assertEqual(collector.result["state"], "current")
        rows = collector.result["tunnels"]
        self.assertEqual([x["connections"] for x in rows], [0, 4])
        self.assertEqual(rows[0]["inactive_at"], "2026-11-04T16:36:43Z")
        self.assertNotIn("private", json.dumps(rows))
        req = send.call_args.args[0]
        self.assertEqual(req.get_method(), "GET")
        self.assertIn("is_deleted=false&per_page=100&page=2", req.full_url)
        self.assertEqual(req.get_header("Authorization"), "Bearer secret")
        self.assertIsNone(cf.NoRedirect().redirect_request(req, None, 302, "", {}, "https://example.org"))
        send.side_effect = HTTPError(req.full_url, 403, "secret", {}, None)
        with self.assertLogs() as log:
            collector.poll()
        self.assertEqual(collector.result["state"], "unavailable")
        self.assertEqual(collector.result["tunnels"], rows)
        self.assertNotIn("secret", str(log.output) + json.dumps(collector.result))

    def test_stale(self):
        collector = cf.Cloudflare("a" * 32, "secret")
        collector.snapshot.update(state="current", last_success="2000-01-01T00:00:00+00:00")
        self.assertEqual(collector.result["state"], "stale")

    @patch.object(cf, "build_opener")
    def test_invalid_response(self, opener):
        opener.return_value.open.return_value = io.BytesIO(b'{"success":false,"result":[]}')
        with self.assertRaises(ValueError):
            cf.read_tunnels("a" * 32, "secret")

    def test_wsgi(self):
        settings = SimpleNamespace(dashboard={"demo": True})
        app = create_app(SimpleNamespace(settings=settings))
        def get():
            return json.loads(b"".join(app({"PATH_INFO": "/api/cloudflare", "REQUEST_METHOD": "GET"},
                                         lambda *_: None)))
        self.assertEqual(get()["state"], "demo")
        settings.dashboard["demo"] = False
        self.assertEqual(get()["state"], "disabled")
