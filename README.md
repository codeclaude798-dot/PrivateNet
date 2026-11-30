# PrivateNet

**A self-hosted WireGuard VPN management project â€” free and open source.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Backend: FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688.svg)]()
[![Frontend: React](https://img.shields.io/badge/Frontend-React%20%2B%20TypeScript-61DAFB.svg)]()
[![VPN: WireGuard](https://img.shields.io/badge/VPN-WireGuard-red.svg)]()

> **Project status: early alpha / active development.** The local management dashboard and API can be run without paying for hosting. Real VPN traffic requires a separately configured, reachable WireGuard gateway. The current development mode uses simulated VPN status and telemetry; it is not a functioning VPN tunnel.

PrivateNet is intended to make it easier to manage a self-hosted WireGuard network through a web dashboard, a FastAPI backend, and an optional Windows desktop client.

## What works today

- React + TypeScript web dashboard.
- FastAPI management API and SQLite database.
- Authentication and device-management API flows.
- Development mode for trying the interface without a VPN server.
- WireGuard integration code and Ubuntu server setup scripts (real-hardware use still needs end-to-end validation).
- Automated backend tests and frontend lint/build checks.

## What is not ready yet

- A turnkey VPN service that works immediately after cloning.
- Real public VPN gateway hosting or relay service.
- Production-grade multi-tenant hosting, external security certification, or a completed independent penetration test.
- Guaranteed support for every router, ISP, firewall, or CGNAT configuration.

Do not use this alpha release to protect sensitive or business-critical traffic. Do not expose the development API directly to the public internet.

## Cost

**The source code is free under the MIT License.** Local development does not require a paid subscription, cloud account, domain, or VPS. You do need a computer and internet access to download dependencies.

Running a real VPN gateway may be free if you already have a suitable always-on Linux computer and internet connection. Electricity, hardware, ISP service, a public IP, or optional hosting may still cost money. PrivateNet does not provide free VPN servers or free internet access.

## Architecture

- `backend/` â€” FastAPI API, authentication, database models, device and WireGuard services.
- `dashboard/` â€” React, TypeScript, and Vite web interface.
- `desktop/` â€” optional PySide6 Windows desktop client.
- `server/` â€” Ubuntu WireGuard installation/configuration scripts and templates.
- `deployment/` â€” Docker Compose and Nginx examples.
- `scripts/` â€” local diagnostics and installation helpers.
- `tests/` â€” backend unit and integration tests.
- `docs/` â€” installation, networking, security, backup, and troubleshooting guides.

## Run locally on Windows (development/demo mode)

### Prerequisites

- Windows 10/11, macOS, or Linux.
- Python 3.12 or newer.
- Node.js 20 or newer (includes npm).
- Git.

No administrator rights or WireGuard installation is needed just to run the dashboard in demo mode.

### 1. Get the source

```powershell
git clone <YOUR-REPOSITORY-URL>
cd PrivateNet
```

### 2. Start the backend

Open PowerShell in the project directory:

```powershell
cd backend
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt

# Local demo settings only. Do not use these settings for an internet-facing deployment.
$env:DEV_MODE = "true"
$env:ADMIN_PASSWORD = Read-Host "Choose a local admin password"
$env:SECRET_KEY = python -c "import secrets; print(secrets.token_hex(32))"

alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Keep this terminal open. API docs: http://127.0.0.1:8000/api/docs

### 3. Start the dashboard

Open a second PowerShell window in the project directory:

```powershell
cd dashboard
npm.cmd ci
npm.cmd run dev
```

Open http://127.0.0.1:5173

If the dashboard cannot reach the API, check its API URL setting and use `http://127.0.0.1:8000`.

### 4. Run tests

From the project root, with the backend virtual environment activated:

```powershell
python -m pytest -q
```

For the dashboard:

```powershell
cd dashboard
npm.cmd ci
npm.cmd run lint
npm.cmd run build
```

## Linux / macOS local development

Backend:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export DEV_MODE=true
export ADMIN_PASSWORD="$(python -c 'import getpass; print(getpass.getpass("Local admin password: "))')"
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Dashboard in another terminal:

```bash
cd dashboard
npm ci
npm run dev
```

Then visit http://127.0.0.1:5173.

## Run a real WireGuard gateway

A real VPN requires a Linux host that you control, WireGuard installed and configured, a reachable UDP endpoint, firewall rules, IP forwarding/NAT, and correctly provisioned peers. Start with:

- [Ubuntu installation](docs/INSTALLATION_UBUNTU.md)
- [Networking and CGNAT](docs/NETWORKING.md)
- [Security guidance](docs/SECURITY.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)

Do not set `DEV_MODE=false` until production secrets, HTTPS, access controls, firewall policy, backups, and real WireGuard connectivity have been configured and tested. Never publish a WireGuard private key, database, real `.env` file, or client tunnel configuration.

## Documentation

- [Windows installation](docs/INSTALLATION_WINDOWS.md)
- [Ubuntu installation](docs/INSTALLATION_UBUNTU.md)
- [Networking](docs/NETWORKING.md)
- [Security](docs/SECURITY.md)
- [Backup and restore](docs/BACKUP_RESTORE.md)
- [Troubleshooting](docs/TROUBLESHOOTING.md)
- [Development status](DEVELOPMENT_STATUS.md)
- [Changelog](CHANGELOG.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## Contributing

Issues, bug reports, documentation improvements, and pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first. Please do not post secrets, private keys, public IPs, or sensitive logs in issues.

## License

PrivateNet is distributed under the [MIT License](LICENSE). WireGuard is a separate project and retains its own license and trademarks. Third-party dependencies retain their respective licenses.

## One-command Windows demo setup

After cloning the repository, open PowerShell in the project root and run:

```powershell
Set-ExecutionPolicy -Scope Process RemoteSigned
.\scripts\start_local.ps1
```

The launcher creates a local Python environment, installs dependencies, asks you to choose a local administrator password, applies database migrations, and opens separate backend and dashboard terminals. Both services bind to localhost only. This is demo mode with simulated VPN telemetry; it does not create a real VPN tunnel.



