#!/usr/bin/env bash
# PrivateNet - Server Installation Script
# Supports Ubuntu 22.04+
# Run as root: sudo bash install.sh
set -euo pipefail

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
PRIVATENET_USER="privatenet"
PRIVATENET_HOME="/opt/privatenet"
VENV_DIR="${PRIVATENET_HOME}/venv"
BACKEND_DIR="${PRIVATENET_HOME}/backend"
SERVICE_NAME="privatenet-backend"
WG_CONF="/etc/wireguard/wg0.conf"
PRIVATENET_CONFIG_DIR="/etc/privatenet"
LOG_FILE="/var/log/privatenet-install.log"

# ---------------------------------------------------------------------------
# Logging helpers
# ---------------------------------------------------------------------------
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
RESET='\033[0m'

log_info()  { echo -e "${GREEN}[INFO]${RESET}  $(date '+%H:%M:%S') $*" | tee -a "${LOG_FILE}"; }
log_warn()  { echo -e "${YELLOW}[WARN]${RESET}  $(date '+%H:%M:%S') $*" | tee -a "${LOG_FILE}"; }
log_error() { echo -e "${RED}[ERROR]${RESET} $(date '+%H:%M:%S') $*" | tee -a "${LOG_FILE}"; }
log_step()  { echo -e "\n${CYAN}[STEP]${RESET}  ======== $* ========" | tee -a "${LOG_FILE}"; }

# ---------------------------------------------------------------------------
# check_root
# Abort with a clear message if not running as root.
# ---------------------------------------------------------------------------
check_root() {
    if [[ "${EUID}" -ne 0 ]]; then
        log_error "This script must be run as root (sudo bash install.sh)."
        exit 1
    fi
    log_info "Running as root - OK"
}

# ---------------------------------------------------------------------------
# check_ubuntu
# Verify we are on Ubuntu 22.04 or later.
# ---------------------------------------------------------------------------
check_ubuntu() {
    if ! command -v lsb_release &>/dev/null; then
        log_error "lsb_release not found. This script requires Ubuntu 22.04+."
        exit 1
    fi
    local distro version
    distro=$(lsb_release -si)
    version=$(lsb_release -sr)
    if [[ "${distro}" != "Ubuntu" ]]; then
        log_error "Unsupported distro: ${distro}. Ubuntu 22.04+ is required."
        exit 1
    fi
    local major
    major=$(echo "${version}" | cut -d. -f1)
    if [[ "${major}" -lt 22 ]]; then
        log_error "Ubuntu ${version} detected. Ubuntu 22.04+ is required."
        exit 1
    fi
    log_info "Ubuntu ${version} detected - OK"
}

# ---------------------------------------------------------------------------
# backup_file <path>
# Creates a timestamped backup of a file before modifying it.
# ---------------------------------------------------------------------------
backup_file() {
    local path="$1"
    if [[ -f "${path}" ]]; then
        local backup_path="${path}.privatenet.bak.$(date '+%Y%m%d%H%M%S')"
        cp -p "${path}" "${backup_path}"
        log_info "Backed up ${path} → ${backup_path}"
    fi
}

# ---------------------------------------------------------------------------
# install_wireguard
# Idempotent: skips if wg binary already present.
# ---------------------------------------------------------------------------
install_wireguard() {
    log_step "Installing WireGuard"
    if command -v wg &>/dev/null; then
        log_info "WireGuard already installed ($(wg --version 2>&1 | head -1)). Skipping."
        return
    fi
    apt-get update -qq
    apt-get install -y wireguard wireguard-tools
    log_info "WireGuard installed successfully."
}

