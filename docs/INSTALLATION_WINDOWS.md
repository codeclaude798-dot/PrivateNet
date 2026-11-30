# PrivateNet — Windows Workstation Installation & Deployment Guide

This guide covers installing and deploying the **PrivateNet Windows Desktop Application** and configuring integration with the official **WireGuard for Windows** client.

---

## 1. System Requirements

- **Operating System**: Windows 10 (Build 19041+) or Windows 11 (64-bit)
- **Privileges**: Local Administrator (UAC required for tunnel installation and driver service configuration)
- **Networking**: Direct Internet or LAN route to the PrivateNet Ubuntu server (port 51820/UDP for VPN; port 8000/443 for API)
- **Software Dependencies**:
  - Python 3.12+ 64-bit
  - Official WireGuard for Windows (v0.5.3+)

---

## 2. Automated Installation via PowerShell

Open **PowerShell as Administrator** and run:

```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope Process
& ".\scripts\install_windows.ps1"
```

The script performs the following steps:
1. Verifies administrative elevation (UAC).
2. Installs the official WireGuard for Windows client via `winget` (or direct download with hash verification).
3. Installs Python dependencies (`PySide6`, `httpx`, `keyring`, `structlog`).
4. Generates a desktop shortcut for `PrivateNet`.
5. Prompts whether to register the application in Windows Task Scheduler for auto-start on user logon.

---

## 3. Manual Installation Step-by-Step

### Step 3.1: Install Official WireGuard for Windows
1. Download the installer from the official WireGuard site:
   [https://www.wireguard.com/install/](https://www.wireguard.com/install/)
2. Run `wireguard-installer.exe`. The default install path is:
   `C:\Program Files\WireGuard\wireguard.exe`

### Step 3.2: Install Desktop Client Python Environment
```powershell
# Navigate to the desktop directory
cd PrivateNet\desktop

# Install PySide6 and client dependencies
python -m pip install -r requirements.txt
```

### Step 3.3: Verify Keyring Credential Storage
PrivateNet utilizes the Windows Credential Manager via the `keyring` library to store access tokens securely:
```powershell
python -c "import keyring; keyring.set_password('PrivateNetTest', 'check', 'ok'); assert keyring.get_password('PrivateNetTest', 'check') == 'ok'; keyring.delete_password('PrivateNetTest', 'check'); print('Windows Credential Store OK')"
```

---

## 4. Connecting to the PrivateNet Gateway

1. **Launch PrivateNet**:
   ```powershell
   python PrivateNet\desktop\main.py
   ```
2. **Authenticate**:
   Enter the username and password created on the Ubuntu server (e.g. `admin` / your password).
3. **Register Device & Download Tunnel Config**:
   - Go to **Device Management** or the Web Dashboard at `http://<server-ip>:5173`.
   - Click **Add Device** and enter your computer's name (e.g. `Home-Workstation-Win11`).
   - Open WireGuard for Windows, click **Add Tunnel** > **Add empty tunnel...**, which generates a 32-byte public key (e.g. `44 base64 characters`).
   - Paste the public key into the enrollment form.
   - Click **Download Config** to get `privatenet.conf`.
4. **Import & Connect**:
   - In the PrivateNet Desktop application, go to **Settings**, browse to `privatenet.conf`, and click **Import Config**.
   - Click **Connect**. The desktop application signals WireGuard to start the tunnel service and validates `RUNNING` status.

---

## 5. Uninstallation Procedure

To cleanly remove PrivateNet from the Windows workstation:

1. **Remove WireGuard Tunnel**:
   ```powershell
   & "C:\Program Files\WireGuard\wireguard.exe" /uninstalltunnel privatenet
   ```
2. **Clear Stored Credentials**:
   ```powershell
   python -c "import keyring; keyring.delete_password('PrivateNet', 'jwt_token'); keyring.delete_password('PrivateNet', 'username')"
   ```
3. **Remove Python Environment & Shortcuts**:
   - Delete the desktop shortcut: `Remove-Item "$([Environment]::GetFolderPath('Desktop'))\PrivateNet.lnk"`
   - Remove the `PrivateNet` directory.
