# PrivateNet — Troubleshooting & Diagnostic Guide

This guide covers common operational, networking, and authentication issues encountered when deploying or operating PrivateNet.

---

## 1. Quick Diagnostic Checklist

Always run the automated diagnostics utility first:

```powershell
# Windows
python scripts\health_check.py --api-url http://localhost:8000 --db-path privatenet.db

# Linux
python3 scripts/health_check.py --api-url http://localhost:8000 --db-path /opt/privatenet/backend/privatenet.db
```

---

## 2. WireGuard Gateway Issues (Ubuntu Server)

### Problem: `RTNETLINK answers: Operation not permitted`
- **Cause**: User lacks `CAP_NET_ADMIN` privileges to configure network interfaces.
- **Solution**: Verify sudoers rule exists at `/etc/sudoers.d/privatenet` or run the systemd service with `AmbientCapabilities=CAP_NET_ADMIN`.

### Problem: `Address already in use` (Port 51820)
- **Cause**: Another service or an existing WireGuard interface is bound to UDP port 51820.
- **Diagnostics**:
  ```bash
  sudo ss -ulpn | grep 51820
  ```
- **Solution**: Stop conflicting interfaces (`sudo wg-quick down wg0`) or change the listen port in `/etc/privatenet/config.env` and restart `privatenet-backend`.

### Problem: Server shows handshake timestamp 0 / "Never"
- **Cause**: The client's initial handshake packet did not reach the server.
- **Checks**:
  1. Verify UDP port 51820 is open in server firewall: `sudo ufw status`.
  2. Verify home router forwards UDP 51820 to the server's private LAN IP.
  3. Verify public IP has not changed (check Dynamic DNS).

---

## 3. Client Workstation Issues (Windows)

### Problem: Tunnel reports "Connected" but no Internet access
- **Cause**: IPv4 forwarding is disabled on the server, or NAT masquerade rule is missing.
- **Solution on Ubuntu server**:
  ```bash
  # Check forwarding
  sysctl net.ipv4.ip_forward
  # If 0, enable:
  sudo sysctl -w net.ipv4.ip_forward=1

  # Check NAT masquerade rule
  sudo iptables -t nat -L POSTROUTING -v -n
  ```

### Problem: Slow speeds, packet loss, or TLS connections freeze
- **Cause**: Path MTU black hole (packet fragmentation dropped along the route).
- **Solution**: Reduce client MTU from `1420` to `1360` in the client `.conf` file:
  ```ini
  [Interface]
  MTU = 1360
  ```

### Problem: Desktop client prompts for UAC elevation every start
- **Cause**: WireGuard tunnel service installation and network adapter creation in Windows require administrative tokens.
- **Solution**: Configure the scheduled task via `scripts/install_windows.ps1` to run with elevated privileges on logon without an interactive UAC prompt.

---

## 4. Authentication & API Issues

### Problem: `HTTP 401 Unauthorized: Token has been revoked`
- **Cause**: The token was invalidated via `POST /api/auth/logout`.
- **Solution**: Log in again via `POST /api/auth/token` or sign in through the desktop/web interface to obtain a fresh JWT token.

### Problem: `HTTP 429 Too Many Requests`
- **Cause**: Rate limit exceeded (more than 10 login attempts per minute from the same IP address).
- **Solution**: Wait 60 seconds before re-attempting authentication.

---

## 5. Useful Debugging Commands

```bash
# View live WireGuard interface dump (Linux)
sudo wg show wg0 dump

# Check systemd journal logs (Linux)
sudo journalctl -u privatenet-backend.service -n 100 -f

# Check Windows WireGuard tunnel service status (Windows)
sc query WireGuardTunnel$privatenet

# View Windows WireGuard log
type "C:\Program Files\WireGuard\Data\Configurations\privatenet.log"
```