# ---------------------------------------------------------------------------
# install_python
# Ensures python3.12, pip, and venv module are available.
# ---------------------------------------------------------------------------
install_python() {
    log_step "Installing Python 3.12"
    if python3.12 --version &>/dev/null; then
        log_info "Python $(python3.12 --version) already installed. Skipping."
    else
        apt-get update -qq
        apt-get install -y software-properties-common
        add-apt-repository -y ppa:deadsnakes/ppa
        apt-get update -qq
        apt-get install -y python3.12 python3.12-venv python3.12-dev
        log_info "Python 3.12 installed."
    fi

    # Ensure pip is available for python3.12
    if ! python3.12 -m pip --version &>/dev/null; then
        curl -sS https://bootstrap.pypa.io/get-pip.py | python3.12
        log_info "pip installed for python3.12."
    else
        log_info "pip for python3.12 already available."
    fi
}

# ---------------------------------------------------------------------------
# install_docker
# Idempotent: skips if docker daemon is already running.
# ---------------------------------------------------------------------------
install_docker() {
    log_step "Installing Docker"
    if command -v docker &>/dev/null && docker info &>/dev/null 2>&1; then
        log_info "Docker already installed and running ($(docker --version)). Skipping."
        return
    fi
    apt-get update -qq
    apt-get install -y ca-certificates curl gnupg lsb-release

    local keyring="/etc/apt/keyrings/docker.gpg"
    mkdir -p /etc/apt/keyrings
    if [[ ! -f "${keyring}" ]]; then
        curl -fsSL https://download.docker.com/linux/ubuntu/gpg | \
            gpg --dearmor -o "${keyring}"
        chmod a+r "${keyring}"
    fi

    local source_file="/etc/apt/sources.list.d/docker.list"
    if [[ ! -f "${source_file}" ]]; then
        echo \
            "deb [arch=$(dpkg --print-architecture) signed-by=${keyring}] \
https://download.docker.com/linux/ubuntu \
$(lsb_release -cs) stable" | tee "${source_file}" > /dev/null
    fi

    apt-get update -qq
    apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
    systemctl enable --now docker
    log_info "Docker installed and started."
}

# ---------------------------------------------------------------------------
# create_privatenet_user
# Creates a 'privatenet' system user if it does not already exist.
# ---------------------------------------------------------------------------
create_privatenet_user() {
    log_step "Creating PrivateNet system user"
    if id -u "${PRIVATENET_USER}" &>/dev/null; then
        log_info "User '${PRIVATENET_USER}' already exists. Skipping."
        return
    fi
    useradd --system \
            --home-dir "${PRIVATENET_HOME}" \
            --create-home \
            --shell /usr/sbin/nologin \
            --comment "PrivateNet VPN Service" \
            "${PRIVATENET_USER}"
    log_info "System user '${PRIVATENET_USER}' created."
}

# ---------------------------------------------------------------------------
# configure_wireguard_server
# Only runs if /etc/wireguard/wg0.conf does NOT already exist.
# Generates a server keypair and writes an initial wg0.conf template.
# Does NOT enable IP forwarding - prints instructions instead.
# ---------------------------------------------------------------------------
configure_wireguard_server() {
    log_step "Configuring WireGuard Server"

    if [[ -f "${WG_CONF}" ]]; then
        log_info "${WG_CONF} already exists. Skipping key generation and config creation."
        return
    fi

    mkdir -p /etc/wireguard
    chmod 700 /etc/wireguard

    # Generate server keypair
    local private_key_file="/etc/wireguard/server_private.key"
    local public_key_file="/etc/wireguard/server_public.key"

    log_info "Generating WireGuard server keypair..."
    wg genkey | tee "${private_key_file}" | wg pubkey > "${public_key_file}"
    chmod 600 "${private_key_file}"
    chmod 644 "${public_key_file}"

    local server_private_key
    server_private_key=$(cat "${private_key_file}")
    local server_public_key
    server_public_key=$(cat "${public_key_file}")

    # Determine listen port (default 51820, can be overridden via env)
    local listen_port="${WG_LISTEN_PORT:-51820}"
    local vpn_server_ip="${WG_SERVER_VPN_IP:-10.8.0.1}"

    # Write wg0.conf from template
    cat > "${WG_CONF}" <<EOF
[Interface]
Address = ${vpn_server_ip}/24
ListenPort = ${listen_port}
PrivateKey = ${server_private_key}

# PostUp/PostDown for NAT - fill in your WAN interface name (e.g., eth0, enp3s0)
# PostUp = iptables -A FORWARD -i %i -j ACCEPT; iptables -t nat -A POSTROUTING -o eth0 -j MASQUERADE
# PostDown = iptables -D FORWARD -i %i -j ACCEPT; iptables -t nat -D POSTROUTING -o eth0 -j MASQUERADE

# Peers added dynamically by PrivateNet:
EOF

    chmod 600 "${WG_CONF}"
    log_info "WireGuard config written to ${WG_CONF}"
    log_info "Server public key: ${server_public_key}"
    log_warn "IP forwarding has NOT been enabled automatically."
    log_warn "To enable IP forwarding manually, run:"
    log_warn "  echo 'net.ipv4.ip_forward=1' >> /etc/sysctl.d/99-wireguard.conf"
    log_warn "  sysctl --system"
}

