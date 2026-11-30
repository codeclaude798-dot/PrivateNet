# PrivateNet — Ubuntu Server Installation & Hardening Guide

This guide covers deploying the **PrivateNet WireGuard Gateway, FastAPI Management Backend, and React Dashboard** on an Ubuntu home server.

---

## 1. System Requirements

- **Operating System**: Ubuntu 22.04 LTS or Ubuntu 24.04 LTS (x86_64 or aarch64)
- **Kernel**: Linux 5.15+ with in-tree WireGuard module (`wireguard.ko`)
- **Memory**: Minimum 1 GB RAM (2 GB recommended)
- **Disk Space**: 10 GB free space
- **Network Ports**:
  - `51820/UDP` (WireGuard VPN Tunnel Gateway)
  - `80/TCP` & `443/TCP` (Web Dashboard & Management API via Nginx)
  - `22/TCP` (SSH Administration)

---

## 2. Automated Server Installation

Run the idempotent installer as `root`:

```bash
cd /opt
sudo git clone https://github.com/your-org/PrivateNet.git
cd PrivateNet/server

# Make scripts executable
sudo chmod +x install.sh configure.sh

# Run server installation
sudo ./install.sh
```

### What the installer does:
1. Validates Ubuntu 22.04+ and root privileges.
2. Installs `wireguard`, `wireguard-tools`, `python3.12`, `python3.12-venv`, and system dependencies.
3. Creates a dedicated, unprivileged system account: `privatenet`.
4. Generates initial WireGuard server keys with restricted `600` permissions.
5. Deploys a Python virtual environment in `/opt/privatenet/venv`.
6. Installs a least-privilege sudoers entry at `/etc/sudoers.d/privatenet` granting `NOPASSWD` **only** for `/usr/bin/wg` and `/usr/bin/wg-quick`.
7. Registers and starts the systemd service: `privatenet-backend.service`.

---

## 3. Interactive Network Configuration

Run the configuration wizard to configure endpoints and subnets:

```bash
sudo ./configure.sh
```

You will be prompted for:
- **WireGuard Listen Port**: (Default: `51820`)
- **VPN Subnet**: (Default: `10.8.0.0/24`)
- **Server VPN Gateway IP**: (Default: `10.8.0.1`)
- **Public Domain or IP**: (e.g. `vpn.myhome.duckdns.org:51820`)

The configuration is saved to `/etc/privatenet/config.env` with restricted `600` permissions.

---

## 4. Enabling IPv4 Forwarding & NAT Masquerade

For connected client devices to access the Internet through your Ubuntu home server, enable packet forwarding:

```bash
# Enable kernel forwarding permanently
echo "net.ipv4.ip_forward=1" | sudo tee /etc/sysctl.d/99-privatenet.conf
sudo sysctl --system

# Identify your WAN network interface (e.g. eth0, enp3s0)
ip route show default | awk '{print $5}'
```

### UFW Configuration
If using UFW, edit `/etc/ufw/before.rules` and prepend the following NAT table before the `*filter` line:

```ini
*nat
:POSTROUTING ACCEPT [0:0]
-A POSTROUTING -s 10.8.0.0/24 -o eth0 -j MASQUERADE
COMMIT
```

Set forward policy in `/etc/default/ufw`:
```ini
DEFAULT_FORWARD_POLICY="ACCEPT"
```

Allow required ports and reload:
```bash
sudo ufw allow 51820/udp comment "WireGuard VPN"
sudo ufw allow 80/tcp comment "HTTP Dashboard"
sudo ufw allow 443/tcp comment "HTTPS Dashboard"
sudo ufw reload
```

---

## 5. Systemd Service Management

Check backend status:
```bash
sudo systemctl status privatenet-backend.service
```

View live structured logs:
```bash
sudo journalctl -u privatenet-backend.service -f
```

Restart service:
```bash
sudo systemctl restart privatenet-backend.service
```

---

## 6. Uninstallation & Rollback

To completely uninstall PrivateNet from Ubuntu:

```bash
# Stop and disable systemd service
sudo systemctl stop privatenet-backend.service
sudo systemctl disable privatenet-backend.service
sudo rm -f /etc/systemd/system/privatenet-backend.service
sudo systemctl daemon-reload

# Remove sudoers rule
sudo rm -f /etc/sudoers.d/privatenet

# Remove application directory and user
sudo rm -rf /opt/privatenet /etc/privatenet
sudo userdel privatenet

# Stop WireGuard interface if active
sudo wg-quick down wg0
sudo rm -f /etc/wireguard/wg0.conf
```
