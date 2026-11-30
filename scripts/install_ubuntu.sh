#!/usr/bin/env bash
# PrivateNet - Ubuntu Installation Wrapper
# Validates environment and delegates to server/install.sh
#
# Usage:
#   curl -fsSL https://example.com/install_ubuntu.sh | sudo bash
# or:
#   sudo bash scripts/install_ubuntu.sh
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(dirname "${SCRIPT_DIR}")"
INSTALL_SCRIPT="${REPO_ROOT}/server/install.sh"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RESET='\033[0m'

info()  { echo -e "${GREEN}[INFO]${RESET}  $*"; }
warn()  { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
error() { echo -e "${RED}[ERROR]${RESET} $*" >&2; }

# ---------------------------------------------------------------------------
# Preflight checks
# ---------------------------------------------------------------------------
preflight() {
    # Must be root
    if [[ "${EUID}" -ne 0 ]]; then
        error "This script must be run as root: sudo bash ${0}"
        exit 1
    fi

    # Must be Ubuntu
    if ! command -v lsb_release &>/dev/null; then
        error "lsb_release not found. Ubuntu 22.04+ is required."
        exit 1
    fi

    local distro version major
    distro=$(lsb_release -si)
    version=$(lsb_release -sr)
    major=$(echo "${version}" | cut -d. -f1)

    if [[ "${distro}" != "Ubuntu" ]]; then
        error "Unsupported OS: ${distro}. This installer supports Ubuntu only."
        exit 1
    fi

    if [[ "${major}" -lt 22 ]]; then
        error "Ubuntu ${version} is not supported. Ubuntu 22.04+ is required."
        exit 1
    fi

    info "Preflight: Ubuntu ${version} confirmed."

    # Check for required tools
    local missing_tools=()
    for tool in curl apt-get systemctl; do
        if ! command -v "${tool}" &>/dev/null; then
            missing_tools+=("${tool}")
        fi
    done

    if [[ ${#missing_tools[@]} -gt 0 ]]; then
        error "Required tools not found: ${missing_tools[*]}"
        error "Ensure a minimal Ubuntu system is installed."
        exit 1
    fi

    info "Preflight: required tools present."

    # Check internet connectivity (try reaching Ubuntu package servers)
    if ! curl -s --connect-timeout 5 --max-time 10 \
            "https://archive.ubuntu.com" -o /dev/null; then
        warn "Cannot reach archive.ubuntu.com. Package installation may fail."
        warn "Proceeding anyway - packages may already be installed."
    else
        info "Preflight: internet connectivity confirmed."
    fi

    # Check available disk space (require at least 2 GB free on /)
    local free_kb
    free_kb=$(df -k / | awk 'NR==2 {print $4}')
    local free_gb=$(( free_kb / 1024 / 1024 ))
    if (( free_gb < 2 )); then
        warn "Low disk space: only ${free_gb}GB free on /. Installation may fail."
    else
        info "Preflight: ${free_gb}GB free disk space - OK."
    fi
}

# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
main() {
    echo ""
    echo -e "${GREEN}╔══════════════════════════════════════════════╗${RESET}"
    echo -e "${GREEN}║   PrivateNet Ubuntu Installer (Wrapper)      ║${RESET}"
    echo -e "${GREEN}╚══════════════════════════════════════════════╝${RESET}"
    echo ""

    preflight

    if [[ ! -f "${INSTALL_SCRIPT}" ]]; then
        error "Main install script not found at: ${INSTALL_SCRIPT}"
        error "Ensure you are running this from the PrivateNet repository root."
        exit 1
    fi

    info "Delegating to ${INSTALL_SCRIPT}..."
    echo ""

    # Pass through any environment overrides
    exec bash "${INSTALL_SCRIPT}" "$@"
}

main "$@"
