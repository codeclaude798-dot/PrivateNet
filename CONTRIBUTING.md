# Contributing to PrivateNet

Thanks for considering a contribution. PrivateNet is an early-alpha open-source project; clear bug reports and careful documentation improvements are especially valuable.

## Before opening an issue

- Search existing issues and discussions.
- Include your operating system, Python and Node versions, and the commit you tested.
- Include exact steps to reproduce and expected versus actual behavior.
- Redact usernames, public IPs, tokens, passwords, private keys, and personal data from logs.

Never open an issue containing a real `.env`, database, WireGuard config, private key, access token, or production log.

## Development setup

Follow the local setup in [README.md](README.md). Run backend tests and dashboard checks before submitting changes:

```bash
python -m pytest -q
cd dashboard
npm ci
npm run lint
npm run build
```

## Pull requests

- Keep changes focused and explain the problem being solved.
- Add or update tests for behavior changes.
- Update documentation and examples when commands or configuration change.
- Avoid adding new paid services or mandatory cloud dependencies.
- Do not introduce telemetry, analytics, external account requirements, or network callbacks without explicit documentation and maintainer review.
- Never commit secrets, generated databases, dependency folders, build output, or local environment files.
- Describe any platform-specific testing that you could not perform.

## Security-sensitive changes

Authentication, authorization, cryptography, WireGuard configuration, subprocess execution, firewall rules, and privilege escalation require extra care. Explain the threat model and tests in the pull request. Do not claim a security fix is verified unless it was actually tested.
