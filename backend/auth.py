import os
from dataclasses import dataclass
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWKClient


ISSUER = os.getenv(
    "KEYCLOAK_ISSUER", "http://localhost:8080/realms/secure-access"
).rstrip("/")
JWKS_URL = os.getenv(
    "KEYCLOAK_JWKS_URL", f"{ISSUER}/protocol/openid-connect/certs"
)
AUDIENCE = os.getenv("KEYCLOAK_AUDIENCE", "secure-access-frontend")
ALLOWED_ROLES = {"Viewer", "Editor", "Admin"}

bearer = HTTPBearer(auto_error=False)
jwks_client = PyJWKClient(JWKS_URL, cache_keys=True, lifespan=300)


@dataclass(frozen=True)
class UserContext:
    subject: str
    username: str
    roles: frozenset[str]


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> UserContext:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing access token",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized

    try:
        signing_key = jwks_client.get_signing_key_from_jwt(credentials.credentials).key
        claims = jwt.decode(
            credentials.credentials,
            signing_key,
            algorithms=["RS256"],
            audience=AUDIENCE,
            issuer=ISSUER,
            options={"require": ["exp", "iat", "iss", "sub", "aud"]},
        )
    except (jwt.PyJWTError, ValueError):
        raise unauthorized from None

    roles = frozenset(claims.get("realm_access", {}).get("roles", [])) & ALLOWED_ROLES
    return UserContext(
        subject=claims["sub"],
        username=claims.get("preferred_username", claims["sub"]),
        roles=roles,
    )


def require_roles(*allowed: str):
    allowed_roles = set(allowed)

    def role_dependency(
        user: Annotated[UserContext, Depends(get_current_user)],
    ) -> UserContext:
        if user.roles.isdisjoint(allowed_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action",
            )
        return user

    return role_dependency

