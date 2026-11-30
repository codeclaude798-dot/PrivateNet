# PrivateNet Security Review Notes

**Status: internal development notes — not an independent security audit.**

This document records engineering review topics and historical remediation work. It must not be interpreted as a certification, penetration-test report, or guarantee that the software is secure.

## Current release posture

PrivateNet is an early-alpha project. The local development mode intentionally simulates WireGuard state and traffic metrics. The real WireGuard data plane has not been validated end-to-end on a supported public Linux gateway in this development environment.

The project has not completed:
- An independent source-code security audit.
- A penetration test.
- Multi-user isolation testing on a deployed public instance.
- External exposure testing with HTTPS, firewall rules, and production secrets.
- Reliability testing across real client networks, routers, and CGNAT configurations.

## Required checks before any internet-facing deployment

1. Set `DEV_MODE=false` and provide a unique random `SECRET_KEY` of at least 32 characters.
2. Replace the bootstrap administrator password and verify password-change and token-revocation behavior.
3. Configure HTTPS, restrictive CORS, firewall rules, and non-public management access.
4. Confirm authorization on every user/device endpoint.
5. Confirm private WireGuard keys are generated and retained client-side only.
6. Validate command execution, file permissions, systemd sandboxing, and narrowly scoped privileges on the target Linux host.
7. Back up and restore the database; verify logs do not disclose secrets.
8. Run dependency and secret scanning, then test real tunnel establishment and revocation.
9. Obtain an independent review before handling sensitive user traffic.

## Historical findings

Earlier development notes tracked authentication rate limiting, token revocation, production secret validation, per-user device listing, password rotation, tunnel-state verification, API route consistency, and least-privilege WireGuard execution. These notes describe intended fixes and prior test work; maintainers must re-verify them against the current commit before release.

## Reporting

Use the private reporting instructions in [SECURITY.md](SECURITY.md). Never submit actual private keys, credentials, or customer traffic data.
