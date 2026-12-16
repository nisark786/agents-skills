"""Exercise both local demo tenants against a fresh disposable integration stack."""
import json
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from uuid import uuid4


def wait_for(url):
    for _ in range(40):
        try:
            with urlopen(url, timeout=3) as response:
                return response.read().decode()
        except URLError:
            time.sleep(0.5)
    raise RuntimeError(f"Server failed readiness check at {url}")


def create(subject, tenant):
    name = str(uuid4())
    request = Request("http://127.0.0.1:8000/api/v1/items",
                      data=json.dumps({"name": name}).encode(),
                      headers={"Authorization": f"Bearer demo-{subject}",
                               "X-Tenant-ID": f"00000000-0000-4000-8000-00000000000{tenant}",
                               "Content-Type": "application/json"})
    with urlopen(request, timeout=5) as response:
        if response.status != 201 or json.load(response)["name"] != name:
            raise RuntimeError("Unexpected create response")
    return name


if __name__ == "__main__":
    wait_for("http://127.0.0.1:8000/openapi.json")
    own, foreign = create("alice", 1), create("bob", 2)
    html = wait_for("http://127.0.0.1:3000/")
    if own not in html or foreign in html:
        raise RuntimeError("Tenant visibility failed")
    print("Server-rendered tenant visibility passed")
