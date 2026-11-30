# PrivateNet — Release Engineering & Reproducible Build Guide

This document details the build, packaging, verification, and release procedures for **PrivateNet v1.0.0**.

---

## 1. Versioning Policy

PrivateNet follows **Semantic Versioning (SemVer 2.0.0)** (`MAJOR.MINOR.PATCH`):
- `MAJOR`: Breaking architectural changes or incompatible API schema migrations.
- `MINOR`: New features (e.g. multi-gateway support, TOTP 2FA) backward-compatible with existing clients.
- `PATCH`: Bug fixes, security remediations, and performance improvements.

---

## 2. Reproducible Build Procedures

### 2.1 Backend Build & Package Verification
```powershell
cd PrivateNet\backend

# Verify dependencies and clean environment
python -m pip install --upgrade pip build wheel

# Run test suite
python -m pytest ..\tests -v

# Verify database migrations up-to-date
alembic check
```

### 2.2 Web Dashboard Production Build
```bash
cd PrivateNet/dashboard

# Clean installation
npm ci || npm install

# Type check and build static production bundle
npm run build
```
Static assets are generated into `PrivateNet/dashboard/dist/`.

### 2.3 Windows Desktop Application Executable Packaging
To compile the PySide6 desktop client into a standalone Windows binary:
```powershell
cd PrivateNet\desktop
python -m pip install pyinstaller

pyinstaller --noconfirm --onedir --windowed `
  --name "PrivateNet" `
  --icon "assets\icon.ico" `
  --add-data "ui;ui" `
  --add-data "services;services" `
  main.py
```
Compiled output is located in `PrivateNet\desktop\dist\PrivateNet\`.

### 2.4 Docker Full-Stack Container Build
```bash
cd PrivateNet/deployment

# Build images
docker-compose build --no-cache

# Run test container stack
docker-compose up -d
docker-compose ps
```

---

## 3. Release Artifact Verification & Signing

Before publishing binaries:
1. Generate SHA-256 checksums:
   ```powershell
   Get-FileHash -Algorithm SHA256 .\dist\PrivateNet.zip | Out-File SHA256SUMS
   ```
2. Sign with GPG / Authenticode:
   ```powershell
   signtool sign /tr http://timestamp.digicert.com /td sha256 /fd sha256 /a ".\dist\PrivateNet\PrivateNet.exe"
   ```

---

## 4. Release Checklist Verification
Refer to [RELEASE_CHECKLIST.md](../RELEASE_CHECKLIST.md) for pre-flight sign-off.