# ---------------------------------------------------------------------------
# configure_firewall_instructions
# Prints the nftables/ufw rules needed. Does NOT apply them.
# ---------------------------------------------------------------------------
configure_firewall_instructions() {
    log_step "Firewall Configuration Instructions"
    local listen_port="${WG_LISTEN_PORT:-51820}"
    cat <<EOF

${CYAN}========= FIREWALL RULES (not applied automatically) ==========${RESET}

If using ufw:
  sudo ufw allow ${listen_port}/udp comment 'WireGuard VPN'
  sudo ufw allow 22/tcp    comment 'SSH'
  sudo ufw allow 80/tcp    comment 'HTTP'
  sudo ufw allow 443/tcp   comment 'HTTPS'
  sudo ufw allow 8000/tcp  comment 'PrivateNet API (restrict after Nginx setup)'
  # Enable forwarding in ufw:
  # Edit /etc/default/ufw: set DEFAULT_FORWARD_POLICY="ACCEPT"
  # Edit /etc/ufw/before.rules - add NAT table BEFORE the *filter block:
  #   *nat
  #   :POSTROUTING ACCEPT [0:0]
  #   -A POSTROUTING -s 10.8.0.0/24 -o eth0 -j MASQUERADE
  #   COMMIT

If using nftables:
  sudo nft add table inet privatenet
  sudo nft add chain inet privatenet input '{ type filter hook input priority 0; }'
  sudo nft add rule inet privatenet input udp dport ${listen_port} accept
  sudo nft add rule inet privatenet input tcp dport '{22, 80, 443, 8000}' accept
  sudo nft add chain inet privatenet forward '{ type filter hook forward priority 0; }'
  sudo nft add rule inet privatenet forward iifname "wg0" accept
  sudo nft add rule inet privatenet forward oifname "wg0" ct state related,established accept
  sudo nft add chain inet privatenet postrouting '{ type nat hook postrouting priority 100; }'
  sudo nft add rule inet privatenet postrouting ip saddr 10.8.0.0/24 masquerade

${CYAN}==============================================================${RESET}
EOF
}

