# SecureAccess

SecureAccess is a deliberately small university demonstration of OpenID Connect login, TOTP MFA, recovery codes, role-based access control, and secure document storage. Keycloak owns identity and credentials; FastAPI never sees a password and never issues a token.

```mermaid
flowchart LR
    B[Browser\nHTML + CSS + JavaScript] -->|Authorization Code + PKCE| K[Keycloak :8080]
    B -->|Bearer access token| A[FastAPI :8000]
    A -->|Validate signature via JWKS| K
    A -->|documents only| D[(app_db)]
    K -->|identity data only| I[(keycloak_db)]
    K -->|reset email| M[Mailpit :8025]
    D --- X[MySQL 8.4]
    I --- X
```

The browser keeps Keycloak tokens in the adapter's memory; it does not use `localStorage` or a custom login form. FastAPI validates the JWT signature, issuer, audience, expiry, and required claims, then independently checks realm roles.

## Start

Requirements: Docker Engine with Compose v2 and approximately 2 GB of free memory.

```bash
cp .env.example .env
# Edit every value beginning with "change-this". Use URL-safe letters, digits,
# hyphens, and underscores for this local demo's database passwords.
docker compose up --build
```

Open:

- Portal: `http://localhost:8000`
- Keycloak Admin Console: `http://localhost:8080/admin/`
- Mailpit test inbox: `http://localhost:8025`

MySQL is reachable only inside the Compose network. The three published demonstration ports bind to loopback, not every host interface. On first start, allow about a minute for MySQL, realm import, and FastAPI startup. `docker compose ps` should eventually show MySQL and the API as healthy.

Before recovery-code testing, complete the short, exact manual flow setting in [keycloak/README.md](keycloak/README.md). That document also explains account creation, role assignment, authenticator enrollment, password recovery, lost-authenticator recovery, and administrator-assisted recovery. No demo users or real credentials are stored in the repository.

## API

| Method | Endpoint | Roles |
| --- | --- | --- |
| `GET` | `/api/documents` | Viewer, Editor, Admin |
| `GET` | `/api/documents/{id}` | Viewer, Editor, Admin |
| `POST` | `/api/documents` | Editor, Admin |

Uploads are limited to 5 MiB by default. Only non-empty TXT files and PDF files beginning with the PDF signature are accepted. The original basename, content, owner `sub`, and upload time are stored in `app_db.documents`.

### curl examples

In a browser, log in and inspect the in-memory access token only for an authorized local demonstration. Put it in a shell variable without committing or sharing it:

```bash
export ACCESS_TOKEN='paste-short-lived-access-token-here'
curl -i http://localhost:8000/api/documents
curl -i -H "Authorization: Bearer $ACCESS_TOKEN" http://localhost:8000/api/documents
curl -i -H "Authorization: Bearer $ACCESS_TOKEN" \
  -F "file=@./example.txt;type=text/plain" \
  http://localhost:8000/api/documents
curl -OJ -H "Authorization: Bearer $ACCESS_TOKEN" \
  http://localhost:8000/api/documents/1
```

The first request should return 401. An upload with a Viewer token should return 403. Do not use the OAuth password grant to obtain test tokens: direct access grants are intentionally disabled because the application uses browser Authorization Code Flow with PKCE and MFA.

## Automated tests

The tests use an in-memory SQLite database and locally generated RSA key; they do not weaken or contact the running Keycloak instance.

```bash
docker compose run --rm --no-deps api python -m pytest -q backend/tests
```

They cover missing, malformed, and expired JWTs; Viewer upload denial; Editor upload; Viewer list/download; unsupported files; and authenticated users without an application role. Login, TOTP, email delivery, and recovery codes cross a real browser/Keycloak boundary and are tested manually below.

## Demonstration checklist

1. Create Viewer, Editor, and Admin users as described in `keycloak/README.md`.
2. Log in as each user, complete password setup, scan the TOTP QR code, and save recovery codes.
3. Prove that a wrong password, missing TOTP, and wrong TOTP fail; prove the correct password plus TOTP succeeds.
4. Prove Viewer can list/download but receives 403 for a direct upload API call.
5. Prove Editor can upload TXT/PDF and Viewer can retrieve it.
6. Use **Forgot Password?**, read the message in Mailpit, reset the password, and prove MFA is still required.
7. Use the requested recovery code through **Try another way**. Sign out and prove the same code is rejected, then re-enroll a new authenticator.
8. Confirm a Viewer cannot enter the secure-access realm Admin Console; confirm the Admin role can.

### Authorized local Nmap check

Only scan a machine you own or have explicit permission to test. With the stack running:

```bash
nmap -sT -sV -Pn -p 1-10000 127.0.0.1
```

Expected project listeners are 8000 (FastAPI), 8080 (Keycloak), and 8025 (Mailpit). MySQL 3306 should not be published. Other results may belong to unrelated software on the host; compare against `docker compose ps` and do not assume they are part of this project.

## Security review

- **JWT validation:** FastAPI uses Keycloak JWKS but separately pins RS256, the browser-visible issuer, the public-client audience, expiration, and required claims. The internal JWKS URL solves the Docker-hostname mismatch without accepting the wrong issuer.
- **MFA and recovery:** Keycloak generates, stores, and verifies TOTP and single-use recovery codes. Password reset does not delete MFA. Recovery-code flow activation must be verified manually after realm import.
- **RBAC:** UI disabling is only a convenience. Every API route checks trusted token roles; missing authentication returns 401 and insufficient roles return 403.
- **Tokens:** The JavaScript adapter uses Authorization Code Flow with S256 PKCE and holds tokens in memory. Tokens are refreshed shortly before API calls and are not persisted in browser storage.
- **Credentials and data:** Keycloak and the app have separate MySQL databases and users. FastAPI has no credential table. Uploaded binary data is size/type restricted, but this demo has no malware scanning or at-rest encryption.
- **Deployment limits:** `start-dev`, loopback HTTP, bootstrap environment secrets, Mailpit, and broad Admin privileges are suitable only for a local demonstration. Production requires TLS, a reverse proxy, secret management, backups, hardened Keycloak settings, malware scanning, audit logging, CSRF/origin review, rate limiting, encrypted storage, and operational monitoring.
