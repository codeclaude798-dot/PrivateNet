# Changelog

Notable changes to PrivateNet are recorded here. This project is in early alpha; version labels describe repository milestones, not production certification.

## [0.1.0-alpha] - 2026-11-30

### Added
- Initial public-source preparation for the FastAPI backend, React/TypeScript dashboard, optional Windows desktop client, and Ubuntu WireGuard setup assets.
- MIT license and free local development instructions.
- Windows local-demo launcher with locally chosen admin password and randomly generated development secret.
- Contribution guide, code of conduct, and security reporting policy.
- GitHub Actions workflow for backend tests and dashboard lint/build checks.
- Expanded ignore rules for local databases, environment files, WireGuard private keys, tunnel profiles, build output, and dependencies.

### Verified in the local development environment
- Backend automated tests: 40 passed.
- Dashboard ESLint: passed.
- Dashboard TypeScript/Vite production build: passed.
- Windows PowerShell launcher syntax: passed.

### Known limitations
- Development mode reports simulated WireGuard status and traffic.
- No reachable VPN gateway was configured or tested end-to-end for this alpha milestone.
- No independent security audit or penetration test has been completed.
- Not approved for production or sensitive traffic.

## Earlier development history

Earlier implementation work added the FastAPI API, SQLAlchemy/SQLite persistence, React dashboard, Windows desktop client, WireGuard service abstractions, Ubuntu installation scripts, and automated tests. The development history is summarized in [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md).