# ---------------------------------------------------------------------------
# setup_backend
# Creates venv, installs Python requirements, and registers a systemd service.
# ---------------------------------------------------------------------------
setup_backend() {
    log_step "Setting Up PrivateNet Backend"

    local script_dir
    script_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    local repo_root
    repo_root="$(dirname "${script_dir}")"
    local backend_src="${repo_root}/backend"

    mkdir -p "${PRIVATENET_HOME}"

    # Copy backend source if not already there or if running from repo
    if [[ -d "${backend_src}" && "${backend_src}" != "${BACKEND_DIR}" ]]; then
        log_info "Copying backend source to ${BACKEND_DIR}..."
        rsync -a --delete "${backend_src}/" "${BACKEND_DIR}/"
    fi

    chown -R "${PRIVATENET_USER}:${PRIVATENET_USER}" "${PRIVATENET_HOME}"

    # Create virtual environment
    if [[ ! -d "${VENV_DIR}" ]]; then
        log_info "Creating Python virtual environment at ${VENV_DIR}..."
        python3.12 -m venv "${VENV_DIR}"
    else
        log_info "Virtual environment already exists. Skipping creation."
    fi

    # Install requirements
    if [[ -f "${BACKEND_DIR}/requirements.txt" ]]; then
        log_info "Installing Python dependencies..."
        "${VENV_DIR}/bin/pip" install --upgrade pip --quiet
        "${VENV_DIR}/bin/pip" install -r "${BACKEND_DIR}/requirements.txt" --quiet
        log_info "Python dependencies installed."
    else
        log_warn "requirements.txt not found at ${BACKEND_DIR}/requirements.txt - skipping pip install."
    fi

    # Create systemd service
    local service_file="/etc/systemd/system/${SERVICE_NAME}.service"
    backup_file "${service_file}"

    cat > "${service_file}" <<EOF
[Unit]
Description=PrivateNet VPN Backend API
After=network.target
Wants=network.target

[Service]
Type=exec
User=${PRIVATENET_USER}
Group=${PRIVATENET_USER}
WorkingDirectory=${BACKEND_DIR}
EnvironmentFile=-${PRIVATENET_CONFIG_DIR}/config.env
ExecStart=${VENV_DIR}/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
ExecReload=/bin/kill -HUP \$MAINPID
Restart=on-failure
RestartSec=5
StandardOutput=journal
StandardError=journal
SyslogIdentifier=${SERVICE_NAME}
# Security hardening
NoNewPrivileges=no
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=${PRIVATENET_HOME} ${PRIVATENET_CONFIG_DIR}
CapabilityBoundingSet=CAP_NET_ADMIN CAP_NET_RAW
AmbientCapabilities=CAP_NET_ADMIN CAP_NET_RAW

[Install]
WantedBy=multi-user.target
EOF

    chmod 644 "${service_file}"

    # Install least-privilege sudoers configuration (Phase 9.5 hardening)
    local sudoers_file="/etc/sudoers.d/privatenet"
    cat > "${sudoers_file}" <<'SUDO_EOF'
# PrivateNet least-privilege sudo rules: allow only WireGuard binaries without password
privatenet ALL=(ALL) NOPASSWD: /usr/bin/wg, /usr/bin/wg-quick
SUDO_EOF
    chmod 440 "${sudoers_file}"
    log_info "Installed least-privilege sudoers rule at ${sudoers_file}"

    systemctl daemon-reload
    systemctl enable "${SERVICE_NAME}"
    log_info "Systemd service '${SERVICE_NAME}' registered and enabled."
}

