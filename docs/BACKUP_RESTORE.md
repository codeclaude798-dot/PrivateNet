# PrivateNet — Backup, Disaster Recovery & Restoration Guide

This document describes procedures for backing up and restoring the **PrivateNet** database, cryptographic key configurations, and system parameters.

---

## 1. What Needs to Be Backed Up

To fully restore a PrivateNet server, preserve the following files:

| Component | Path | Description |
|---|---|---|
| **Database** | `/opt/privatenet/backend/privatenet.db` | SQLite database (Users, registered devices, audit logs) |
| **Server Keys** | `/etc/wireguard/wg0.conf` | WireGuard server interface configuration & private key |
| **Server Config** | `/etc/privatenet/config.env` | API secrets, subnets, listen ports |
| **Sudoers Rule** | `/etc/sudoers.d/privatenet` | Least-privilege sudo rule |

---

## 2. Automated Hot Database Backup

SQLite databases should not be copied with standard `cp` while transactions may be writing to WAL files. Use SQLite's safe online backup API:

```bash
# Create safe hot backup of SQLite database
sqlite3 /opt/privatenet/backend/privatenet.db ".backup '/opt/privatenet/backups/privatenet_$(date +%Y%m%d_%H%M%S).db'"
```

---

## 3. Full Server Backup Script

Create `/usr/local/bin/privatenet-backup.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/privatenet"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
ARCHIVE="${BACKUP_DIR}/privatenet_backup_${TIMESTAMP}.tar.gz"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

# 1. Hot backup SQLite database
TMP_DB=$(mktemp)
sqlite3 /opt/privatenet/backend/privatenet.db ".backup '${TMP_DB}'"

# 2. Archive config files and database snapshot
tar -czf "${ARCHIVE}" \
    -C /etc wireguard/wg0.conf privatenet/config.env sudoers.d/privatenet \
    -C "$(dirname "${TMP_DB}")" "$(basename "${TMP_DB}")"

# Secure permissions on backup archive
chmod 600 "${ARCHIVE}"
rm -f "${TMP_DB}"

# 3. Retain last 14 daily backups
find "${BACKUP_DIR}" -name "privatenet_backup_*.tar.gz" -mtime +14 -delete

echo "PrivateNet backup created successfully: ${ARCHIVE}"
```

Make executable and register in crontab:
```bash
sudo chmod +x /usr/local/bin/privatenet-backup.sh
# Run daily at 03:00 AM
(crontab -l 2>/dev/null; echo "0 3 * * * /usr/local/bin/privatenet-backup.sh") | sudo crontab -
```

---

## 4. Disaster Recovery & Restoration Procedure

To restore PrivateNet onto a fresh Ubuntu server:

### Step 1: Install Dependencies
Run the standard installer to set up the system user and Python virtualenv:
```bash
sudo ./PrivateNet/server/install.sh
```

### Step 2: Stop Services During Restore
```bash
sudo systemctl stop privatenet-backend.service
sudo wg-quick down wg0 || true
```

### Step 3: Extract Backup Archive
```bash
sudo tar -xzf /path/to/privatenet_backup_YYYYMMDD_HHMMSS.tar.gz -C /etc/

# Restore database
sudo cp /path/to/extracted_db /opt/privatenet/backend/privatenet.db
sudo chown privatenet:privatenet /opt/privatenet/backend/privatenet.db
sudo chmod 600 /opt/privatenet/backend/privatenet.db
```

### Step 4: Verify and Start Services
```bash
# Verify WireGuard starts
sudo wg-quick up wg0
sudo wg show wg0

# Start backend
sudo systemctl start privatenet-backend.service
sudo systemctl status privatenet-backend.service

# Run health check
python3 /opt/privatenet/backend/../scripts/health_check.py
```
