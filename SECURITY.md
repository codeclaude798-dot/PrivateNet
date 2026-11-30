# Security Policy

PrivateNet is an early-alpha project. It has not undergone an independent security audit or penetration test. Do not rely on it for sensitive, regulated, or business-critical traffic.

## Supported versions

Security fixes are currently accepted for the latest code on the default branch. There are no formal stable releases yet.

## Reporting a vulnerability

Please do not publish exploitable vulnerabilities, credentials, private keys, or personal data in a public issue.

Use GitHub's **Report a vulnerability** feature (private vulnerability reporting) if it is enabled for this repository. If it is not enabled, contact the repository maintainer privately using the contact method listed on the GitHub profile.

Include:
- A concise description and impact.
- Affected version/commit and component.
- Reproduction steps or a proof of concept that does not access other people's systems.
- Any suggested mitigation.

Please allow maintainers reasonable time to investigate and prepare a fix before public disclosure.

## Security expectations

- Never commit `.env` files, passwords, access tokens, WireGuard private keys, client tunnel profiles, database files, or real server configuration.
- Generate a unique, strong `SECRET_KEY` for every deployment.
- Change the bootstrap administrator password immediately.
- Keep the management API bound to localhost during local development.
- Use HTTPS and firewall restrictions before remote access.
- Do not run server scripts unless you have reviewed them and understand the privileges they request.
- Keep dependencies and the host operating system updated.

A green test suite is not a security certification. Real VPN use requires review and testing on the actual target Linux host and network.