# ---------------------------------------------------------------------------
# setup_database
# Creates config dir and runs alembic upgrade head.
# ---------------------------------------------------------------------------
setup_database() {
    log_step "Setting Up Database"

    mkdir -p "${PRIVATENET_CONFIG_DIR}"
    mkdir -p "${PRIVATENET_HOME}/data"
    chown "${PRIVATENET_USER}:${PRIVATENET_USER}" "${PRIVATENET_HOME}/data"

    if [[ ! -f "${PRIVATENET_CONFIG_DIR}/config.env" ]]; then
        log_warn "${PRIVATENET_CONFIG_DIR}/config.env not found."
        log_warn "Creating a default config.env - CHANGE SECRET_KEY BEFORE STARTING THE SERVICE."
        local rand_secret
        rand_secret=$(python3.12 -c "import secrets; print(secrets.token_hex(32))")
        cat > "${PRIVATENET_CONFIG_DIR}/config.env" <<EOF
# Auto-generated by PrivateNet installer on $(date)
DATABASE_URL=sqlite+aiosqlite:///${PRIVATENET_HOME}/data/privatenet.db
SECRET_KEY=${rand_secret}
ADMIN_PASSWORD=changeme
WG_INTERFACE=wg0
DEV_MODE=false
EOF
        chmod 640 "${PRIVATENET_CONFIG_DIR}/config.env"
        chown "root:${PRIVATENET_USER}" "${PRIVATENET_CONFIG_DIR}/config.env"
        log_warn "Default config.env written. Update ADMIN_PASSWORD and review other settings."
    fi

    if [[ -f "${BACKEND_DIR}/alembic.ini" ]]; then
        log_info "Running database migrations (alembic upgrade head)..."
        pushd "${BACKEND_DIR}" > /dev/null
        # Source config.env so DATABASE_URL is available
        set -a; source "${PRIVATENET_CONFIG_DIR}/config.env"; set +a
        sudo -u "${PRIVATENET_USER}" "${VENV_DIR}/bin/alembic" upgrade head || \
            log_warn "alembic upgrade head failed - database may not be initialised yet."
        popd > /dev/null
    else
        log_warn "alembic.ini not found in ${BACKEND_DIR}. Skipping migrations."
    fi
}

# ---------------------------------------------------------------------------
# print_post_install_summary
# ---------------------------------------------------------------------------
print_post_install_summary() {
    local pub_key=""
    if [[ -f "/etc/wireguard/server_public.key" ]]; then
        pub_key=$(cat /etc/wireguard/server_public.key)
    fi
    cat <<EOF

${GREEN}╔══════════════════════════════════════════════════════════════╗
║          PrivateNet Installation Complete                    ║
╚══════════════════════════════════════════════════════════════╝${RESET}

${YELLOW}MANUAL STEPS REQUIRED:${RESET}

1. Enable IP forwarding (required for VPN traffic routing):
   ${CYAN}echo 'net.ipv4.ip_forward=1' | sudo tee /etc/sysctl.d/99-wireguard.conf
   sudo sysctl --system${RESET}

2. Configure the firewall (see the rules printed above).

3. Edit the WireGuard config to set your PostUp/PostDown NAT rules:
   ${CYAN}sudo nano /etc/wireguard/wg0.conf${RESET}
   Update the interface name (eth0, enp3s0, etc.) in the commented PostUp lines.

4. Start WireGuard:
   ${CYAN}sudo systemctl enable --now wg-quick@wg0${RESET}

5. Update admin credentials in:
   ${CYAN}sudo nano /etc/privatenet/config.env${RESET}
   Change ADMIN_PASSWORD from 'changeme' to something strong.

6. Run the interactive configuration wizard:
   ${CYAN}sudo bash server/configure.sh${RESET}

7. Start the PrivateNet backend service:
   ${CYAN}sudo systemctl start ${SERVICE_NAME}
   sudo systemctl status ${SERVICE_NAME}${RESET}

8. Optionally deploy with Docker Compose:
   ${CYAN}cd deployment && sudo docker compose up -d${RESET}

${GREEN}Server WireGuard Public Key:${RESET}
  ${pub_key:-"(run 'cat /etc/wireguard/server_public.key' to view)"}

${GREEN}Log file:${RESET} ${LOG_FILE}
EOF
}

# ---------------------------------------------------------------------------
# Main execution flow
# ---------------------------------------------------------------------------
main() {
    mkdir -p "$(dirname "${LOG_FILE}")"
    touch "${LOG_FILE}"
    log_info "PrivateNet installation started. Log: ${LOG_FILE}"

    check_root
    check_ubuntu
    install_wireguard
    install_python
    install_docker
    create_privatenet_user
    configure_wireguard_server
    configure_firewall_instructions
    setup_backend
    setup_database
    print_post_install_summary
}

main "$@"
