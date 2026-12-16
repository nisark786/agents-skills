import unittest
from uuid import uuid4
from fastapi.testclient import TestClient
from app import app
from init_db import initialize

class TenantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        initialize()
    def setUp(self):
        self.client=TestClient(app)
        self.a={"Authorization":"Bearer demo-alice","X-Tenant-ID":"00000000-0000-4000-8000-000000000001"}
        self.b={"Authorization":"Bearer demo-bob","X-Tenant-ID":"00000000-0000-4000-8000-000000000002"}
    def test_tenant_isolation(self):
        response=self.client.post("/api/v1/items",headers=self.a,json={"name":str(uuid4())})
        self.assertEqual(response.status_code,201)
        key=response.json()["id"]
        self.assertEqual(self.client.get("/api/v1/items/"+key,headers=self.a).status_code,200)
        self.assertEqual(self.client.get("/api/v1/items/"+key,headers=self.b).status_code,404)
        forged={**self.a,"X-Tenant-ID":self.b["X-Tenant-ID"]}
        self.assertEqual(self.client.get("/api/v1/items",headers=forged).status_code,403)
        self.assertEqual(self.client.post("/api/v1/items",headers=forged,json={"name":"bad"}).status_code,403)
    def test_errors(self):
        r=self.client.get("/api/v1/items",headers={"X-Tenant-ID":self.a["X-Tenant-ID"]})
        self.assertEqual(r.status_code,401)
        self.assertEqual(r.headers["WWW-Authenticate"],"Bearer")
        self.assertEqual(r.headers["X-Request-ID"],r.json()["request_id"])
        r=self.client.post("/api/v1/items",headers=self.a,json={"name":"ok","tenant":self.b["X-Tenant-ID"]})
        self.assertEqual(r.status_code,422)
        self.assertEqual(r.json()["error"]["code"],"validation_error")
