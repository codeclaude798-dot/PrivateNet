# PrivateNet — Security Architecture & Threat Model

This document outlines the security architecture, cryptographic safeguards, authentication controls, and threat mitigation strategies implemented in **PrivateNet**.

---

## 1. Zero-Trust Cryptographic Key Handling

### Principle of Local Key Generation
In WireGuard, the private key is the sole secret that authenticates a peer.
- **Rule**: Client private keys must **NEVER** leave the client workstation.
- PrivateNet's backend database (`devices` table) stores **only** the 32-byte WireGuard public key (encoded in standard 44-character base64).
- The REST API endpoints (`GET /api/devices`, `GET /api/devices/{id}`, `GET /api/devices/{id}/config`) **never** return private key material.
- Configuration templates downloaded from the API contain explicit placeholders instructing users to insert their locally generated private key.

---

## 2. Authentication & Credential Storage

### Password Hashing
- User passwords are encrypted using native **Bcrypt** with dynamic salt generation.
- Passwords are never stored in plaintext or logged in server telemetry.

### JWT Bearer Token Security
- API authentication uses signed JSON Web Tokens (JWT) adhering to RFC 7519.
- Tokens carry standard claims:
  - `sub`: Authenticated username
  - `exp`: Explicit expiration timestamp (default: 60 minutes)
  - `jti`: Unique UUID4 identifier used for token revocation tracking
- Cryptographic signature: HMAC-SHA256 (`HS256`) using a cryptographically random `SECRET_KEY`.

### Token Revocation & Session Termination (SEC-002)
To prevent reuse of stolen or stale access tokens:
- When a user logs out via the Web Dashboard or Desktop app (`POST /api/auth/logout`), the token's `jti` is inserted into the `token_blacklist` database table with its expiration timestamp.
- The `get_current_user` FastAPI dependency cross-references every inbound request against the revocation blacklist. Revoked tokens are immediately rejected with HTTP 401 Unauthorized.

### Rate Limiting & Brute-Force Protection (SEC-001)
- The authentication endpoint `POST /api/auth/token` is protected by `slowapi` rate limiting set to **10 requests per minute per IP address**.
- Exceeding the rate limit returns HTTP 429 Too Many Requests, mitigating dictionary and credential-stuffing attacks.

---

## 3. Least-Privilege Operating System Permissions

### Ubuntu Server Hardening (Phase 9.5)
- The FastAPI backend process runs as an unprivileged dedicated service account: `privatenet`.
- The process does **NOT** run as `root` and is **NOT** granted unrestricted `sudo` permissions.
- In `/etc/sudoers.d/privatenet`, permissions are locked down exclusively to two binaries:
  ```sudoers
  privatenet ALL=(ALL) NOPASSWD: /usr/bin/wg, /usr/bin/wg-quick
  ```
- The systemd unit file employs security sandboxing:
  - `PrivateTmp=yes`
  - `ProtectSystem=strict`
  - `NoNewPrivileges=no`
  - `ReadWritePaths=/opt/privatenet /etc/privatenet`

### Windows Workstation Hardening (Phase 9.4)
- Credential tokens are stored in the Windows Credential Manager via `keyring`, protected by the logged-in user's DPAPI master key.
- Desktop application operations communicate with the WireGuard service manager (`sc.exe`) through fixed argument vectors, avoiding arbitrary shell execution.

---

## 4. Input Validation & Injection Defenses

### Subprocess Execution Safety
- All WireGuard CLI commands in both Python backend and desktop applications execute using `asyncio.create_subprocess_exec` or `subprocess.run` with discrete argument lists:
  ```python
  # Safe execution: Shell=False is guaranteed
  proc = await asyncio.create_subprocess_exec("wg", "set", interface, "peer", public_key, ...)
  ```
- Shell expansion (`shell=True`) is strictly prohibited throughout the codebase.

### Strict Pydantic v2 Schema Validation
- Device names are validated with strict regex: `^[a-zA-Z0-9 _\-]{1,64}$`.
- WireGuard public keys are validated for exactly 44 characters, base64 character sets, and exact 32-byte decoded payloads.
- Subnet IPs are validated using Python's standard `ipaddress` module.

---

## 5. Audit Logging & Non-Repudiation

All administrative actions are written to the persistent `audit_logs` table:
- User login / logout events
- User creation and role assignments
- Peer device enrollments
- Peer device revocations and interface removals
- Client IP address and timestamp are captured for forensic traceability.
