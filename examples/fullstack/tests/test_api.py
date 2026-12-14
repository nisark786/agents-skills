import unittest
from fastapi.testclient import TestClient
from examples.fullstack.app import app, records

class ContractTests(unittest.TestCase):
    def setUp(self):
        records.clear()
        self.client = TestClient(app)
        self.alice = {"Authorization": "Bearer demo-alice"}
        self.bob = {"Authorization": "Bearer demo-bob"}

    def assert_error(self, response, status, code):
        self.assertEqual(response.status_code, status)
        body = response.json()
        self.assertEqual(set(body), {"error", "request_id"})
        self.assertEqual(body["error"]["code"], code)
        self.assertTrue(body["request_id"])

    def test_auth_required(self):
        response = self.client.get("/api/v1/items")
        self.assert_error(response, 401, "unauthorized")
        self.assertEqual(response.headers["WWW-Authenticate"], "Bearer")

    def test_ownership(self):
        created = self.client.post("/api/v1/items", headers=self.alice, json={"name": "Example"})
        self.assertEqual(created.status_code, 201)
        key = created.json()["id"]
        self.assertEqual(self.client.get("/api/v1/items/" + key, headers=self.alice).status_code, 200)
        self.assert_error(self.client.get("/api/v1/items/" + key, headers=self.bob), 404, "not_found")
        self.assertEqual(self.client.get("/api/v1/items", headers=self.bob).json(), [])

    def test_invalid_input(self):
        response = self.client.post("/api/v1/items", headers=self.alice, json={"name": ""})
        self.assert_error(response, 422, "validation_error")
        self.assertEqual(response.json()["error"]["field"], "name")
        self.assert_error(self.client.post("/api/v1/items", headers=self.alice, json={"name":"ok","owner":"bob"}), 422, "validation_error")

    def test_routing_and_openapi(self):
        self.assert_error(self.client.get("/missing"), 404, "not_found")
        spec = self.client.get("/openapi.json").json()
        self.assertIn("ErrorResponse", spec["components"]["schemas"])
        self.assertEqual(self.client.get("/").status_code, 200)
