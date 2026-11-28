from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from backend import auth


PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_KEY = PRIVATE_KEY.public_key()


@pytest.fixture(autouse=True)
def mock_jwks(monkeypatch):
    monkeypatch.setattr(
        auth.jwks_client,
        "get_signing_key_from_jwt",
        lambda _token: SimpleNamespace(key=PUBLIC_KEY),
    )


def token(*roles: str, expired: bool = False) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": "test-user-id",
            "preferred_username": "test-user",
            "iss": auth.ISSUER,
            "aud": auth.AUDIENCE,
            "iat": now - timedelta(minutes=10) if expired else now,
            "exp": now - timedelta(minutes=1) if expired else now + timedelta(minutes=5),
            "realm_access": {"roles": list(roles)},
        },
        PRIVATE_KEY,
        algorithm="RS256",
        headers={"kid": "test-key"},
    )


def headers(*roles: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token(*roles)}"}


def test_request_without_jwt_is_401(client):
    response = client.get("/api/documents")
    assert response.status_code == 401


@pytest.mark.parametrize("value", ["not-a-jwt", None])
def test_invalid_or_expired_jwt_is_401(client, value):
    encoded = token("Viewer", expired=True) if value is None else value
    response = client.get(
        "/api/documents", headers={"Authorization": f"Bearer {encoded}"}
    )
    assert response.status_code == 401


def test_viewer_cannot_upload(client):
    response = client.post(
        "/api/documents",
        headers=headers("Viewer"),
        files={"file": ("notes.txt", b"classified notes", "text/plain")},
    )
    assert response.status_code == 403


def test_editor_uploads_and_viewer_retrieves_document(client):
    upload = client.post(
        "/api/documents",
        headers=headers("Editor"),
        files={"file": ("notes.txt", b"document body", "text/plain")},
    )
    assert upload.status_code == 201
    document_id = upload.json()["id"]

    listing = client.get("/api/documents", headers=headers("Viewer"))
    assert listing.status_code == 200
    assert listing.json()[0]["filename"] == "notes.txt"

    download = client.get(
        f"/api/documents/{document_id}", headers=headers("Viewer")
    )
    assert download.status_code == 200
    assert download.content == b"document body"


def test_disallowed_file_type_is_rejected(client):
    response = client.post(
        "/api/documents",
        headers=headers("Editor"),
        files={"file": ("script.html", b"<script></script>", "text/html")},
    )
    assert response.status_code == 415


def test_roleless_authenticated_user_is_403(client):
    response = client.get("/api/documents", headers=headers())
    assert response.status_code == 403

