from fastapi.testclient import TestClient

from app.main import app


def make_client() -> TestClient:
    """A client that looks like a browser on this computer: loopback address, the app's own
    host, and the session cookie it hands out on the first page load."""
    c = TestClient(app, base_url="http://127.0.0.1:8900", client=("127.0.0.1", 50000))
    c.get("/health")
    return c
