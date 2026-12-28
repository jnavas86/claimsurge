"""The app skeleton. These checks call no model and cost nothing."""

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import local_mode

SIGNED_IN = {"x-ms-client-principal-id": "made-up-user"}
RENEE = {"x-claimsurge-person": "supervisor"}  # a change needs to say who is acting


@pytest.fixture
def screens(tmp_path):
    (tmp_path / "index.html").write_text("<title>ClaimSurge</title>", encoding="utf-8")
    return tmp_path


def test_hosted_copy_refuses_to_start_in_local_mode():
    with pytest.raises(RuntimeError, match="refuses to start"):
        local_mode({"CLAIMSURGE_LOCAL_MODE": "1", "WEBSITE_SITE_NAME": "app-claimsurge"})


def test_local_mode_serves_the_screens_without_sign_in(screens):
    client = TestClient(create_app(local_mode({"CLAIMSURGE_LOCAL_MODE": "1"}), screens))
    assert "ClaimSurge" in client.get("/").text
    assert client.get("/api/roles").status_code == 200
    assert client.post("/api/reset", headers=RENEE).status_code == 204


@pytest.mark.parametrize("method, path", [("get", "/"), ("get", "/api/roles"), ("post", "/api/reset")])
def test_outside_local_mode_every_request_needs_sign_in(screens, method, path):
    client = TestClient(create_app(local_mode({}), screens))
    assert client.request(method, path, headers=RENEE).status_code == 401
    assert client.request(method, path, headers={**SIGNED_IN, **RENEE}).status_code in (200, 204)


def test_the_screens_script_is_sent_compressed(screens):
    script = b"const words = 'made up';\n" * 5000
    (screens / "assets").mkdir()
    (screens / "assets" / "index.js").write_bytes(script)
    client = TestClient(create_app(False, screens))  # hosted, with the sign-in check in front

    reply = client.get("/assets/index.js", headers={**SIGNED_IN, "Accept-Encoding": "gzip"})

    assert reply.headers["content-encoding"] == "gzip"
    assert reply.content == script
