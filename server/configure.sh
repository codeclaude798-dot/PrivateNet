#!/usr/bin/env bash
# PrivateNet - Interactive Configuration Wizard
# Run as root after install.sh: sudo bash configure.sh
set -euo pipefail

PRIVATENET_CONFIG_DIR="/etc/privatenet"
CONFIG_FILE="${PRIVATENET_CONFIG_DIR}/config.env"

# ---------------------------------------------------------------------------
# Colors
# ---------------------------------------------------------------------------
RED='\033[0;31m'
YELLOW='\033[1;33m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

info()    { echo -e "${GREEN}[INFO]${RESET}  $*"; }
warn()    { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
error()   { echo -e "${RED}[ERROR]${RESET} $*" >&2; }
heading() { echo -e "\n${BOLD}${CYAN}$*${RESET}\n"; }

# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

# validate_ip_port <value>
# Accepts: host:port or bare IP or hostname:port
validate_endpoint() {
    local val="$1"
    # Must contain a colon separating host and port
    if [[ ! "${val}" =~ ^.+:[0-9]{1,5}$ ]]; then
        return 1
    fi
    local port="${val##*:}"
    if (( port < 1 || port > 65535 )); then
        return 1
    fi
    return 0
}

# validate_cidr <value>
# Accepts CIDR notation like 10.8.0.0/24
validate_cidr() {
    local val="$1"
    if [[ ! "${val}" =~ ^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}/[0-9]{1,2}$ ]]; then
        return 1
    fi
    local prefix="${val#*/}"
    if (( prefix < 8 || prefix > 30 )); then
        return 1
    fi
    return 0
}

# validate_port <value>
validate_port() {
    local val="$1"
    if [[ ! "${val}" =~ ^[0-9]+$ ]]; then
        return 1
    fi
    if (( val < 1 || val > 65535 )); then
        return 1
    fi
    return 0
}

# validate_wg_interface <value>
validate_wg_interface() {
    local val="$1"
    [[ "${val}" =~ ^[a-zA-Z][a-zA-Z0-9_-]{0,14}$ ]]
}

# ---------------------------------------------------------------------------
# prompt_with_default <prompt> <default> → echoes the user's answer
# ---------------------------------------------------------------------------
prompt_with_default() {
    local prompt="$1"
    local default="$2"
    local answer
    read -r -p "$(echo -e "${CYAN}${prompt}${RESET} [${YELLOW}${default}${RESET}]: ")" answer
    echo "${answer:-${default}}"
}

# ---------------------------------------------------------------------------
# prompt_required <prompt> → prompts until non-empty input
# ---------------------------------------------------------------------------
prompt_required() {
    local prompt="$1"
    local answer=""
    while [[ -z "${answer}" ]]; do
        read -r -p "$(echo -e "${CYAN}${prompt}${RESET}: ")" answer
        if [[ -z "${answer}" ]]; then
            warn "This field is required."
        fi
    done
    echo "${answer}"
}

# ---------------------------------------------------------------------------
# prompt_secret <prompt> → prompts for a secret (no echo) with confirmation
# ---------------------------------------------------------------------------
prompt_secret() {
    local prompt="$1"
    local pass1 pass2
    while true; do
        read -r -s -p "$(echo -e "${CYAN}${prompt}${RESET}: ")" pass1; echo ""
        read -r -s -p "$(echo -e "${CYAN}Confirm${RESET}: ")" pass2; echo ""
        if [[ "${pass1}" == "${pass2}" ]]; then
            if [[ -z "${pass1}" ]]; then
                warn "Password cannot be empty."
                continue
            fi
            echo "${pass1}"
            return 0
        fi
        warn "Passwords do not match. Try again."
    done
}

