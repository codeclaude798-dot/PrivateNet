# PrivateNet — Alpha Release Checklist

**Target**: Public source-code alpha (not a production VPN release)  
**Date reviewed**: 30 November 2026

## Verified for this source snapshot

- [x] Backend unit and integration tests: 40 passed locally.
- [x] Dashboard ESLint: passed locally.
- [x] Dashboard TypeScript/Vite build: passed locally.
- [x] Windows local launcher PowerShell syntax parsed successfully.
- [x] MIT license is present.
- [x] README explains free local setup and the difference between demo mode and real VPN operation.
- [x] Contribution and security-reporting guidance added.
- [x] GitHub Actions workflow added for backend tests and dashboard checks.
- [x] Local SQLite database, dependency folders, build output, environment files, and WireGuard private-key files are excluded by ignore rules.
- [x] Initial source scan found no private-key headers or common API-token patterns in scanned text files.

## Required before publishing the public repository

- [ ] Complete a human review of all staged files and third-party license obligations.
- [ ] Run a dedicated secret scanner over the exact commit to be published.
- [ ] Confirm no real user data, logs, database files, or server/client credentials are included.
- [ ] Create the public GitHub repository and push the reviewed commit.
- [ ] Confirm the GitHub Actions workflow passes on GitHub.

## Required before a real VPN deployment

- [ ] Test real WireGuard peer creation, tunnel establishment, traffic accounting, and revocation on supported Linux hardware.
- [ ] Validate firewall, forwarding, NAT, DNS, MTU, IPv6, and CGNAT behavior.
- [ ] Review authentication, authorization, session revocation, rate limiting, CORS, HTTPS, and secret management.
- [ ] Validate installation scripts and systemd privilege boundaries on a clean supported Ubuntu host.
- [ ] Test backup and restore, restart recovery, multiple concurrent clients, and failure handling.
- [ ] Obtain an independent security review / penetration test.
- [ ] Complete privacy, logging, support, and operational documentation.

## Release decision

**Status: PUBLIC SOURCE ALPHA PREPARATION ONLY.**

This checklist is not an audit report or production approval. Passing automated tests does not establish that the software is secure or that real VPN traffic works. Do not advertise this milestone as a production-ready VPN service.
