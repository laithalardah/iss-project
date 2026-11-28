"""Read and validate access tokens created by Keycloak.

Keycloak logs users in and creates tokens. FastAPI only checks the token sent
by the browser.
"""

import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient


# The token says it was issued from this public URL.
ISSUER = os.getenv(
    "KEYCLOAK_ISSUER",
    "http://localhost:8080/realms/secure-access",
)

# FastAPI runs inside Docker, so it downloads Keycloak's public keys using
# the internal Docker hostname "keycloak".
JWKS_URL = os.getenv(
    "KEYCLOAK_JWKS_URL",
    "http://keycloak:8080/realms/secure-access/protocol/openid-connect/certs",
)

AUDIENCE = os.getenv("KEYCLOAK_AUDIENCE", "secure-access-frontend")

security = HTTPBearer(auto_error=False)
jwks_client = PyJWKClient(JWKS_URL)


def authentication_error():
    """Create the same 401 response for every invalid-token case."""
    return HTTPException(
        status_code=401,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
):
    """Validate the bearer token and return basic information about the user."""

    # A protected request must contain: Authorization: Bearer <token>
    if credentials is None:
        raise authentication_error()

    token = credentials.credentials

    try:
        # Find the public key that matches this token.
        key = jwks_client.get_signing_key_from_jwt(token).key

        # This checks the signature, expiry, issuer, and audience.
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=ISSUER,
            audience=AUDIENCE,
            options={"require": ["exp", "iat", "iss", "sub", "aud"]},
        )
    except (jwt.PyJWTError, ValueError):
        raise authentication_error()

    # Keycloak puts realm roles in realm_access.roles.
    realm_access = claims.get("realm_access", {})
    roles = realm_access.get("roles", [])

    return {
        "id": claims["sub"],
        "username": claims.get("preferred_username", claims["sub"]),
        "roles": roles,
    }


def can_view_documents(user=Depends(get_current_user)):
    """Viewer, Editor, and Admin can view documents."""
    allowed_roles = ["Viewer", "Editor", "Admin"]

    for role in user["roles"]:
        if role in allowed_roles:
            return user

    raise HTTPException(status_code=403, detail="You cannot view documents")


def can_upload_documents(user=Depends(get_current_user)):
    """Only Editor and Admin can upload documents."""
    allowed_roles = ["Editor", "Admin"]

    for role in user["roles"]:
        if role in allowed_roles:
            return user

    raise HTTPException(status_code=403, detail="You cannot upload documents")