# ---------------------------------------------------------------------------
# Main wizard
# ---------------------------------------------------------------------------
main() {
    if [[ "${EUID}" -ne 0 ]]; then
        error "This script must be run as root (sudo bash configure.sh)."
        exit 1
    fi

    heading "PrivateNet Configuration Wizard"
    echo "This wizard will configure PrivateNet and write:"
    echo "  ${CONFIG_FILE}"
    echo ""

    # Load existing values as defaults if config already exists
    declare -A existing
    if [[ -f "${CONFIG_FILE}" ]]; then
        warn "Existing configuration found at ${CONFIG_FILE}."
        warn "Current values will be used as defaults."
        while IFS='=' read -r key value; do
            [[ "${key}" =~ ^#.*$ || -z "${key}" ]] && continue
            existing["${key}"]="${value}"
        done < "${CONFIG_FILE}"
    fi

    # --- Server endpoint ---
    heading "1. Server Endpoint"
    echo "The public endpoint that VPN clients will connect to."
    echo "Format: <public-IP-or-hostname>:<port>"
    local endpoint=""
    while true; do
        endpoint=$(prompt_with_default "Server endpoint" "${existing[SERVER_ENDPOINT]:-203.0.113.1:51820}")
        if validate_endpoint "${endpoint}"; then
            break
        fi
        warn "Invalid endpoint. Use format: host:port (e.g., 203.0.113.1:51820)"
    done

    # --- VPN subnet ---
    heading "2. VPN Subnet"
    echo "The private CIDR subnet for VPN clients."
    echo "Example: 10.8.0.0/24 (server will use .1, clients .2+)"
    local vpn_subnet=""
    while true; do
        vpn_subnet=$(prompt_with_default "VPN subnet (CIDR)" "${existing[VPN_SUBNET]:-10.8.0.0/24}")
        if validate_cidr "${vpn_subnet}"; then
            break
        fi
        warn "Invalid CIDR. Use format like 10.8.0.0/24 (prefix must be /8 to /30)"
    done

    # Derive server VPN IP from subnet (replace last octet with .1)
    local vpn_server_ip
    vpn_server_ip=$(echo "${vpn_subnet}" | sed 's|\.[0-9]*/[0-9]*$|.1|')

    # --- Listen port ---
    heading "3. WireGuard Listen Port"
    local listen_port=""
    local endpoint_port="${endpoint##*:}"
    while true; do
        listen_port=$(prompt_with_default "WireGuard listen port (UDP)" "${existing[WG_LISTEN_PORT]:-${endpoint_port}}")
        if validate_port "${listen_port}"; then
            break
        fi
        warn "Invalid port number. Must be 1-65535."
    done

    # --- WireGuard interface name ---
    heading "4. WireGuard Interface Name"
    local wg_interface=""
    while true; do
        wg_interface=$(prompt_with_default "WireGuard interface name" "${existing[WG_INTERFACE]:-wg0}")
        if validate_wg_interface "${wg_interface}"; then
            break
        fi
        warn "Invalid interface name. Use alphanumeric, dashes, underscores (1-15 chars)."
    done

    # --- Admin password ---
    heading "5. Admin Password"
    local admin_password=""
    local current_pass="${existing[ADMIN_PASSWORD]:-}"
    if [[ -n "${current_pass}" && "${current_pass}" != "changeme" ]]; then
        echo "Admin password is already configured."
        read -r -p "$(echo -e "${CYAN}Change admin password?${RESET} [y/N]: ")" change_pass
        if [[ "${change_pass,,}" == "y" ]]; then
            admin_password=$(prompt_secret "New admin password")
        else
            admin_password="${current_pass}"
        fi
    else
        echo "Set the admin password for the PrivateNet dashboard."
        admin_password=$(prompt_secret "Admin password")
    fi

    # --- Secret key ---
    heading "6. Secret Key (JWT signing)"
    local secret_key="${existing[SECRET_KEY]:-}"
    if [[ -z "${secret_key}" || "${secret_key}" == "change-this-to-a-random-secret-key" ]]; then
        secret_key=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || \
                     openssl rand -hex 32)
        info "Auto-generated SECRET_KEY."
    else
        read -r -p "$(echo -e "${CYAN}Keep existing SECRET_KEY?${RESET} [Y/n]: ")" keep_key
        if [[ "${keep_key,,}" == "n" ]]; then
            secret_key=$(python3 -c "import secrets; print(secrets.token_hex(32))" 2>/dev/null || \
                         openssl rand -hex 32)
            info "New SECRET_KEY generated."
        fi
    fi

    # --- Dev mode ---
    heading "7. Development Mode"
    echo "In dev mode, the backend returns mock WireGuard data (no real wg commands)."
    local dev_mode_input
    dev_mode_input=$(prompt_with_default "Enable dev mode?" "${existing[DEV_MODE]:-false}")
    local dev_mode="false"
    if [[ "${dev_mode_input,,}" =~ ^(true|yes|y|1)$ ]]; then
        dev_mode="true"
    fi

    # --- Database path ---
    heading "8. Database Path"
    local db_path
    db_path=$(prompt_with_default "SQLite database path" \
        "${existing[DATABASE_URL]:-sqlite+aiosqlite:////opt/privatenet/data/privatenet.db}")

    # ---------------------------------------------------------------------------
    # Summary and confirmation
    # ---------------------------------------------------------------------------
    heading "Configuration Summary"
    cat <<EOF
  Server endpoint   : ${endpoint}
  VPN subnet        : ${vpn_subnet}
  Server VPN IP     : ${vpn_server_ip}
  Listen port       : ${listen_port}
  WireGuard iface   : ${wg_interface}
  Database URL      : ${db_path}
  Dev mode          : ${dev_mode}
  Admin password    : (hidden)
  Secret key        : (hidden, length=${#secret_key})

Will write to: ${CONFIG_FILE}
EOF

    echo ""
    read -r -p "$(echo -e "${CYAN}Write this configuration?${RESET} [y/N]: ")" confirm
    if [[ "${confirm,,}" != "y" ]]; then
        warn "Configuration not written. No changes made."
        exit 0
    fi

    # ---------------------------------------------------------------------------
    # Write config file
    # ---------------------------------------------------------------------------
    mkdir -p "${PRIVATENET_CONFIG_DIR}"

    # Backup existing config
    if [[ -f "${CONFIG_FILE}" ]]; then
        local backup="${CONFIG_FILE}.bak.$(date '+%Y%m%d%H%M%S')"
        cp -p "${CONFIG_FILE}" "${backup}"
        info "Backed up existing config to ${backup}"
    fi

    cat > "${CONFIG_FILE}" <<EOF
# PrivateNet Configuration
# Generated by configure.sh on $(date)
# DO NOT commit this file to version control.

# JWT signing secret - keep this secret
SECRET_KEY=${secret_key}

# Admin dashboard password
ADMIN_PASSWORD=${admin_password}

# WireGuard settings
WG_INTERFACE=${wg_interface}
WG_LISTEN_PORT=${listen_port}
SERVER_ENDPOINT=${endpoint}
VPN_SUBNET=${vpn_subnet}
VPN_SERVER_IP=${vpn_server_ip}

# Database
DATABASE_URL=${db_path}

# Set to false in production
DEV_MODE=${dev_mode}

# Backend API URL (used by dashboard)
VITE_API_URL=http://localhost:8000
EOF

    chmod 640 "${CONFIG_FILE}"
    chown root:privatenet "${CONFIG_FILE}" 2>/dev/null || chmod 600 "${CONFIG_FILE}"

    info "Configuration written to ${CONFIG_FILE}"
    echo ""
    echo -e "${GREEN}✓ Configuration complete.${RESET}"
    echo ""
    echo "Next steps:"
    echo "  1. sudo systemctl restart privatenet-backend"
    echo "  2. sudo systemctl status privatenet-backend"
    echo "  3. Run health check: python3 scripts/health_check.py"
}

main "$@"
