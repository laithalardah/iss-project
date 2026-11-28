# Keycloak configuration

The realm is imported automatically from `realm-export.json` on the first start. Compose mounts it under Keycloak's required `<realm>-realm.json` import name. It creates the public `secure-access-frontend` client, the Viewer/Editor/Admin realm roles, an access-token audience mapper, SMTP settings for Mailpit, a five-minute access-token lifetime, password reset, brute-force protection, and mandatory `CONFIGURE_TOTP` enrollment for new accounts.

Keycloak skips startup imports when a realm with the same name already exists. To apply realm-file changes to an existing local installation, either make the matching change in the Admin Console or intentionally reset the demo data with `docker compose down -v` before restarting. The latter deletes all local identities and documents.

## One required manual recovery-code setting

Recovery authentication codes are available in Keycloak 26.8.2, but the execution requirement in the built-in browser flow is not a reliably portable realm-import setting. After first startup:

1. Sign in to `http://localhost:8080/admin/` with the bootstrap administrator.
2. Select the **secure-access** realm.
3. Open **Authentication → Flows → browser**.
4. Expand **Browser - Conditional 2FA**.
5. Change **Recovery Authentication Code Form** from **Disabled** to **Alternative**. Leave **OTP Form** as **Alternative**.
6. Open **Authentication → Required actions**. Confirm **Configure OTP** and **Recovery Authentication Codes** are enabled.
7. Open the action menu for **Configure OTP**, select **Configure**, and enable **Add recovery codes**. The container also sets the corresponding provider option, but verify it in the console before demonstrating recovery.

This produces an MFA step in which TOTP and a single-use recovery code are alternatives; a password alone is never sufficient.

## Account creation and roles

Create a user under **Users → Add user**, set a valid email address, then use **Credentials → Set password**. Keep **Temporary** enabled for a first-login password change. Under **Role mapping**, assign exactly one application role:

- Viewer: list and download.
- Editor: Viewer plus upload.
- Admin: Editor plus the `realm-management/realm-admin` composite, allowing access to the realm Admin Console.

Admin is intentionally powerful. Assign it only to an administrator account, never to an ordinary demo user.

On first login, the default Configure OTP action shows a QR code. Scan it with a compatible authenticator and enter the current six-digit code. Save the recovery codes shown afterward somewhere separate from the authenticator device.

## Recovery procedures

**Forgotten password:** On the Keycloak login page select **Forgot Password?**, enter the user's username or email, then open Mailpit at `http://localhost:8025`. Follow the reset link. Resetting a password does not remove TOTP, so the next login still requires TOTP or a valid recovery code.

**Lost authenticator, recovery codes available:** Enter username and password, choose **Try another way → Recovery Authentication Code**, and enter the specifically requested code. Keycloak consumes codes sequentially; retrying a consumed code is rejected. After login, visit `http://localhost:8080/realms/secure-access/account/#/security/signingin`, remove the lost OTP credential, configure a new authenticator, and regenerate recovery codes.

**Both authenticator and recovery codes lost:** An administrator must verify the person's identity using the university's approved out-of-band process. In **Users → the user → Credentials**, delete the OTP and recovery-code credentials, then add **Configure OTP** and **Recovery Authentication Codes** under **Required user actions**. Revoke active sessions. At next login the verified user must enroll a new authenticator and save new recovery codes. Never remove MFA solely because someone can access the password-reset email.
