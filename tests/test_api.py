import unittest
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from dispatch.api import create_app


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = TemporaryDirectory()
        cls.addClassCleanup(root.cleanup)
        cls.client = cls.enterClassContext(TestClient(create_app(root.name)))

    def test_real_mcp_round_trip(self):
        response = self.client.post("/api/shifts", json={"cap": 48})
        self.assertEqual(response.status_code, 201)
        run = response.json()
        self.assertEqual(run["status"], "review")
        path = "/api/shifts/" + run["id"]
        self.assertEqual(self.client.get(path).json(), run)
        self.assertEqual(self.client.post(path + "/absence", json={}).json()["current"], 1)
        decision = {"action": "approve", "revision": 0}
        v2 = self.client.post(path + "/review", json=decision).json()
        self.assertEqual(v2["status"], "review")
        self.assertEqual(v2["bookings"], [])
        self.assertEqual(self.client.post(path + "/review", json=decision).status_code, 409)
        decision["revision"] = 1
        approved = self.client.post(path + "/review", json=decision).json()
        self.assertEqual(len(approved["bookings"]), 3)
        self.assertEqual(self.client.post(path + "/review", json=decision).json(), approved)

    def test_invalid_inputs(self):
        for bad in [
            {"cap": -1},
            {"goal": "write"},
            {"cap": "48"},
            {"goal": "interpret"},
            {"model": "custom"},
            {"brief": "x" * 401},
        ]:
            self.assertEqual(self.client.post("/api/shifts", json=bad).status_code, 422)
        self.assertEqual(self.client.get("/api/shifts/" + "a" * 32).status_code, 404)

    def test_browser_boundary(self):
        bad = self.client.post("/api/shifts", json={}, headers={"Origin": "https://example.org"})
        self.assertEqual(bad.status_code, 403)
        self.assertEqual(self.client.post("/api/shifts", content="{}").status_code, 415)
        self.assertEqual(
            self.client.get("/api/status", headers={"Host": "example.org"}).status_code, 400
        )

    def test_console(self):
        self.assertIn('data-engine="api"', self.client.get("/").text)
        self.assertEqual(self.client.get("/assets/app.js").status_code, 200)
        self.assertEqual(self.client.get("/assets/ledger.py").status_code, 422)
